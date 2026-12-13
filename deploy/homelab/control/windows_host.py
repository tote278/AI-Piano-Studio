"""Windows process boundary. Never launch a shell or pass operator input to WSL."""
import json
import os
import re
import subprocess
import sys
import winreg
from collections.abc import Callable
from pathlib import Path
from typing import Any

WSL = Path(os.environ["SystemRoot"]) / "System32/wsl.exe"
TS = Path(os.environ["ProgramFiles"]) / "Tailscale/tailscale.exe"
DISTRO = "Ubuntu-24.04"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "TOTET Home Lab Control Center"
PUBLIC = re.compile(r"https://[a-z0-9]+(?:-[a-z0-9]+)*\.trycloudflare\.com")
SCRIPT = "deploy/homelab/control/host.py"


def project() -> Path:
    for parent in Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parents:
        if (parent / SCRIPT).is_file() and (parent / "deploy/homelab/launcher/launch.sh").is_file():
            return parent
    raise RuntimeError("Không tìm thấy checkout Home Lab cạnh thư mục release.")


def command(action: str) -> list[str]:
    return [str(WSL), "-d", DISTRO, "--cd", str(project()), "--exec", "/usr/bin/python3", "-IB", SCRIPT, action]


def clean(message: str) -> str:
    message = re.sub(r"/api/push/[^\s?]+", "/api/push/[…]", message)
    return re.sub(r"(?i)\b[a-f0-9]{48,}\b", "[…]", message)


def capture(args: list[str], timeout: int) -> bytes:
    return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                          creationflags=subprocess.CREATE_NO_WINDOW, check=True).stdout


def keepalive() -> None:
    with open(os.devnull, "wb") as sink:
        subprocess.Popen(command("keepalive"), stdin=subprocess.DEVNULL, stdout=sink, stderr=sink,
                         close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)


def wsl_version() -> int | None:
    raw = capture([str(WSL), "--list", "--verbose"], 15)
    listing = raw.decode("utf-16-le" if b"\x00" in raw else "utf-8", errors="replace")
    for line in listing.splitlines():
        parts = line.strip().lstrip("* ").split()
        if len(parts) >= 3 and parts[0] == DISTRO and parts[-1].isdigit():
            return int(parts[-1])
    return None


def tailscale() -> str:
    if not TS.is_file():
        return "Chưa cài"
    try:
        state = json.loads(capture([str(TS), "status", "--json"], 6))
        return str(state.get("BackendState", "Unknown"))
    except (ValueError, OSError, subprocess.SubprocessError):
        return "Unknown"


def execute(action: str, progress: Callable[[str], None]) -> dict[str, Any]:
    from threading import Thread

    repo_command = command(action)
    with subprocess.Popen(repo_command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        errors: list[str] = []
        assert proc.stderr is not None and proc.stdout is not None
        errpipe, outpipe = proc.stderr, proc.stdout

        def consume() -> None:
            for line in errpipe:
                errors.append(clean(line.strip()))
                progress(errors[-1])

        reader = Thread(target=consume, daemon=True)
        reader.start()
        output: list[str] = []

        def collect() -> None:
            output.append(outpipe.read())

        stdout = Thread(target=collect, daemon=True)
        stdout.start()
        try:
            proc.wait(timeout=2200 if action.startswith("backup") else 900)
        except subprocess.TimeoutExpired:
            proc.kill()
            raise RuntimeError("Hết thời gian chờ WSL. Kiểm tra trạng thái trước khi thử lại.") from None
        finally:
            reader.join(4)
            stdout.join(4)
        if proc.returncode:
            raise RuntimeError("\n".join(errors[-12:]) or clean("".join(output))[-1600:] or f"WSL exit {proc.returncode}")
    if action == "logs":
        return {"logs": clean("".join(output))}
    data: dict[str, Any] = json.loads("".join(output))
    if not PUBLIC.fullmatch(data.get("url") or "") or data.get("public") != "healthy":
        data["url"] = None
    if action in ("start", "public"):
        keepalive()
    data["wsl"] = wsl_version()
    data["tailscale"] = tailscale()
    return data


def autorun() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return str(winreg.QueryValueEx(key, VALUE)[0]) == f'"{sys.executable}" --login'
    except FileNotFoundError:
        return False


def set_autorun(enabled: bool) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            if not getattr(sys, "frozen", False):
                raise RuntimeError("Hãy mở bản EXE để đăng ký khởi động cùng Windows.")
            winreg.SetValueEx(key, VALUE, 0, winreg.REG_SZ, f'"{sys.executable}" --login')
        else:
            try:
                winreg.DeleteValue(key, VALUE)
            except FileNotFoundError:
                pass
