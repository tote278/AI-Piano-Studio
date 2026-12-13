"""Own, signal and reap one inference child."""
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import ai_runtime as runtime

LINUX = sys.platform == "linux"
WINDOWS_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
    subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0
)


class WorkerProcess:
    def __init__(self, source: Path, folder: Path):
        args = [
            str(runtime.PYTHON) if runtime.PORTABLE or LINUX else getattr(sys, "_base_executable", sys.executable),
            str(runtime.ROOT / ("ai/linux_worker.py" if LINUX else "ai/worker.py")),
            str(source), str(runtime.MODEL), str(folder),
        ]
        self._process = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={
                **os.environ,
                "PYTHONUTF8": "1",
                "__PYVENV_LAUNCHER__": str(runtime.PYTHON),
                "PIANO_WORKER_PARENT": str(os.getpid()),
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1",
            },
            creationflags=WINDOWS_FLAGS,
            start_new_session=LINUX,
        )
        self.pid = self._process.pid
        self.stdout = self._process.stdout
        self._lock = threading.Lock()
        self._fallback: threading.Timer | None = None

    @property
    def returncode(self) -> int | None:
        return self.poll()

    def poll(self) -> int | None:
        with self._lock:
            return self._process.poll()

    def _signal(self, force: bool) -> bool:
        # Serialize waitpid and signal. An unreaped child still owns its PID/PGID.
        if self._process.poll() is not None:
            return False
        try:
            if sys.platform == "linux":
                os.killpg(self.pid, signal.SIGKILL if force else signal.SIGTERM)
            elif force:
                self._process.kill()
            else:
                self._process.terminate()
        except ProcessLookupError:
            return False
        return True

    def terminate(self) -> None:
        with self._lock:
            if self._fallback is None and self._signal(force=False) and LINUX:
                self._fallback = threading.Timer(2, self.kill)
                self._fallback.daemon = True
                self._fallback.start()

    def kill(self) -> None:
        with self._lock:
            self._signal(force=True)

    def wait(self) -> int:
        while True:
            with self._lock:
                result = self._process.poll()
                if result is not None:
                    if self._fallback is not None:
                        self._fallback.cancel()
                    return result
            time.sleep(0.01)
