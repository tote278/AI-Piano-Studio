"""Verified CPU inference runtime for Windows and server-local Linux."""

import hashlib
import json
import os
import platform
import sys
from pathlib import Path

from .tunnel_policy import TUNNEL_PROFILE

ROOT = Path(__file__).resolve().parents[2]
HOME = Path(os.getenv("PIANO_AI_HOME", str(ROOT))).resolve()
PORTABLE = (ROOT / "PORTABLE").is_file()
PROFILE = os.getenv("PIANO_PROFILE", "standalone")
LINUX_SERVER = sys.platform == "linux" and PROFILE in {"server-local", "server-auth", "server-auth-https", "server-auth-private", TUNNEL_PROFILE}
SETUP_SUPPORTED = sys.platform == "win32" and not PORTABLE
PYTHON = Path(sys.executable) if PORTABLE or LINUX_SERVER else HOME / ".ai-env/Scripts/python.exe"
RUNTIME = ROOT / "models/basic-pitch" if PORTABLE else HOME / ".ai-runtime"
MODEL = RUNTIME / "nmp.onnx"
LOCK = ROOT / "vendor" / (
    "requirements-linux-cp312-amd64.lock" if LINUX_SERVER else "requirements-ai-windows.lock"
)
SPEC = json.loads((ROOT / "models/basic-pitch/manifest.json").read_bytes())


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def ready() -> bool:
    marker = RUNTIME / "installed"
    return (
        (sys.platform == "win32" or LINUX_SERVER and platform.machine() == "x86_64")
        and PYTHON.is_file()
        and marker.is_file()
        and marker.read_bytes() == digest(LOCK).encode("ascii")
        and MODEL.is_file()
        and MODEL.stat().st_size == SPEC["bytes"]
        and digest(MODEL) == SPEC["sha256"]
    )


