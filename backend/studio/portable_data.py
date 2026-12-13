"""Versioned backup archive format. Restores are applied offline under the data lease."""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
import uuid
import zipfile
from contextlib import closing
from pathlib import Path
from typing import Any

from .provider import LibraryError

LIMIT = 4 * 1024**3
DB = "studio.sqlite3"
STAGED = ".restore-pending"
JOURNAL = ".restore-journal.json"
MANAGED = (
    DB,
    DB + "-wal",
    DB + "-shm",
    DB + "-journal",
    "library-media",
    "transcriptions",
    ".restored-preferences.json",
)
FORMAT = 1


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def permitted(name: str) -> bool:
    return name == DB or bool(
        re.fullmatch(r"library-media/[0-9a-f]{64}\.media", name)
        or re.fullmatch(r"transcriptions/[0-9a-f]{32}/(?:output\.mid|result\.json|settings\.json)", name)
    )


def require_idle(db: sqlite3.Connection) -> None:
    if db.execute(
        "SELECT 1 FROM ai_jobs WHERE state NOT IN ('completed','failed','cancelled') LIMIT 1"
    ).fetchone():
        raise LibraryError("backup_busy", 409)


def validate_db(path: Path, files: dict[str, str]) -> None:
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("PRAGMA user_version").fetchone() != (4,):
                raise LibraryError("backup_schema")
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise LibraryError("backup_invalid")
            for (key,) in db.execute("SELECT id FROM library_songs"):
                if files.get(f"library-media/{key}.media") != key:
                    raise LibraryError("backup_checksum")
            require_idle(db)
            for key, output, report_hash in db.execute(
                "SELECT id,output,report_hash FROM ai_jobs WHERE state='completed'"
            ):
                prefix = f"transcriptions/{key}/"
                if not report_hash or files.get(prefix + "result.json") != report_hash:
                    raise LibraryError("backup_checksum")
                if output and files.get(prefix + "output.mid") != output:
                    raise LibraryError("backup_checksum")
    except sqlite3.Error as e:
        raise LibraryError("backup_invalid") from e


def build_archive(data: Path, output: Path, preferences: str | None = None) -> None:
    files: dict[str, str] = {}
    doc = {"format": FORMAT, "schema": 4, "preferences": preferences, "files": files}
    with tempfile.TemporaryDirectory(dir=data) as work:
        snapshot = Path(work) / DB
        with (
            closing(sqlite3.connect(data / DB, timeout=1)) as lock,
            closing(sqlite3.connect(data / DB, timeout=1)) as source,
            closing(sqlite3.connect(snapshot)) as dest,
        ):
            lock.execute("BEGIN IMMEDIATE")
            require_idle(lock)
            source.backup(dest)
            paths = {DB: snapshot}
            for name in ("library-media", "transcriptions"):
                for path in (data / name).glob("**/*"):
                    key = path.relative_to(data).as_posix()
                    if path.is_file() and permitted(key):
                        paths[key] = path
            if sum(path.stat().st_size for path in paths.values()) > LIMIT:
                raise LibraryError("size", 413)
            with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
                for name, path in paths.items():
                    files[name] = digest(path)
                    archive.write(path, name)
                archive.writestr("manifest.json", json.dumps(doc, ensure_ascii=False))
        validate_db(snapshot, files)


def unpack_archive(archive_file: Path, staged: Path) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(archive_file) as archive:
            entries = archive.infolist()
            names = {i.filename for i in entries}
            if (
                len(entries) != len(names)
                or len(entries) > 100_000
                or sum(i.file_size for i in entries) > LIMIT
            ):
                raise LibraryError("backup_invalid")
            if "manifest.json" not in names or archive.getinfo("manifest.json").file_size > 16 * 1024**2:
                raise LibraryError("backup_invalid")
            doc = json.loads(archive.read("manifest.json"))
            if not isinstance(doc, dict) or doc.get("format") != FORMAT or doc.get("schema") != 4:
                raise LibraryError("backup_schema")
            files = doc.get("files")
            prefs = doc.get("preferences")
            if prefs is not None and (not isinstance(prefs, str) or len(prefs) > 8192):
                raise LibraryError("backup_invalid")
            if not isinstance(files, dict) or set(files) | {"manifest.json"} != names or DB not in files:
                raise LibraryError("backup_invalid")
            if not all(
                permitted(k) and isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v)
                for k, v in files.items()
            ):
                raise LibraryError("backup_invalid")
            for key, expected in files.items():
                path = staged / key
                path.parent.mkdir(exist_ok=True, parents=True)
                with archive.open(key) as src, path.open("xb") as target:
                    shutil.copyfileobj(src, target, length=1024**2)
                if digest(path) != expected:
                    raise LibraryError("backup_checksum")
            validate_db(staged / DB, files)
            return doc
    except (zipfile.BadZipFile, UnicodeError, ValueError, KeyError, RuntimeError) as e:
        raise LibraryError("backup_invalid") from e


def stage(data: Path, archive: Path) -> None:
    pending = data / STAGED
    if pending.exists() or (data / JOURNAL).exists():
        raise LibraryError("restore_pending", 409)
    with tempfile.TemporaryDirectory(dir=data, prefix="restore-") as folder:
        path = Path(folder) / "validated"
        path.mkdir()
        doc = unpack_archive(archive, path)
        if doc.get("preferences") is not None:
            (path / MANAGED[-1]).write_text(
                json.dumps({"id": uuid.uuid4().hex, "value": doc["preferences"]}), "utf-8"
            )
        try:
            path.rename(pending)
        except OSError as e:
            if pending.exists():
                raise LibraryError("restore_pending", 409) from e
            raise


def apply_restore(data: Path) -> Path | None:
    """Caller holds the exclusive app lease. The journal converges after interruption."""
    pending = data / STAGED
    journal = data / JOURNAL
    if not pending.is_dir() and not journal.is_file():
        return None
    if not journal.exists():
        archive = (
            data
            / "backups"
            / ("before-restore-" + time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
        )
        archive.mkdir(parents=True)
        tmp = journal.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "rollback": archive.name,
                    "old": [n for n in MANAGED if (data / n).exists()],
                    "new": [n for n in MANAGED if (pending / n).exists()],
                }
            ),
            "utf-8",
        )
        tmp.replace(journal)
    record = json.loads(journal.read_text("utf-8"))
    name = record["rollback"]
    if not isinstance(name, str) or not re.fullmatch(r"before-restore-\d{8}-\d{6}-[0-9a-f]{8}", name):
        raise LibraryError("backup_invalid")
    archive = data / "backups" / name
    for n in MANAGED:
        src, old, new = data / n, archive / n, pending / n
        if n in record["old"] and not old.exists():
            os.replace(src, old)
        if n in record["new"] and new.exists():
            os.replace(new, src)
    if pending.exists():
        pending.rmdir()
    journal.unlink()
    return archive
