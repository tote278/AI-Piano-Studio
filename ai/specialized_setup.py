"""Explicitly install or verify the pinned research-only CPU environment on Windows."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
RUNTIME = ROOT / ".ai-piano-runtime"
ENV = ROOT / ".ai-piano-env"
SPEC = json.loads((TESTS / "phase09c-source.json").read_bytes())
REPO = "qiuqiangkong/piano_transcription_inference"
COMMIT = SPEC[REPO]
PACKAGE = "piano_transcription_inference-" + COMMIT
CHECKPOINT = SPEC["checkpoint"]["key"]
FILES = json.loads((TESTS / "phase09c-inference-source-hashes.json").read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_assets():
    if sha(RUNTIME / CHECKPOINT) != SPEC["sha256"]:
        raise ValueError("checkpoint SHA-256 mismatch")
    for name, expected in FILES.items():
        if sha(RUNTIME / PACKAGE / name) != expected:
            raise ValueError("source hash mismatch: " + name)


def download(url, path):
    with urllib.request.urlopen(url, timeout=180) as response, path.open("wb") as output:
        shutil.copyfileobj(response, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--install", action="store_true", help="Download verified files and install isolated CPU wheels"
    )
    args = parser.parse_args()
    python = ENV / "Scripts/python.exe"
    if args.install:
        if sys.version_info[:2] != (3, 12) or sys.platform != "win32":
            raise RuntimeError("requires Windows Python 3.12")
        RUNTIME.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=RUNTIME) as td:
            temp = Path(td)
            if not (RUNTIME / CHECKPOINT).exists():
                candidate = temp / CHECKPOINT
                download(SPEC["checkpoint"]["links"]["self"], candidate)
                if sha(candidate) != SPEC["sha256"]:
                    raise ValueError("download hash mismatch")
                candidate.replace(RUNTIME / CHECKPOINT)
            if not (RUNTIME / PACKAGE).exists():
                archive = temp / "source.zip"
                download(f"https://codeload.github.com/{REPO}/zip/{COMMIT}", archive)
                with zipfile.ZipFile(archive) as bundle:
                    for name, expected in FILES.items():
                        data = bundle.read(PACKAGE + "/" + name)
                        if hashlib.sha256(data).hexdigest() != expected:
                            raise ValueError(name)
                        target = temp / PACKAGE / name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(data)
                (temp / PACKAGE).rename(RUNTIME / PACKAGE)
        verify_assets()
        if not python.exists():
            subprocess.run([sys.executable, "-m", "venv", str(ENV)], check=True)
        subprocess.run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--require-hashes",
                "--no-deps",
                "-r",
                str(TESTS / "phase09c-cpu-windows.lock"),
            ],
            check=True,
        )
    verify_assets()
    subprocess.run([str(python), "-m", "pip", "check"], check=True)
    subprocess.run(
        [str(python), "-c", "import torch;assert torch.__version__=='2.8.0+cpu'; print(torch.__version__)"],
        check=True,
    )


if __name__ == "__main__":
    main()
