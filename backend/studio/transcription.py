"""Persistent local queue. Each generation owns one directory and one subprocess."""

import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, wait
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any, BinaryIO, Iterator, Literal, Self
from uuid import uuid4

from fastapi import APIRouter, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import ai_runtime as runtime
from .library import read_json
from .media import inspect
from .provider import LibraryError
from .storage import Store
from .worker_process import LINUX, WINDOWS_FLAGS, WorkerProcess

WORKER_TIMEOUT = 900
TERMINAL = ("completed", "failed", "cancelled")


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    onset: float = Field(0.5, gt=0, le=1)
    frame: float = Field(0.3, gt=0, le=1)
    minimumMs: float = Field(127.7, ge=10, le=2500)
    low: float | None = Field(None, ge=27.5, le=4186.1)
    high: float | None = Field(None, ge=27.5, le=4186.1)

    inferOnsets: bool = True
    melodia: bool = True
    energyTolerance: int = Field(11, ge=1, le=30)
    release: Literal["original", "activation"] = "original"

    @model_validator(mode="after")
    def bounds(self) -> Self:
        if self.low is not None and self.high is not None and self.low >= self.high:
            raise ValueError("frequency range")
        return self


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source: str = Field(pattern="^[a-f0-9]{64}$")
    model: Literal["basic-pitch-icassp-2022"] = "basic-pitch-icassp-2022"
    settings: Settings = Field(default_factory=lambda: Settings.model_validate({}))
    force: bool = False


def fingerprint(source: str, settings: Settings) -> str:
    spec = runtime.SPEC
    identity = [
        source,
        *(spec[k] for k in ("id", "sha256", "pipeline", "runtime", "postprocess")),
        settings.model_dump(),
    ]
    if runtime.LINUX_SERVER:
        identity.append(["linux-x86_64-cp312", runtime.digest(runtime.LOCK)])
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()


@contextmanager
def lease(path: Path) -> Iterator[bool]:
    def lock(stream: BinaryIO) -> None:
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)

    with path.open("a+b") as stream:
        stream.seek(0)
        try:
            lock(stream)
        except OSError:
            yield False
        else:
            yield True


class SharedAI:
    """One inference executor for all authenticated owners."""
    def __init__(self, limit: int = 12, per_owner_waiting: int = 3):
        self.pool = ThreadPoolExecutor(1, "authenticated-ai")
        self.lock = threading.RLock()
        self.pending = 0
        self.limit = limit
        self.per_owner_waiting = per_owner_waiting

    def release(self, _: Future[None]) -> None:
        with self.lock:
            self.pending -= 1


