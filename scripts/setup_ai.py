"""Explicit Windows x64 setup for the optional transcription worker."""
import hashlib
import platform
import subprocess
import sys
import urllib.request
import venv
from pathlib import Path
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.studio.ai_runtime import HOME, LOCK, MODEL, PYTHON, RUNTIME, SPEC, digest  # noqa: E402


def install() -> None:
    if sys.platform != "win32" or platform.machine().upper() != "AMD64" or sys.version_info[:2] != (3, 12):
        raise SystemExit("Requires Windows x64 with Python 3.12")
    RUNTIME.mkdir(parents=True, exist_ok=True)
    if not PYTHON.exists():
        venv.create(str(HOME / ".ai-env"), with_pip=True)
    subprocess.run(
        [
            str(PYTHON),
            "-m",
            "pip",
            "--isolated",
            "install",
            "--index-url",
            "https://pypi.org/simple",
            "--only-binary=:all:",
            "--require-hashes",
            "-r",
            str(LOCK),
        ],
        check=True,
        timeout=900,
    )
    if not MODEL.exists() or digest(MODEL) != SPEC["sha256"]:
        part = RUNTIME / (uuid4().hex + ".part")
        try:
            with urllib.request.urlopen(SPEC["source"], timeout=60) as response:
                data = response.read(SPEC["bytes"] + 1)
            if len(data) != SPEC["bytes"] or hashlib.sha256(data).hexdigest() != SPEC["sha256"]:
                raise RuntimeError("model_hash")
            part.write_bytes(data)
            part.replace(MODEL)
        finally:
            part.unlink(missing_ok=True)
    subprocess.run(
        [
            str(PYTHON),
            "-c",
            "import numpy, scipy.signal, soundfile, soxr, onnxruntime as o; "
            "assert o.get_device()=='CPU'; o.InferenceSession(__import__('sys').argv[1],providers=['CPUExecutionProvider'])",
            str(MODEL),
        ],
        check=True,
        timeout=60,
    )
    (RUNTIME / "installed").write_text(digest(LOCK), "ascii")
    print("Basic Pitch CPU ready")


if __name__ == "__main__":
    install()
