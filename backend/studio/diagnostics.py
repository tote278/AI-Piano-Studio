"""Local diagnostic snapshots. Missing OS counters are represented by null."""

import ctypes
import os
import platform
import sqlite3
import sys
from ctypes import wintypes
from pathlib import Path
from typing import Any

from . import ai_runtime
from .storage import Store
from .transcription import Transcriptions


def working_set(pid: int) -> int | None:
    if sys.platform == "win32":

        class Counters(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t)
                for name in (
                    "peak",
                    "rss",
                    "poolPeak",
                    "pool",
                    "nonPagedPeak",
                    "nonPaged",
                    "commit",
                    "commitPeak",
                )
            ]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return None
        try:
            info = Counters()
            info.size = ctypes.sizeof(info)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
            return info.rss if psapi.GetProcessMemoryInfo(handle, ctypes.byref(info), info.size) else None
        finally:
            kernel.CloseHandle(handle)
    if sys.platform == "linux":
        try:
            stat = Path(f"/proc/{pid}/statm").read_text("ascii").split()
            return int(stat[1]) * os.sysconf("SC_PAGE_SIZE")
        except (OSError, ValueError, IndexError):
            return None
    return None


def container_limits() -> dict[str, float | int | None] | None:
    if not (ai_runtime.ROOT / ".container").is_file():
        return None
    group = Path("/sys/fs/cgroup")
    memory: int | None = None
    cpu: float | None = None
    try:
        memory = int((group / "memory.max").read_text("ascii").strip())
    except (OSError, ValueError):
        pass
    try:
        quota, period = (group / "cpu.max").read_text("ascii").split()
        cpu = int(quota) / int(period)
    except (OSError, ValueError, ZeroDivisionError):
        pass
    return {"memoryBytes": memory, "cpu": cpu}


def snapshot(store: Store, conversions: Transcriptions, version: str) -> dict[str, Any]:
    try:
        with store.db() as db:
            schema = db.execute("PRAGMA user_version").fetchone()[0]
            jobs = dict(db.execute("SELECT state,count(*) FROM ai_jobs GROUP BY state"))
            media = db.execute("SELECT coalesce(sum(size),0) FROM library_songs").fetchone()[0]
            catalog = db.execute(
                "SELECT coalesce(sum(length(CAST(payload AS BLOB))),0) FROM catalog_cache"
            ).fetchone()[0]
        database = {"ok": True, "schema": schema}
    except sqlite3.Error:
        database = {"ok": False, "schema": None}
        jobs, media, catalog = {}, None, None
    with conversions.lock:
        workers = [working_set(child.pid) for child in conversions.children.values() if child.poll() is None]
        installer = conversions.installer
        installing = installer is not None and installer.poll() is None
    active = set(jobs) - {"queued", "completed", "failed", "cancelled"}
    return {
        "version": version,
        "profile": ai_runtime.PROFILE,
        "os": platform.system(),
        "environment": "container" if (ai_runtime.ROOT / ".container").is_file() else (
            "wsl" if sys.platform == "linux" and "microsoft" in platform.release().lower() else "native"
        ),
        "python": platform.python_version(),
        "containerLimits": container_limits(),
        "backend": {"workingSetBytes": working_set(os.getpid())},
        "sqlite": database,
        "ai": {
            "ready": ai_runtime.ready(),
            "installing": installing,
            "model": ai_runtime.SPEC["id"],
            "runtime": ai_runtime.SPEC["runtime"],
            "device": ai_runtime.SPEC["provider"],
            "queued": jobs.get("queued", 0),
            "active": sum(jobs[s] for s in active),
            "workerWorkingSetBytes": workers,
        },
        "storage": {"libraryBytes": media, "catalogBytes": catalog},
    }
