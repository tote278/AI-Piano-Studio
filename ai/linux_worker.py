"""Linux process entry point for the same pinned Basic Pitch worker."""
import argparse
import ctypes
import fcntl
import json
import os
import resource
import signal
import sys
from pathlib import Path

import worker


def guard_parent() -> None:
    expected = int(os.environ["PIANO_WORKER_PARENT"])
    libc = ctypes.CDLL(None, use_errno=True)
    # Install before imports that do work. The second check closes the spawn race.
    if os.getppid() != expected or libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
        raise RuntimeError("worker_parent")
    if os.getppid() != expected:
        raise RuntimeError("worker_parent")


def main() -> None:
    parser = argparse.ArgumentParser()
    for name in ("source", "model", "folder"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        guard_parent()
        cpu = int(os.environ.get("PIANO_WORKER_CPU_SECONDS", "180"))
        address_space = int(os.environ.get("PIANO_WORKER_AS_MIB", "2048")) * 1024**2
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 5))
        resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        with (args.folder.parent / ".worker-live.lock").open("a+b") as live:
            fcntl.flock(live, fcntl.LOCK_EX | fcntl.LOCK_NB)
            worker.peak_bytes = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
            sys.addaudithook(worker.offline)
            worker.run(
                args.source, args.model, args.folder,
                json.loads((args.folder / "settings.json").read_bytes()),
            )
    except Exception as error:
        worker.emit("error", message=str(error)[:400])
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
