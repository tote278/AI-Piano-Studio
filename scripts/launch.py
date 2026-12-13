"""Single-instance Windows launcher with cooperative shutdown and an offline restore step."""

import argparse
import asyncio
import ctypes
import json
import os
import secrets
import socket
import sys
import time
import traceback
import urllib.request
from ctypes import wintypes
from pathlib import Path
from typing import Any

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.studio import ai_runtime  # noqa: E402
from backend.studio.app import create_app  # noqa: E402
from backend.studio.db import default_database  # noqa: E402
from backend.studio.portable_data import apply_restore  # noqa: E402
from backend.studio.transcription import lease  # noqa: E402

STATE = ".launcher.json"
STOP = ".launcher-stop"
BUSY = ".launcher.lock"


def available_socket(host: str, port: int) -> socket.socket:
    server = socket.socket(socket.AF_INET6 if host == "::1" else socket.AF_INET, socket.SOCK_STREAM)
    try:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        server.bind((host, port))
        server.listen(128)
        return server
    except OSError:
        server.close()
        raise


def health(url: str) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url + "/api/health", timeout=2) as response:
            return bool(json.load(response) == {"status": "ok"})
    except (OSError, ValueError):
        return False


def show(url: str) -> None:
    print("AI Piano Studio " + url, flush=True)
    if os.environ.get("PIANO_NO_BROWSER") != "1":
        try:
            os.startfile(url)
        except OSError as exc:
            print(f"Could not open the browser. Open {url} manually. ({exc})", file=sys.stderr, flush=True)


def load_state(folder: Path) -> dict[str, Any]:
    try:
        data = json.loads((folder / STATE).read_bytes())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def current_user() -> str:
    name = ctypes.create_unicode_buffer(257)
    length = wintypes.DWORD(len(name))
    if not ctypes.windll.advapi32.GetUserNameW(name, ctypes.byref(length)):
        raise ctypes.WinError()
    return name.value


def process_image(pid: int) -> Path | None:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return None
    try:
        image = ctypes.create_unicode_buffer(32768)
        length = wintypes.DWORD(len(image))
        if kernel.QueryFullProcessImageNameW(handle, 0, image, ctypes.byref(length)):
            return Path(image.value)
        return None
    finally:
        kernel.CloseHandle(handle)


def stop(folder: Path) -> None:
    with lease(folder / BUSY) as idle:
        if idle:
            print("AI Piano Studio is not running for this data directory.")
            return
    state = load_state(folder)
    pid = state.get("pid")
    image = process_image(pid) if isinstance(pid, int) and pid > 0 else None
    if (
        state.get("root") != str(ROOT)
        or state.get("user") != current_user()
        or not state.get("nonce")
        or image is None
        or image != Path(state["executable"])
    ):
        raise RuntimeError("The active launcher could not be verified. Close its own console to stop it.")
    # No process is terminated by PID. Only the process holding this lease and nonce can accept the request.
    sent = folder / (".stop-" + secrets.token_hex(6))
    sent.write_text(state["nonce"], "ascii")
    sent.replace(folder / STOP)
    deadline = time.monotonic() + 50
    while time.monotonic() < deadline:
        with lease(folder / BUSY) as idle:
            if idle:
                print("AI Piano Studio stopped.", flush=True)
                return
        time.sleep(0.15)
    raise RuntimeError("The app is still finishing work. See launcher-errors.log or close its own console.")


async def serve(folder: Path, config: uvicorn.Config, sock: socket.socket, url: str, nonce: str) -> None:
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve(sockets=[sock]))
    announced = False
    try:
        started = time.monotonic()
        while not task.done():
            request = folder / STOP
            if request.is_file() and request.read_bytes() == nonce.encode("ascii"):
                server.should_exit = True
            if not announced and server.started and await asyncio.to_thread(health, url):
                announced = True
                print("Uvicorn running on " + url, flush=True)
                show(url)
            if not announced and time.monotonic() - started > 30:
                server.should_exit = True
                raise RuntimeError("Health check timed out.")
            await asyncio.sleep(0.12)
        await task
        if not announced and not server.should_exit:
            raise RuntimeError("Startup did not reach the health endpoint.")
    finally:
        server.should_exit = True
        await task


def start(folder: Path) -> None:
    host = os.environ.get("UVICORN_HOST", "127.0.0.1")
    if host not in {"127.0.0.1", "::1", "localhost"}:
        raise ValueError("Only loopback hosts are supported: 127.0.0.1, localhost, ::1.")
    if host == "localhost":
        host = "127.0.0.1"
    port = int(os.environ.get("UVICORN_PORT", "8765"))
    if not 0 <= port <= 65535:
        raise ValueError("Invalid TCP port.")
    with lease(folder / BUSY) as idle:
        if not idle:
            for _ in range(30):
                existing = load_state(folder)
                url = existing.get("url", "")
                if (
                    existing.get("root") == str(ROOT)
                    and url.startswith(("http://127.0.0.1:", "http://[::1]:"))
                    and health(url)
                ):
                    show(url)
                    return
                time.sleep(0.15)
            raise RuntimeError("This data directory already has a launcher session.")
        if not (ROOT / "dist/index.html").is_file():
            raise RuntimeError("The application build is missing.")
        if (ROOT / "PORTABLE").is_file() and not ai_runtime.ready():
            raise RuntimeError(
                "The packaged AI model or CPU runtime failed validation. Extract a verified ZIP."
            )
        with lease(folder / ".studio-live.lock") as exclusive:
            if not exclusive:
                raise RuntimeError("The data directory is in use by another Studio server.")
            rollback = apply_restore(folder)
            if rollback:
                print("Backup before restore:", rollback, flush=True)
        try:
            sock = available_socket(host, port)
        except OSError as e:
            if e.winerror != 10048 and e.winerror != 10013:
                raise
            print(f"Port {port} is in use. Selecting a free loopback port.", flush=True)
            sock = available_socket(host, 0)
        with sock:
            port = sock.getsockname()[1]
            url = f"http://{'[::1]' if host == '::1' else host}:{port}"
            print(
                "Basic Pitch CPU:",
                "ready" if ai_runtime.ready() else "optional setup in Audio to MIDI",
                flush=True,
            )
            nonce = secrets.token_hex(24)
            doc = {
                "pid": os.getpid(),
                "executable": str(process_image(os.getpid()) or sys.executable),
                "root": str(ROOT),
                "url": url,
                "user": current_user(),
                "nonce": nonce,
            }
            tmp = folder / ".launcher-next"
            tmp.write_text(json.dumps(doc), "utf-8")
            tmp.replace(folder / STATE)
            (folder / STOP).unlink(missing_ok=True)
            config = uvicorn.Config(create_app(), host=host, port=port, access_log=False, proxy_headers=False)
            try:
                asyncio.run(serve(folder, config, sock, url, nonce))
            finally:
                (folder / STOP).unlink(missing_ok=True)
                (folder / STATE).unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "stop"])
    options = parser.parse_args()
    folder = default_database().resolve().parent
    folder.mkdir(parents=True, exist_ok=True)
    try:
        if options.action == "start":
            start(folder)
        else:
            stop(folder)
        return 0
    except Exception as exc:
        print(f"AI Piano Studio: {exc}", file=sys.stderr, flush=True)
        with (folder / "launcher-errors.log").open("a", encoding="utf-8") as log:
            log.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
            traceback.print_exc(file=log)
        print("Details:", folder / "launcher-errors.log", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
