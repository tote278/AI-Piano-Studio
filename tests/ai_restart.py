"""Abruptly stop our own test server during inference, then reopen the same test DB."""

import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from ai_system import ROOT, long_wav

kernel = ctypes.WinDLL("kernel32", use_last_error=True)


class ProcessEntry(ctypes.Structure):
    _fields_ = [
        ("size", wt.DWORD),
        ("usage", wt.DWORD),
        ("pid", wt.DWORD),
        ("heap", ctypes.c_size_t),
        ("module", wt.DWORD),
        ("threads", wt.DWORD),
        ("parent", wt.DWORD),
        ("priority", wt.LONG),
        ("flags", wt.DWORD),
        ("exe", wt.WCHAR * 260),
    ]


def python_children(pid):
    kernel.CreateToolhelp32Snapshot.restype = wt.HANDLE
    h = wt.HANDLE(kernel.CreateToolhelp32Snapshot(2, 0))
    row = ProcessEntry()
    row.size = ctypes.sizeof(row)
    pids = []
    try:
        ok = kernel.Process32FirstW(h, ctypes.byref(row))
        while ok:
            if row.parent == pid and row.exe.lower() == "python.exe":
                pids.append(row.pid)
            ok = kernel.Process32NextW(h, ctypes.byref(row))
    finally:
        kernel.CloseHandle(h)
    return pids


@contextmanager
def server(directory):
    proc = subprocess.Popen(
        [
            sys._base_executable,
            "-m",
            "uvicorn",
            "backend.studio.app:create_app",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            "0",
            "--no-access-log",
        ],
        env={**os.environ, "PIANO_STUDIO_DATA": directory, "__PYVENV_LAUNCHER__": sys.executable},
        cwd=ROOT,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    try:
        for line in proc.stderr:
            if b"Uvicorn running on" in line:
                yield proc, line.decode().split("running on ")[1].split()[0]
                return
        raise RuntimeError("server did not start")
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=10)
        proc.stderr.close()


def req(url, data=None):
    with urllib.request.urlopen(
        urllib.request.Request(
            url, data=data, headers={"X-Studio-Library": "1", "Content-Type": "application/json"}
        ),
        timeout=10,
    ) as f:
        return json.load(f)


def main():
    with tempfile.TemporaryDirectory() as td:
        with server(td) as (proc, url):
            src = req(url + "/api/library/import?name=long.wav", long_wav())["id"]
            key = req(url + "/api/ai/jobs", json.dumps({"source": src}).encode())["id"]
            for _ in range(500):
                stage = req(url + "/api/ai/jobs/" + key)["state"]
                if stage == "running":
                    break
                time.sleep(0.01)
            assert stage == "running"
            ids = python_children(proc.pid)
            assert len(ids) == 1, ids
            kernel.OpenProcess.restype = wt.HANDLE
            handle = wt.HANDLE(kernel.OpenProcess(0x100000, False, ids[0]))
            assert handle
            proc.kill()
            proc.wait(timeout=8)
            waited = kernel.WaitForSingleObject(handle, 5000)
            kernel.CloseHandle(handle)
            assert waited == 0, waited
        with server(td) as (_, url):
            result = req(url + "/api/ai/jobs/" + key)
            source = req(url + "/api/library/songs/" + src)
            assert result["state"] == "failed" and result["error"] == "server_restart" and source["available"]
            report = {
                "job": key,
                "child": ids[0],
                "stateBeforeCrash": stage,
                "workerExitedAfterServerKill": True,
                "stateAfterRestart": result["state"],
                "error": result["error"],
                "sourceRetained": True,
                "partialFolder": (Path(td) / "transcriptions" / key).exists(),
            }
            assert not report["partialFolder"]
            (ROOT / "tests/phase09b-restart.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