class Transcriptions:
    def __init__(self, store: Store, shared: SharedAI | None = None):
        self.store = store
        self.root = store.path.parent / "transcriptions"
        self.owner = uuid4().hex
        self.shared = shared
        self.pool = shared.pool if shared else ThreadPoolExecutor(1, "ai-queue")
        self.futures: set[Future[None]] = set()
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.children: dict[str, WorkerProcess] = {}
        self.installer: subprocess.Popen[bytes] | None = None
        self.owner_file = self.root / (self.owner + ".lock")
        self.owner_lease = lease(self.owner_file)

    def wait_for_crashed_worker(self) -> None:
        if not LINUX or not self.root.is_dir():
            return
        until = time.monotonic() + 5
        while time.monotonic() < until:
            with lease(self.root / ".worker-live.lock") as idle:
                if idle:
                    return
            time.sleep(0.05)
        raise RuntimeError("Previous AI process still owns the data.")

    def start(self) -> None:
        self.root.mkdir(exist_ok=True)
        if not self.owner_lease.__enter__():
            raise RuntimeError("AI owner lock")
        with self.store.db() as db:
            for row in db.execute(
                "SELECT DISTINCT owner FROM ai_jobs WHERE state NOT IN ('completed','failed','cancelled')"
            ).fetchall():
                other = self.root / (row[0] + ".lock")
                with lease(other) as abandoned:
                    if abandoned:
                        ids = db.execute(
                            "SELECT id FROM ai_jobs WHERE owner=? AND state NOT IN ('completed','failed','cancelled')",
                            (row[0],),
                        ).fetchall()
                        for job in ids:
                            self.cleanup(job[0])
                        db.execute(
                            "UPDATE ai_jobs SET state='failed',error='server_restart' WHERE owner=? AND state NOT IN ('completed','failed','cancelled')",
                            (row[0],),
                        )

    def cleanup(self, key: str) -> None:
        folder = self.root / key
        for name in ("output.mid", "result.json", "settings.json"):
            (folder / name).unlink(missing_ok=True)
        if folder.exists():
            folder.rmdir()

    def request_stop(self) -> None:
        self.stop.set()
        with self.lock:
            for child in self.children.values():
                if child.poll() is None:
                    child.terminate()
    def close(self) -> None:
        self.request_stop()
        if self.shared:
            with self.lock:
                pending = tuple(self.futures)
            wait(pending)
        else:
            self.pool.shutdown(wait=True)
        self.owner_lease.__exit__(None, None, None)
        self.owner_file.unlink(missing_ok=True)

    def status(self) -> dict[str, Any]:
        code = self.installer.poll() if self.installer else None
        return {
            "ready": runtime.ready(),
            "setupSupported": runtime.SETUP_SUPPORTED,
            "installing": self.installer is not None and code is None,
            "error": f"setup exit {code}" if code else "",
            "model": runtime.SPEC,
        }

    def setup(self) -> dict[str, Any]:
        if not runtime.SETUP_SUPPORTED:
            raise LibraryError("model_unavailable", 503)
        with self.lock:
            status = self.status()
            if not status["ready"] and not status["installing"]:
                self.installer = subprocess.Popen(
                    [sys.executable, str(runtime.ROOT / "scripts/setup_ai.py")],
                    cwd=runtime.ROOT,
                    creationflags=WINDOWS_FLAGS,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            return self.status()

    def row(self, key: str) -> dict[str, Any]:
        with self.store.db() as db:
            r = db.execute("SELECT * FROM ai_jobs WHERE id=?", (key,)).fetchone()
        if not r:
            raise LibraryError("missing", 404)
        return self.serialize(r)

    @staticmethod
    def serialize(r: sqlite3.Row) -> dict[str, Any]:
        data = dict(r)
        data.pop("owner")
        data["settings"] = json.loads(data.pop("config"))
        data["model"] = json.loads(data["model"])
        data["summary"] = json.loads(data["summary"] or "null")
        return data

    def history(self) -> list[dict[str, Any]]:
        with self.store.db() as db:
            rows = db.execute("SELECT * FROM ai_jobs ORDER BY created DESC LIMIT 100").fetchall()
        return [self.serialize(row) for row in rows]

    def valid(self, job: dict[str, Any]) -> bool:
        folder = self.root / job["id"]
        try:
            if job["state"] != "completed" or runtime.digest(folder / "result.json") != job["report_hash"]:
                return False
            return not job["output"] or (
                runtime.digest(folder / "output.mid") == job["output"]
                and inspect(folder / "output.mid", "result.mid")["notes"] == job["summary"]["count"]
            )
        except (OSError, LibraryError):
            return False

    def submit(self, request: Start) -> dict[str, Any]:
        song = self.store.song(request.source)
        if song["format"] not in ("wav", "mp3") or not song["available"] or song["duration"] > 301:
            raise LibraryError("unsupported_audio_limits")
        fp = fingerprint(request.source, request.settings)
        shared = self.shared
        with self.lock, (shared.lock if shared else nullcontext()), self.store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if self.stop.is_set():
                raise LibraryError("server_restart", 503)
            if not request.force:
                for row in db.execute(
                    "SELECT id FROM ai_jobs WHERE fingerprint=? AND state='completed' ORDER BY created DESC",
                    (fp,),
                ):
                    old = self.row(row[0])
                    if self.valid(old):
                        return {**old, "cached": True}
            if not runtime.ready():
                raise LibraryError("model_unavailable", 503)
            if shared and (
                shared.pending >= shared.limit
                or db.execute("SELECT count(*) FROM ai_jobs WHERE state='queued'").fetchone()[0]
                >= shared.per_owner_waiting
            ):
                raise LibraryError("queue_full", 429)
            if (
                db.execute(
                    "SELECT count(*) FROM ai_jobs WHERE state NOT IN ('completed','failed','cancelled')"
                ).fetchone()[0]
                >= 12
            ):
                raise LibraryError("queue_full", 429)
            self.store.reserve(8 * 1024**2)
            key = uuid4().hex
            db.execute(
                "INSERT INTO ai_jobs(id,owner,source,title,fingerprint,config,model,created,state) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    key,
                    self.owner,
                    request.source,
                    song["title"],
                    fp,
                    request.settings.model_dump_json(),
                    json.dumps(runtime.SPEC),
                    time.time(),
                    "queued",
                ),
            )
            db.commit()
            if shared:
                shared.pending += 1
            future = self.pool.submit(self.work, key)
            if shared:
                self.futures.add(future)
                future.add_done_callback(shared.release)
                future.add_done_callback(self.forget)
        return self.row(key)

    def forget(self, future: Future[None]) -> None:
        with self.lock:
            self.futures.discard(future)

    def stage(self, key: str, state: str, done: int | None = None, total: int | None = None) -> bool:
        with self.store.db() as db:
            return bool(
                db.execute(
                    "UPDATE ai_jobs SET state=?,done=?,total=? WHERE id=? AND state NOT IN ('completed','cancelled','cancelling','failed')",
                    (state, done, total, key),
                ).rowcount
            )

    def work(self, key: str) -> None:
        expired = threading.Event()
        try:
            while not self.stop.is_set():
                if self.row(key)["state"] in ("cancelling", "cancelled"):
                    break
                with lease(self.root / "inference.lock") as acquired:
                    if not acquired:
                        self.stop.wait(0.15)
                        continue
                    with self.store.claim(8 * 1024**2):
                        self.process(key, expired)
                    return
        except Exception as exc:
            self.finish(key, self.error_code(exc))
            return
        self.finish(key)

    def process(self, key: str, expired: threading.Event) -> None:
        child: WorkerProcess | None = None
        timer: threading.Timer | None = None
        error = ""
        try:
            if not self.stage(key, "preparing"):
                return

            job = self.row(key)
            source = self.store.file(job["source"])
            if runtime.digest(source) != job["source"]:
                raise ValueError("source_hash")
            folder = self.root / key
            folder.mkdir()
            (folder / "settings.json").write_text(json.dumps(job["settings"]))
            with self.lock:
                if self.stop.is_set() or self.row(key)["state"] == "cancelling":
                    return
                child = WorkerProcess(source, folder)
                self.children[key] = child

            def timeout(process: WorkerProcess) -> None:
                if process.poll() is None:
                    expired.set()
                    if LINUX:
                        process.terminate()
                    else:
                        process.kill()

            timer = threading.Timer(WORKER_TIMEOUT, timeout, args=(child,))
            timer.start()
            assert child.stdout
            for line in child.stdout:
                try:
                    msg = json.loads(line)
                except ValueError:
                    error = line.strip()[:300]
                    continue
                if msg["stage"] == "error":
                    error = msg["message"]
                elif msg["stage"] in (
                    "preparing",
                    "decoding",
                    "running",
                    "postprocessing",
                    "generating",
                ):
                    if not self.stage(key, msg["stage"], msg.get("done"), msg.get("total")):
                        child.terminate()
            if child.wait():
                raise ValueError("timeout" if expired.is_set() else error or "worker_exit")
            if not self.stage(key, "validating"):
                return
            report = json.loads((folder / "result.json").read_bytes())
            events = report.pop("events")
            if len(events) != report["count"]:
                raise ValueError("note_count")
            output = None
            if events:
                if inspect(folder / "output.mid", "result.mid")["notes"] != len(events):
                    raise ValueError("invalid_midi")
                output = runtime.digest(folder / "output.mid")
            with self.store.db() as db:
                saved = db.execute(
                    "UPDATE ai_jobs SET state='completed',summary=?,output=?,report_hash=? WHERE id=? AND state='validating'",
                    (json.dumps(report), output, runtime.digest(folder / "result.json"), key),
                ).rowcount
            if saved:
                return
            return
        except Exception as exc:
            error = self.error_code(exc)
        finally:
            if timer:
                timer.cancel()
            if child:
                if child.poll() is None:
                    child.kill()
                child.wait()
                if child.stdout:
                    child.stdout.close()
            self.finish(key, error)

    def error_code(self, error: Exception) -> str:
        message = error.code if isinstance(error, LibraryError) else str(error)[:400]
        if self.shared and not re.fullmatch(r"[a-z0-9_]{1,48}", message):
            return "worker_exit"
        return message or type(error).__name__

    def finish(self, key: str, error: str = "") -> None:
        with self.lock:
            self.children.pop(key, None)
            with self.store.db() as db:
                state = db.execute("SELECT state FROM ai_jobs WHERE id=?", (key,)).fetchone()
                if state and state[0] not in TERMINAL:
                    cancelled = state[0] == "cancelling"
                    self.cleanup(key)
                    db.execute(
                        "UPDATE ai_jobs SET state=?,error=? WHERE id=?",
                        (
                            "cancelled" if cancelled else "failed",
                            None if cancelled else error or "server_restart",
                            key,
                        ),
                    )

    def cancel(self, key: str) -> dict[str, Any]:
        with self.lock, self.store.db() as db:
            db.execute(
                "UPDATE ai_jobs SET state=CASE WHEN state='queued' THEN 'cancelled' ELSE 'cancelling' END WHERE id=? AND state NOT IN ('completed','failed','cancelled')",
                (key,),
            )
            db.commit()
            child = self.children.get(key)
            if child and child.poll() is None:
                child.terminate()
        return self.row(key)

    def output(self, key: str, midi: bool = False) -> Path:
        job = self.row(key)
        if not self.valid(job) or (midi and not job["output"]):
            raise LibraryError("result_unavailable", 409)
        return self.root / key / ("output.mid" if midi else "result.json")

    def save(self, key: str) -> dict[str, Any]:
        with self.lock:
            path = self.output(key, True)
            job = self.row(key)
            part = self.store.temp / (uuid4().hex + ".part")
            with self.store.claim(path.stat().st_size):
                try:
                    shutil.copyfile(path, part)
                    title = Path(job["title"]).stem[:225] + " - AI.mid"
                    return self.store.add(
                        part,
                        title,
                        {
                            "asset": "ai:" + job["fingerprint"],
                            "title": title,
                            "provider": "Basic Pitch",
                            "audioSource": job["source"],
                            "model": job["model"],
                            "settings": job["settings"],
                            "outputHash": job["output"],
                        },
                    )
                finally:
                    part.unlink(missing_ok=True)

    def delete(self, key: str) -> None:
        with self.lock, self.store.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if self.row(key)["state"] not in TERMINAL:
                raise LibraryError("job_active", 409)
            self.cleanup(key)
            db.execute("DELETE FROM ai_jobs WHERE id=?", (key,))


