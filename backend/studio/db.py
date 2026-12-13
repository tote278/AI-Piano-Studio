import os
import sqlite3
from contextlib import closing
from pathlib import Path


def default_database() -> Path:
    override = os.environ.get("PIANO_STUDIO_DATA")
    base = Path(override) if override else Path(os.getenv("LOCALAPPDATA") or Path.home()) / "AiPianoStudio"
    return base / "studio.sqlite3"


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > 4:
            raise RuntimeError("This database needs a newer AI Piano Studio.")
        if version == 0:
            db.execute("CREATE TABLE IF NOT EXISTS preferences (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
        if version < 2:
            db.execute(
                "CREATE TABLE practice_sessions(id TEXT PRIMARY KEY, started TEXT NOT NULL, "
                "fingerprint TEXT NOT NULL, payload TEXT NOT NULL)"
            )
            db.execute("CREATE INDEX practice_date ON practice_sessions(started DESC,id DESC)")
            db.execute("CREATE INDEX practice_song ON practice_sessions(fingerprint,started DESC)")
        if version < 3:
            db.execute("""CREATE TABLE library_songs(
                id TEXT PRIMARY KEY, title TEXT NOT NULL, format TEXT NOT NULL, size INTEGER NOT NULL,
                duration REAL NOT NULL, tracks INTEGER, notes INTEGER, recording INTEGER NOT NULL DEFAULT 0,
                favorite INTEGER NOT NULL DEFAULT 0, added TEXT NOT NULL, played TEXT)""")
            db.execute("""CREATE TABLE song_sources(song TEXT NOT NULL REFERENCES library_songs(id) ON DELETE CASCADE,
                asset TEXT NOT NULL, metadata TEXT NOT NULL, PRIMARY KEY(song,asset))""")
            db.execute("CREATE TABLE managed_media(id TEXT PRIMARY KEY)")
            db.execute("CREATE INDEX library_asset ON song_sources(asset)")
            db.execute(
                "CREATE TABLE catalog_cache(key TEXT PRIMARY KEY, fetched REAL NOT NULL, payload TEXT NOT NULL)"
            )
        if version < 4:
            db.execute("""CREATE TABLE ai_jobs(id TEXT PRIMARY KEY, owner TEXT NOT NULL, source TEXT NOT NULL,
                title TEXT NOT NULL, fingerprint TEXT NOT NULL, config TEXT NOT NULL, model TEXT NOT NULL,
                created REAL NOT NULL, state TEXT NOT NULL, done INTEGER, total INTEGER, error TEXT,
                output TEXT, summary TEXT, report_hash TEXT)""")
            db.execute("CREATE INDEX ai_cache ON ai_jobs(fingerprint,state,created DESC)")
            db.execute("PRAGMA user_version=4")


def check_database(path: Path) -> bool:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("SELECT name FROM preferences LIMIT 1").fetchone()
    return True
