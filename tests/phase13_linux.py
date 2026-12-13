"""Linux native acceptance. Each service owns disposable SQLite and generated test media."""
import argparse
import hashlib
import io
import json
import os
import select
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "tests"
HEADERS = {"X-Studio-Library": "1"}
TERMINAL = ("completed", "failed", "cancelled")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def sample_wav(seconds):
    with wave.open(str(T / "phase09-final.wav")) as wav:
        frames = wav.readframes(wav.getnframes())
        width = wav.getsampwidth() * wav.getnchannels()
        size = seconds * wav.getframerate() * width
        output = io.BytesIO()
        with wave.open(output, "wb") as out:
            out.setparams(wav.getparams())
            out.writeframes((frames * (size // len(frames) + 1))[:size])
        return output.getvalue()


def until(fn, predicate=bool, timeout=25):
    end = time.monotonic() + timeout
    result = None
    while time.monotonic() < end:
        result = fn()
        if predicate(result):
            return result
        time.sleep(0.01)
    raise AssertionError(str(result)[:1000])


class Service:
    def __init__(self, folder: Path):
        self.folder = folder
        self.env = {**os.environ, "PIANO_PROFILE": "server-local", "PIANO_STUDIO_DATA": str(folder),
                    "PIANO_SERVER_PORT": "0", "PIANO_LOG_LEVEL": "warning"}
        self.child = None

    def start(self, worker_timeout=None):
        start = time.perf_counter()
        status = self.folder / ".server-running.json"
        status.unlink(missing_ok=True)
        command = [sys.executable, "-m", "backend.studio.server"]
        if worker_timeout is not None:
            command = [
                sys.executable, "-c",
                "from backend.studio import transcription as t; "
                f"t.WORKER_TIMEOUT = {float(worker_timeout)}; "
                "from backend.studio.server import main; main()",
            ]
        self.child = subprocess.Popen([*command, "serve"], cwd=ROOT, env=self.env)

        def ready():
            if self.child.poll() is not None:
                raise AssertionError(f"Server startup exited: {self.child.returncode}")
            return status.is_file()
        until(ready)
        self.url = json.loads(status.read_bytes())["url"]
        assert self.request("/api/health") == {"status": "ok"}
        return 1000 * (time.perf_counter() - start)

    def request(self, path, method="GET", data=None, headers=None, binary=False):
        url = self.url + path
        request = urllib.request.Request(url, method=method, data=data, headers=headers or {})
        with OPENER.open(request, timeout=20) as response:
            assert not path.startswith("/api/") or response.headers["Cache-Control"] == "no-store"
            return response.read() if binary else json.load(response)

    def submit(self, source, force=True):
        return self.request("/api/ai/jobs", "POST", json.dumps({"source": source, "force": force}).encode(), HEADERS)["id"]

    def upload(self, name, content):
        return self.request("/api/library/import?name=" + name, "POST", content, HEADERS)["id"]

    def state(self, job):
        return self.request("/api/ai/jobs/" + job)

    def cancel(self, job):
        return self.request("/api/ai/jobs/" + job, "DELETE", headers=HEADERS)

    def worker(self):
        for task in Path(f"/proc/{self.child.pid}/task").iterdir():
            try:
                pids = (task / "children").read_text().split()
            except FileNotFoundError:
                continue
            if pids:
                return int(pids[0])
        return None

    def stop(self, crash=False):
        if self.child is None or self.child.poll() is not None:
            return
        if crash:
            self.child.kill()
        else:
            subprocess.run([sys.executable, "-m", "backend.studio.server", "stop"],
                           cwd=ROOT, env=self.env, check=True, timeout=55)
        self.child.wait(timeout=10)


def no_worker(fd):
    poller = select.poll()
    poller.register(fd, select.POLLIN)
    assert poller.poll(8000), "Owned worker did not exit"
    os.close(fd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="piano13-linux-") as work:
        app = Service(Path(work))
        evidence = {}
        try:
            evidence["coldStartupMs"] = app.start()
            evidence["url"] = app.url
            evidence["idle"] = app.request("/api/system")
            started = time.perf_counter()
            for _ in range(20):
                app.request("/api/health")
            evidence["meanHealthMs"] = (time.perf_counter() - started) * 50
            initial = app.url
            second = subprocess.run([sys.executable, "-m", "backend.studio.server", "serve"],
                                    cwd=ROOT, env=app.env, capture_output=True, timeout=10)
            assert second.returncode and b"already has a launcher" in second.stderr
            bad_requests = [
                ("/", "GET", None, {"Host": "outside.example"}),
                ("/api/system", "GET", None, {"Origin": "https://outside.example"}),
                ("/api/health", "GET", None, {"Sec-Fetch-Site": "cross-site"}),
                ("/api/sessions", "DELETE", None, {}),
                ("/api/system", "GET", None, {"Host": "outside.example", "X-Forwarded-Host": "localhost"}),
            ]
            for path, method, payload, headers in bad_requests:
                try:
                    app.request(path, method, payload, headers)
                except HTTPError as error:
                    assert error.code == 403, error
                else:
                    raise AssertionError((path, headers))
            evidence["rejectedRequests"] = len(bad_requests)

            for name in ("wav", "mp3"):
                data = (T / f"phase09-final.{name}").read_bytes()
                source = app.upload(f"comparison.{name}", data)
                job = app.submit(source)
                result = until(lambda job=job: app.state(job), lambda item: item["state"] in TERMINAL)
                assert result["state"] == "completed" and result["output"], result
                midi = app.request(f"/api/ai/jobs/{job}/midi", binary=True)
                assert hashlib.sha256(midi).hexdigest() == result["output"]
                details = app.request(f"/api/ai/jobs/{job}/result")
                evidence[name] = {"hash": result["output"], "events": details["events"],
                                  "peakBytes": details["peakBytes"], "n": details["count"]}
                if name == "wav":
                    evidence["cached"] = app.submit(source, False) == job
                    (Path(work) / "transcriptions" / job / "output.mid").write_bytes(b"fixture corruption")
                    new = app.submit(source, False)
                    assert new != job
                    good = until(lambda new=new: app.state(new), lambda item: item["state"] in TERMINAL)
                    assert good["state"] == "completed", good
                    app.request(f"/api/ai/jobs/{job}/result", "DELETE", headers=HEADERS, binary=True)
                    evidence["cacheCorruptionRetried"] = True

            for seconds in (30, 180):
                source = app.upload(f"sample{seconds}.wav", sample_wav(seconds))
                clock = time.monotonic()
                job = app.submit(source)
                until(lambda job=job: app.state(job), lambda item: item["state"] in {"running", "completed"})
                evidence[f"memoryDuring{seconds}"] = app.request("/api/system")
                result = until(lambda job=job: app.state(job), lambda item: item["state"] in TERMINAL, 120)
                assert result["state"] == "completed", result
                evidence[str(seconds)] = {"wallSeconds": time.monotonic() - clock, "metrics": result["summary"]}

            def active(state="running"):
                job = app.submit(source)
                until(lambda job=job: app.state(job), lambda item: item["state"] == state, 30)
                pid = until(app.worker)
                assert os.getpgid(pid) == pid
                return job, pid

            job, pid = active()
            queued = app.submit(source)
            assert app.cancel(queued)["state"] == "cancelled"
            fd = os.pidfd_open(pid)
            signal.pidfd_send_signal(fd, signal.SIGSTOP)
            started = time.monotonic()
            app.cancel(job)
            no_worker(fd)
            result = until(lambda job=job: app.state(job), lambda item: item["state"] in TERMINAL)
            assert result["state"] == "cancelled"
            elapsed = time.monotonic() - started
            assert elapsed >= 1.7 and elapsed < 8, elapsed
            assert not (Path(work) / "transcriptions" / job).exists()
            evidence["queuedCancelAndTermKillFallbackSeconds"] = elapsed

            job, pid = active("postprocessing")
            fd = os.pidfd_open(pid)
            app.cancel(job)
            no_worker(fd)
            result = until(lambda job=job: app.state(job), lambda item: item["state"] in TERMINAL)
            assert result["state"] == "cancelled", result
            evidence["postprocessingCancel"] = True

            job, pid = active()
            fd = os.pidfd_open(pid)
            signal.pidfd_send_signal(fd, signal.SIGKILL)
            no_worker(fd)
            assert until(lambda job=job: app.state(job), lambda x: x["state"] in TERMINAL)["state"] == "failed"
            evidence["workerCrash"] = True

            job, pid = active()
            fd = os.pidfd_open(pid)
            # The API exclusively owns an independently verified staging file under Store.temp.
            from backend.studio.storage import Store
            orphan = Store(Path(work) / "studio.sqlite3").temp / ("1" * 32 + ".part")
            orphan.write_bytes(b"interrupted test upload")
            app.stop(crash=True)
            no_worker(fd)
            evidence["restartMs"] = app.start()
            abandoned = app.state(job)
            assert abandoned["state"] == "failed" and abandoned["error"] == "server_restart", abandoned
            assert not (Path(work) / "transcriptions" / job).exists() and not orphan.exists()
            evidence["backendCrashRecovery"] = True

            job, pid = active()
            fd = os.pidfd_open(pid)
            app.stop()
            no_worker(fd)
            app.start()
            assert app.state(job)["state"] == "failed"
            evidence["gracefulStop"] = True
            evidence["idleAfter"] = app.request("/api/system")
            evidence["firstUrlChanged"] = initial != app.url
            app.stop()
            app.start(worker_timeout=0.05)
            short_timeout = app.submit(source)
            failed = until(lambda: app.state(short_timeout), lambda item: item["state"] in TERMINAL)
            assert failed["state"] == "failed" and failed["error"] == "timeout", failed
            assert app.worker() is None
            evidence["timeoutReapedWorker"] = True
        finally:
            app.stop()
    args.out.write_text(json.dumps(evidence, indent=2), "utf-8")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    main()