def ai_router(jobs: Transcriptions) -> APIRouter:
    api = APIRouter(prefix="/api/ai")
    api.get("/status")(jobs.status)
    api.get("/models")(lambda: [runtime.SPEC])
    api.post("/setup")(jobs.setup)
    api.get("/jobs")(jobs.history)
    api.get("/jobs/{key}")(jobs.row)
    api.delete("/jobs/{key}")(jobs.cancel)
    api.post("/jobs/{key}/save")(jobs.save)

    @api.post("/jobs")
    async def submit(request: Request) -> dict[str, Any]:
        return await run_in_threadpool(jobs.submit, await read_json(request, Start))

    @api.post("/jobs/{key}/retry")
    def retry(key: str) -> dict[str, Any]:
        old = jobs.row(key)
        return jobs.submit(Start(source=old["source"], settings=Settings(**old["settings"]), force=True))

    @api.get("/jobs/{key}/result")
    def result(key: str) -> FileResponse:
        return FileResponse(jobs.output(key), media_type="application/json")

    @api.get("/jobs/{key}/midi")
    def midi(key: str) -> FileResponse:
        return FileResponse(jobs.output(key, True), media_type="audio/midi", filename="transcription.mid")

    @api.delete("/jobs/{key}/result", status_code=204)
    def delete(key: str) -> Response:
        jobs.delete(key)
        return Response(status_code=204)

    return api
