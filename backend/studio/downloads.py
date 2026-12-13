import hashlib
import http.client
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from uuid import uuid4

from .media import LIMIT, MIDI_LIMIT, inspect
from .provider import LibraryError, Provider, asset_url, remote
from .storage import Store


class Downloads:
    def __init__(self, store: Store, provider: Provider):
        self.store, self.provider = store, provider
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="library")
        self.lock = threading.RLock()
        self.jobs: dict[str, dict[str, Any]] = {}

    def close(self) -> None:
        with self.lock:
            for job in self.jobs.values():
                if job["state"] in ("queued", "downloading", "validating"):
                    job["cancel"] = True
        self.pool.shutdown(wait=True, cancel_futures=True)

    def list(self) -> list[dict[str, Any]]:
        with self.lock:
            return [self.public(j) for j in reversed(self.jobs.values())]

    def public(self, j: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in j.items() if k != "cancel"}

    def get(self, key: str) -> dict[str, Any]:
        with self.lock:
            if key not in self.jobs:
                raise LibraryError("missing", 404)
            return self.public(self.jobs[key])

    def cancel(self, key: str) -> dict[str, Any]:
        with self.lock:
            self.get(key)
            j = self.jobs[key]
            if j["state"] in ("queued", "downloading", "validating"):
                j.update(cancel=True, state="cancelled")
            return self.public(j)

    def start(self, url: str) -> dict[str, Any]:
        asset_url(url)
        with self.lock:
            for j in self.jobs.values():
                if j["asset"] == url and j["state"] in ("queued", "downloading", "validating"):
                    return self.public(j)
            if len(self.jobs) >= 64:
                done = next(
                    (k for k, j in self.jobs.items() if j["state"] in ("completed", "failed", "cancelled")),
                    None,
                )
                if not done:
                    raise LibraryError("queue_full", 429)
                del self.jobs[done]
            key = uuid4().hex
            job: dict[str, Any] = dict(
                id=key, asset=url, state="queued", received=0, total=None, error=None, song=None, cancel=False
            )
            self.jobs[key] = job
            self.pool.submit(self.work, job)
            return self.public(job)

    def check(self, j: dict[str, Any], **patch: Any) -> None:
        with self.lock:
            if j["cancel"]:
                raise LibraryError("cancelled")
            j.update(patch)

    def work(self, j: dict[str, Any]) -> None:
        part = self.store.temp / (j["id"] + ".part")
        claim = ExitStack()
        try:
            self.check(j, state="downloading")
            meta = self.provider.metadata(j["asset"])
            listed = next((r for r in self.store.catalog_items() if r.get("asset") == j["asset"]), None)
            if listed:
                meta = {
                    **meta,
                    "rdf": meta["source"],
                    "source": listed["source"],
                    "composer": listed.get("composer") or meta.get("composer"),
                }
            name = Path(j["asset"]).name
            maximum = LIMIT if name.lower().endswith(".mp3") else MIDI_LIMIT
            deadline = time.monotonic() + 60
            with part.open("xb") as f, remote(j["asset"]) as response:
                length = response.getheader("Content-Length")
                total = int(length) if length and length.isdecimal() else None
                if total is not None and total > maximum:
                    raise LibraryError("size", 413)
                claim.enter_context(self.store.claim(total if total is not None else maximum))
                self.check(j, total=total)
                received = 0
                while chunk := response.read1(65536):
                    received += len(chunk)
                    if time.monotonic() > deadline:
                        raise LibraryError("timeout", 504)
                    if received > (total if total is not None else maximum):
                        raise LibraryError("size", 413)
                    self.check(j, received=received)
                    try:
                        f.write(chunk)
                    except OSError as exc:
                        raise LibraryError("storage", 507) from exc
                if total is not None and received != total:
                    raise LibraryError("incomplete")
            self.check(j, state="validating")
            # Validation can take time. Cancellation wins until the atomic publishing step.
            if "sha256" in meta:
                with part.open("rb") as data:
                    if hashlib.file_digest(data, "sha256").hexdigest() != meta["sha256"]:
                        raise LibraryError("hash")
            info = inspect(part, name)
            with self.lock:
                self.check(j)
                song = self.store.add(part, name, meta, validated=info)
                self.check(j, state="completed", song=song["id"])
        except (LibraryError, OSError, sqlite3.Error, http.client.HTTPException) as exc:
            with self.lock:
                if not j["cancel"]:
                    j.update(
                        state="failed",
                        error=exc.code
                        if isinstance(exc, LibraryError)
                        else "storage"
                        if isinstance(exc, (sqlite3.Error, OSError))
                        else "network",
                    )
        finally:
            part.unlink(missing_ok=True)
            claim.close()
