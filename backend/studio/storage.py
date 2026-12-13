import hashlib
import json
import os
import re
import shutil
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, NamedTuple

from .media import MIB, inspect
from .provider import LibraryError, fold


class Derivation(NamedTuple):
    parent: str
    level: Literal["beginner", "intermediate", "advanced", "custom"]


def clean_name(name: str) -> str:
    if not name.strip() or len(name) > 255 or any(c in "/\\" or ord(c) < 32 for c in name):
        raise LibraryError("name")
    return name.strip()


class Store:
    def __init__(self, path: Path, quota: Callable[[], int] | None = None):
        self.path = path
        self.media = path.parent / "library-media"
        self.temp = path.parent / "library-staging"
        self.quota = quota
        self.claim_lock = threading.Lock()
        self.claimed = 0

    def used(self) -> int:
        folders = (self.media, self.path.parent / "transcriptions")
        files = [self.path, self.path.with_suffix(".sqlite3-wal"), self.path.with_suffix(".sqlite3-journal")]
        for folder in folders:
            if folder.is_dir():
                files.extend(folder.rglob("*"))
        used = 0
        for file in files:
            try:
                if file.is_file():
                    used += file.stat().st_size
            except FileNotFoundError:
                pass
        return used

    @contextmanager
    def claim(self, amount: int) -> Iterator[None]:
        self.reserve(amount)
        if self.quota is None:
            yield
            return
        with self.claim_lock:
            if self.used() + self.claimed + amount > self.quota():
                raise LibraryError("quota_storage", 413)
            self.claimed += amount
        try:
            yield
        finally:
            with self.claim_lock:
                self.claimed -= amount

    @contextmanager
    def db(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=4)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("pragma foreign_keys=on")
            db.create_function("fold", 1, lambda s: fold(s or ""))
            yield db

    def setup(self, *, discard_inflight: bool = False) -> None:
        self.media.mkdir(exist_ok=True)
        self.temp.mkdir(exist_ok=True)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            for row in db.execute("SELECT id FROM managed_media EXCEPT SELECT id FROM library_songs"):
                self.file(row[0]).unlink(missing_ok=True)
        for f in self.temp.iterdir():
            if re.fullmatch(r"[a-f0-9]{32}\.(?:part|backup)", f.name) and (
                discard_inflight or f.stat().st_mtime < time.time() - 86400
            ):
                f.unlink(missing_ok=True)

    def reserve(self, n: int) -> None:
        if shutil.disk_usage(self.temp).free < n + 16 * MIB:
            raise LibraryError("disk_full", 507)

    def file(self, key: str) -> Path:
        if not re.fullmatch("[a-f0-9]{64}", key):
            raise LibraryError("missing", 404)
        return self.media / (key + ".media")

    def add(
        self,
        part: Path,
        name: str,
        source: dict[str, Any] | None = None,
        recording: bool = False,
        validated: dict[str, Any] | None = None,
        *,
        derivation: Derivation | None = None,
    ) -> dict[str, Any]:
        clean_name(name)
        info = validated or inspect(part, name)
        with part.open("rb") as stream:
            key = hashlib.file_digest(stream, "sha256").hexdigest()
        target = self.file(key)
        if derivation and (derivation.parent == key or info["format"] != "midi"):
            raise LibraryError("arrangement_conflict", 409)
        title = (source or {}).get("title") or name
        # A committed receipt lets recovery distinguish a crash orphan from unrelated files.
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM managed_media WHERE id=?", (key,)).fetchone():
                if target.exists():
                    raise LibraryError("storage_conflict", 409)
                if derivation:
                    # Reject unknown parents before creating a persistent ownership receipt.
                    self._arrangement_source(db, derivation, key, False)
                db.execute("INSERT INTO managed_media VALUES(?)", (key,))
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            exists = db.execute("SELECT id FROM library_songs WHERE id=?", (key,)).fetchone()
            if derivation:
                source = self._arrangement_source(db, derivation, key, exists is not None)
            if not exists:
                if self.quota is not None and self.used() + part.stat().st_size > self.quota():
                    raise LibraryError("quota_storage", 413)
                db.execute(
                    """INSERT INTO library_songs(id,title,format,size,duration,tracks,notes,recording,added)
                    VALUES(?,?,?,?,?,?,?,?,?)""",
                    (
                        key,
                        title,
                        info["format"],
                        part.stat().st_size,
                        info["duration"],
                        info.get("tracks"),
                        info.get("notes"),
                        int(recording),
                        datetime.now(UTC).isoformat(),
                    ),
                )
            elif recording:
                db.execute("UPDATE library_songs SET recording=1 WHERE id=?", (key,))
            if source:
                db.execute(
                    "INSERT OR IGNORE INTO song_sources VALUES(?,?,?)"
                    if derivation
                    else "INSERT OR REPLACE INTO song_sources VALUES(?,?,?)",
                    (key, source["asset"], json.dumps(source)),
                )
            if not target.is_file():
                os.replace(part, target)
            try:
                db.commit()
            except sqlite3.Error:
                db.rollback()
                self.collect(key)
                raise
        return self.song(key)

    def _arrangement_source(
        self, db: sqlite3.Connection, derivation: Derivation, key: str, exists: bool
    ) -> dict[str, Any]:
        asset = "arrangement:" + derivation.parent
        if exists:
            row = db.execute(
                "SELECT metadata FROM song_sources WHERE song=? AND asset=?", (key, asset)
            ).fetchone()
            if not row or json.loads(row[0]).get("level") != derivation.level:
                raise LibraryError("arrangement_conflict", 409)
            return dict(json.loads(row[0]))
        row = db.execute(self.SELECT + " WHERE id=?", (derivation.parent,)).fetchone()
        if not row or not self.file(derivation.parent).is_file():
            raise LibraryError("missing", 404)
        if row["format"] != "midi":
            raise LibraryError("format")
        parent = json.loads(row["meta"] or "{}")
        attribution = {
            field: parent[field]
            for field in (
                "composer",
                "source",
                "credit",
                "license",
                "licenseUrl",
                "audioSource",
                "model",
                "settings",
            )
            if field in parent
        }
        return {
            **attribution,
            "asset": asset,
            "provider": "Arrangement Studio",
            "parentId": derivation.parent,
            "parentTitle": row["title"],
            "parentProvider": parent.get("provider") or ("Recording" if row["recording"] else "Local MIDI"),
            "rootId": parent.get("rootId", derivation.parent),
            "originalNotes": row["notes"],
            "level": derivation.level,
        }

    def collect(self, key: str) -> None:
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT id FROM library_songs WHERE id=?", (key,)).fetchone():
                self.file(key).unlink(missing_ok=True)

    def delete(self, key: str) -> None:
        with self.db() as db:
            if not db.execute("DELETE FROM library_songs WHERE id=?", (key,)).rowcount:
                raise LibraryError("missing", 404)
        self.collect(key)

    SELECT = """SELECT s.*, (SELECT metadata FROM song_sources WHERE song=s.id ORDER BY asset LIMIT 1) meta FROM library_songs s"""

    def result(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        metadata = json.loads(d.pop("meta") or "{}")
        return {**metadata, **d, "available": self.file(d["id"]).is_file()}

    def song(self, key: str) -> dict[str, Any]:
        with self.db() as db:
            row = db.execute(self.SELECT + " WHERE id=?", (key,)).fetchone()
            if not row:
                raise LibraryError("missing", 404)
            return self.result(row)

    def songs(self, q: str, view: str, sort: str, page: int, difficulty: str = "") -> dict[str, Any]:
        views = {
            "all": "1",
            "uploaded": "meta IS NULL AND recording=0",
            "creator": "json_extract(meta,'$.provider')='Studio Creator'",
            "arranged": "json_extract(meta,'$.parentId') IS NOT NULL",
            "midi": "format='midi'",
            "audio": "format!='midi'",
            "recording": "recording=1",
            "favorite": "favorite=1",
            "recent": "played IS NOT NULL",
        }
        orders = {
            "title": "fold(title)",
            "composer": "fold(json_extract(meta,'$.composer'))",
            "added": "added DESC",
            "recent": "played DESC",
            "duration": "duration DESC",
            "format": "format",
        }
        if view not in views or sort not in orders:
            raise LibraryError("filter")
        folded = fold(q)
        filters = views[view]
        values: tuple[str, ...] = ()
        if difficulty:
            if difficulty not in {"beginner", "intermediate", "advanced"}:
                raise LibraryError("filter")
            filters += " AND coalesce(json_extract(meta,'$.level'),json_extract(meta,'$.difficulty'))=?"
            values = (difficulty,)
        source = " FROM (" + self.SELECT + ") WHERE "
        if folded:
            filters += (
                " AND instr(fold(title||' '||COALESCE(json_extract(meta,'$.composer'),'')||' '||"
                "COALESCE(json_extract(meta,'$.genre'),'')||' '||COALESCE(json_extract(meta,'$.instrument'),'')||"
                "' '||COALESCE(json_extract(meta,'$.arrangement'),'')),?)>0"
            )
            values += (folded,)
        with self.db() as db:
            total = db.execute("SELECT count(*)" + source + filters, values).fetchone()[0]
            rows = db.execute(
                "SELECT *" + source + filters + " ORDER BY " + orders[sort] + ",id LIMIT 20 OFFSET ?",
                (*values, page * 20),
            )
            return {"items": [self.result(r) for r in rows], "total": total, "next": (page + 1) * 20 < total}

    def catalog_items(self) -> list[dict[str, Any]]:
        with self.db() as db:
            rows = db.execute("SELECT payload FROM catalog_cache WHERE key!='filters' ORDER BY fetched DESC")
            items: dict[str, dict[str, Any]] = {}
            for row in rows:
                for item in json.loads(row[0]).get("items", []):
                    items.setdefault(item["id"], item)
            return list(items.values())

    def cached_matches(self, q: str, composer: str, instrument: str, genre: str, page: int) -> dict[str, Any]:
        composers = dict((self.cache("filters") or (0, {}))[1].get("Composer", []))
        criteria = dict(composer=composers.get(composer, composer), instrument=instrument, genre=genre)
        tokens = fold(q).split()
        matches = []
        for item in self.catalog_items():
            if any(fold(v) not in fold(item.get(k) or "") for k, v in criteria.items()):
                continue
            haystack = fold(
                " ".join(
                    str(item.get(k) or "")
                    for k in ("title", "composer", "instrument", "genre", "arrangement", "provider")
                )
            )
            if all(t in haystack for t in tokens):
                matches.append(item)
        matches.sort(key=lambda r: (fold(r["title"]), r["id"]))
        return {"items": matches[page * 10 : page * 10 + 10], "next": len(matches) > (page + 1) * 10}

    def cache(self, key: str) -> tuple[float, dict[str, Any]] | None:
        with self.db() as db:
            row = db.execute("SELECT fetched,payload FROM catalog_cache WHERE key=?", (key,)).fetchone()
            return (row[0], json.loads(row[1])) if row else None

    def put_cache(self, key: str, payload: dict[str, Any]) -> None:
        with self.db() as db:
            db.execute(
                "INSERT OR REPLACE INTO catalog_cache VALUES(?,?,?)", (key, time.time(), json.dumps(payload))
            )
            db.execute(
                "DELETE FROM catalog_cache WHERE key IN (SELECT key FROM catalog_cache ORDER BY fetched DESC LIMIT -1 OFFSET 128)"
            )
