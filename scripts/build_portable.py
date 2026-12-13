"""Assemble a relocatable Windows x64 release from hash-locked wheels."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EMBED = "python-3.12.10-embed-amd64.zip"
SOURCE = "https://www.python.org/ftp/python/3.12.10/" + EMBED
EMBED_SHA256 = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
DOWNLOAD = ROOT / ".release-build"
LOGICAL_LOCKS = ("requirements-windows.lock", "requirements-ai-windows.lock")


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def checked_download(path: Path) -> None:
    if not path.exists():
        with urllib.request.urlopen(SOURCE, timeout=120) as src, path.with_suffix(".part").open("wb") as dst:
            shutil.copyfileobj(src, dst)
        path.with_suffix(".part").replace(path)
    if digest(path) != EMBED_SHA256:
        raise RuntimeError("Wrong Python embeddable ZIP SHA-256.")


def provision() -> Path:
    DOWNLOAD.mkdir(exist_ok=True)
    checked_download(DOWNLOAD / EMBED)
    wheels = DOWNLOAD / "wheels"
    wheels.mkdir(exist_ok=True)
    for lock in LOGICAL_LOCKS:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "download",
                "--disable-pip-version-check",
                "--only-binary=:all:",
                "--require-hashes",
                "-d",
                str(wheels),
                "--find-links",
                str(ROOT / "vendor/windows-py312"),
                "-r",
                str(ROOT / "vendor" / lock),
            ],
            check=True,
        )
    return wheels


def build(destination: Path) -> Path:
    version = json.loads((ROOT / "package.json").read_text())["version"]
    name = f"AI-Piano-Studio-{version}-Windows"
    target = destination / name
    if target.exists() or target.with_suffix(".zip").exists() or (destination / (name + ".zip")).exists():
        raise RuntimeError("Use an empty destination or a new release path.")
    if not (ROOT / "dist/index.html").is_file():
        raise RuntimeError("Build the production frontend first.")
    wheels = provision()
    with tempfile.TemporaryDirectory(dir=destination) as working:
        package = Path(working) / name
        python = package / "runtime"
        app = package / "app"
        python.mkdir(parents=True)
        app.mkdir()
        with zipfile.ZipFile(DOWNLOAD / EMBED) as archive:
            archive.extractall(python)
        (python / "python312._pth").write_text(
            "python312.zip\n.\nLib/site-packages\n../app\n../app/ai\n", encoding="ascii"
        )
        crt = Path(os.getenv("PIANO_VC_REDIST_DIR", "")) if os.getenv("PIANO_VC_REDIST_DIR") else None
        if crt is None or crt.name != "Microsoft.VC143.CRT" or crt.parent.name != "x64":
            raise RuntimeError(
                "Set PIANO_VC_REDIST_DIR to the Microsoft.VC143.CRT x64 redistributable directory."
            )
        crt_names = ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "concrt140.dll")
        for dll in crt_names:
            shutil.copy2(crt / dll, python / dll)
        requirements = [arg for lock in LOGICAL_LOCKS for arg in ("-r", str(ROOT / "vendor" / lock))]
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--no-index",
                "--find-links",
                str(wheels),
                "--require-hashes",
                "--no-compile",
                "--target",
                str(python / "Lib/site-packages"),
                *requirements,
            ],
            check=True,
        )
        # These directories belong to the freshly staged wheel install.
        dependencies = python / "Lib/site-packages"
        for child in [*dependencies.rglob("tests"), *dependencies.rglob("__pycache__")]:
            if child.is_dir() and child.resolve().is_relative_to(dependencies.resolve()):
                shutil.rmtree(child)
        for folder in ("backend", "dist", "models"):
            shutil.copytree(
                ROOT / folder, app / folder, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
            )
        if not (app / "dist/index.html").is_file() or not (app / "dist/assets").is_dir():
            raise RuntimeError("The copied frontend build is incomplete. Finish building dist and try again.")
        (app / "ai").mkdir()
        for file in ("worker.py", "note_creation.py", "piano_post.py", "windows_limits.py"):
            shutil.copy2(ROOT / "ai" / file, app / "ai")
        (app / "scripts").mkdir()
        shutil.copy2(ROOT / "scripts/launch.py", app / "scripts/launch.py")
        (app / "PORTABLE").touch()
        (app / "vendor").mkdir()
        shutil.copy2(ROOT / "vendor/requirements-ai-windows.lock", app / "vendor")
        model = ROOT / ".ai-runtime/nmp.onnx"
        if not model.exists():
            raise RuntimeError("The pinned Basic Pitch model is required to assemble this release.")
        spec = json.loads((app / "models/basic-pitch/manifest.json").read_bytes())
        if digest(model) != spec["sha256"]:
            raise RuntimeError("Basic Pitch model checksum differs from the pinned manifest.")
        shutil.copy2(model, app / "models/basic-pitch/nmp.onnx")
        (app / "models/basic-pitch/installed").write_text(
            digest(app / "vendor/requirements-ai-windows.lock"), "ascii"
        )
        for action in ("start", "stop"):
            command = (
                '@echo off\nsetlocal DisableDelayedExpansion\ncd /d "%~dp0"\n'
                f'"runtime\\python.exe" "app\\scripts\\launch.py" {action}\n'
                'if errorlevel 1 (\n  if not "%PIANO_NO_BROWSER%"=="1" pause\n  exit /b 1\n)\n'
            )
            (package / (action + ".cmd")).write_text(command, "ascii", newline="\r\n")
        (package / "VERSION").write_text(version + "\n", "ascii")
        shutil.copy2(ROOT / "INSTALLATION.md", package / "README.txt")
        for path in ("INSTALLATION.md", "USER_GUIDE.md", "RELEASE_NOTES_1.0.0.md", "THIRD_PARTY_NOTICES.txt"):
            shutil.copy2(ROOT / path, package)
        licenses = package / "LICENSES"
        licenses.mkdir()
        (licenses / "Microsoft-VC143-CRT.txt").write_text(
            "Microsoft Visual C++ 2022 Redistributable x64 (app-local CRT).\n"
            "Copyright Microsoft Corporation. Distribution subject to the Visual Studio License Terms.\n"
            "https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution\n",
            "utf-8",
        )
        shutil.copy2(python / "LICENSE.txt", licenses / "Python.txt")
        shutil.copy2(app / "models/basic-pitch/LICENSE", licenses / "Spotify-Basic-Pitch.txt")
        for dist in (python / "Lib/site-packages").glob("*.dist-info"):
            for f in dist.rglob("*"):
                relative = f.relative_to(dist)
                if f.is_file() and (
                    "license" in relative.as_posix().lower() or f.name.lower().startswith("notice")
                ):
                    out = licenses / dist.name / relative
                    out.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, out)
        shutil.copy2(ROOT / "package-lock.json", licenses / "frontend-package-lock.json")
        for dependency in ("react", "react-dom", "scheduler", "lucide-react", "tailwindcss"):
            for f in (ROOT / "node_modules" / dependency).glob("LICENSE*"):
                if f.is_file():
                    shutil.copy2(f, licenses / (dependency + "-" + f.name))
        checksum_file = package / "checksums.sha256"
        with checksum_file.open("w", encoding="utf-8") as result:
            for p in sorted(package.rglob("*")):
                if p.is_file() and p != checksum_file:
                    result.write(f"{digest(p)}  {p.relative_to(package).as_posix()}\n")
        archive_path = destination / (name + ".zip")
        partial = Path(working) / "partial.zip"
        with zipfile.ZipFile(partial, "x", zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
            for p in sorted(package.rglob("*")):
                if p.is_file():
                    archive.write(p, p.relative_to(package.parent).as_posix())
        with zipfile.ZipFile(partial) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("ZIP CRC failed.")
        package.replace(target)
        partial.replace(archive_path)
        archive_path.with_suffix(".zip.sha256").write_text(
            f"{digest(archive_path)}  {archive_path.name}\n", "ascii"
        )
    return archive_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--download-only", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "release")
    opts = parser.parse_args()
    if opts.download_only:
        provision()
    else:
        folder = opts.out.resolve()
        folder.mkdir(exist_ok=True, parents=True)
        print(build(folder))


if __name__ == "__main__":
    main()
