"""SQLite v5 account registry. Each immutable ID owns one Studio data directory."""

import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import closing, contextmanager
from importlib import import_module
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4

from .provider import LibraryError

DB_NAME = "accounts.sqlite3"
COOKIE = "piano_session"
DEFAULT_QUOTA = 500 * 1024**2
OWNER_PATTERN = re.compile("[a-f0-9]{32}")
TOKEN_PATTERN = re.compile("[a-zA-Z0-9_-]{43}")
SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
    password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('user','admin')),
    locked INTEGER NOT NULL DEFAULT 0 CHECK(locked IN (0,1)),
    quota INTEGER NOT NULL CHECK(quota > 0), created INTEGER NOT NULL, preferences TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE, created INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user ON sessions(user_id,expires);
CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY, actor TEXT REFERENCES users(id), target TEXT REFERENCES users(id),
    action TEXT NOT NULL, created INTEGER NOT NULL
);
PRAGMA user_version=5;
COMMIT;
"""

SAFE_USER = "id,username,name,role,locked,quota,created"


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def csrf(token: str) -> str:
    return digest("piano:csrf:" + token)


def secret_user_key(username: str) -> str:
    return hashlib.sha256(username.casefold().encode("utf-8")).hexdigest()


class Accounts:
    def __init__(self, folder: Path, *, lifetime: int = 28800, quota: int = DEFAULT_QUOTA,
                 maximum: int = 50):
        self.folder = folder.resolve()
        self.path = self.folder / DB_NAME
        self.lifetime = lifetime
        self.quota = quota
        self.maximum = maximum
        self.argon = import_module("argon2")
        self.errors = import_module("argon2.exceptions")
        self.hasher = self.argon.PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
        self.dummy = str(self.hasher.hash(secrets.token_urlsafe(32)))
        self.hash_slots = threading.BoundedSemaphore(2)

    def initialize(self) -> None:
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if (self.folder / "studio.sqlite3").exists() or self.folder.stat().st_mode & 0o077:
            raise RuntimeError("server-auth requires a private data directory separate from schema v4.")
        with self.db(create=True) as db:
            schema = db.execute("PRAGMA user_version").fetchone()[0]
            if schema not in (0, 5):
                raise RuntimeError("Invalid account registry schema.")
            if schema == 0:
                db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            if "last_login" not in {row[1] for row in db.execute("PRAGMA table_info(users)")}:
                db.execute("ALTER TABLE users ADD COLUMN last_login INTEGER")
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise RuntimeError("Account registry failed SQLite quick_check.")

    @contextmanager
    def db(self, *, create: bool = False) -> Iterator[sqlite3.Connection]:
        uri = self.path.as_uri() + ("?mode=rwc" if create else "?mode=rw")
        with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            yield db

    def owner_dir(self, key: str) -> Path:
        if not OWNER_PATTERN.fullmatch(key):
            raise LibraryError("missing", 404)
        return self.folder / "owners" / key

    def quota_for(self, key: str) -> int:
        with self.db() as db:
            row = db.execute("SELECT quota FROM users WHERE id=?", (key,)).fetchone()
            if not row:
                raise LibraryError("missing", 404)
            return int(row[0])

    @staticmethod
    def audit(db: sqlite3.Connection, action: str, actor: str | None, target: str) -> None:
        db.execute("INSERT INTO audit(action,actor,target,created) VALUES(?,?,?,?)",
                   (action, actor, target, int(time.time())))
        db.execute("DELETE FROM audit WHERE id <= (SELECT max(id)-1000 FROM audit)")

    @contextmanager
    def hashing(self) -> Iterator[None]:
        if not self.hash_slots.acquire(blocking=False):
            raise LibraryError("rate_limited", 429)
        try:
            yield
        finally:
            self.hash_slots.release()

    def verify(self, value: str, password: str) -> bool:
        try:
            return bool(self.hasher.verify(value, password))
        except (self.errors.VerificationError, self.errors.InvalidHashError):
            return False

    def create(self, username: str, name: str, password: str, role: str = "user",
               actor: str | None = None) -> dict[str, Any]:
        username = username.strip().lower()
        name = name.strip()
        if (
            not re.fullmatch("[a-z0-9_]{3,32}", username)
            or not 1 <= len(name) <= 80
            or any(ord(c) < 32 or ord(c) == 127 for c in name)
            or not 12 <= len(password) <= 128
        ):
            raise LibraryError("invalid_account")
        key = uuid4().hex
        with self.hashing():
            hashed = str(self.hasher.hash(password))
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM users").fetchone()[0] >= self.maximum:
                raise LibraryError("account_capacity", 429)
            if db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                raise LibraryError("account_unavailable", 409)
            db.execute("INSERT INTO users(id,username,name,password_hash,role,quota,created) VALUES(?,?,?,?,?,?,?)",
                       (key, username, name, hashed, role, self.quota, int(time.time())))
            self.audit(db, "account_created", actor, key)
            return dict(db.execute(f"SELECT {SAFE_USER} FROM users WHERE id=?", (key,)).fetchone())

    def login(self, username: str, password: str, current: str | None, remember: bool = False) -> str:
        with self.db() as db:
            row = db.execute("SELECT * FROM users WHERE username=?", (username.strip().lower(),)).fetchone()
        encoded = row["password_hash"] if row and not row["locked"] else self.dummy
        with self.hashing():
            valid = self.verify(encoded, password)
            rehash = str(self.hasher.hash(password)) if valid and row and self.hasher.check_needs_rehash(encoded) else None
        if not valid or row is None or row["locked"]:
            raise LibraryError("invalid_credentials", 401)
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            fresh = db.execute("SELECT password_hash,locked FROM users WHERE id=?", (row["id"],)).fetchone()
            if not fresh or fresh["locked"] or fresh["password_hash"] != encoded:
                raise LibraryError("invalid_credentials", 401)
            db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
            if current and TOKEN_PATTERN.fullmatch(current):
                db.execute("DELETE FROM sessions WHERE token_hash=?", (digest(current),))
            db.execute("UPDATE users SET last_login=? WHERE id=?", (now, row["id"]))
            if rehash:
                db.execute("UPDATE users SET password_hash=? WHERE id=?", (rehash, row["id"]))
            db.execute("INSERT INTO sessions VALUES(?,?,?,?,?)",
                       (uuid4().hex, row["id"], digest(token), now, now + (604800 if remember else self.lifetime)))
            db.execute("""DELETE FROM sessions WHERE id IN (
                       SELECT id FROM sessions WHERE user_id=? ORDER BY created DESC,
                         (token_hash=?) DESC,id DESC LIMIT -1 OFFSET 12)""", (row["id"], digest(token)))
            self.audit(db, "login", row["id"], row["id"])
        return token

    def current(self, token: str | None) -> dict[str, Any] | None:
        if not token or not TOKEN_PATTERN.fullmatch(token):
            return None
        with self.db() as db:
            user = db.execute(
                """SELECT u.id,u.username,u.name,u.role,u.quota,u.preferences,u.created,u.last_login,s.id session_id,s.expires
                   FROM sessions s JOIN users u ON u.id=s.user_id
                   WHERE s.token_hash=? AND s.expires>? AND u.locked=0""",
                (digest(token), int(time.time())),
            ).fetchone()
            if not user:
                return None
            result = dict(user)
            result["preferences"] = json.loads(result["preferences"] or "null")
            return result

    def sessions(self, user: str) -> list[dict[str, Any]]:
        with self.db() as db:
            return [dict(row) for row in db.execute(
                "SELECT id,created,expires FROM sessions WHERE user_id=? AND expires>? ORDER BY created DESC",
                (user, int(time.time())),
            )]

    def revoke(self, user: str, session: str) -> None:
        with self.db() as db:
            found = db.execute("DELETE FROM sessions WHERE id=? AND user_id=?", (session, user)).rowcount
            if not found:
                raise LibraryError("missing", 404)
            self.audit(db, "session_revoked", user, user)

    def change_password(self, user: str, old: str, new: str) -> None:
        if not 12 <= len(new) <= 128:
            raise LibraryError("invalid_account")
        with self.db() as db:
            row = db.execute("SELECT password_hash FROM users WHERE id=? AND locked=0", (user,)).fetchone()
        with self.hashing():
            if row is None or not self.verify(row[0], old):
                raise LibraryError("invalid_credentials", 401)
            hashed = str(self.hasher.hash(new))
        with self.db() as db:
            changed = db.execute("UPDATE users SET password_hash=? WHERE id=? AND password_hash=? AND locked=0",
                                 (hashed, user, row[0])).rowcount
            if not changed:
                raise LibraryError("invalid_credentials", 401)
            db.execute("DELETE FROM sessions WHERE user_id=?", (user,))
            self.audit(db, "password_changed", user, user)

    def set_preferences(self, user: str, prefs: dict[str, Any]) -> None:
        fields = {"lang", "notes", "mapping", "debug", "zoom", "octave", "bindings", "volume", "velocity"}
        encoded = json.dumps({key: value for key, value in prefs.items() if key in fields}, ensure_ascii=False)
        if len(encoded.encode("utf-8")) > 8000:
            raise LibraryError("size", 413)
        with self.db() as db:
            db.execute("UPDATE users SET preferences=? WHERE id=? AND locked=0", (encoded, user))

    def admin_users(self) -> list[dict[str, Any]]:
        with self.db() as db:
            return [dict(row) for row in db.execute(f"SELECT {SAFE_USER} FROM users ORDER BY username")]

    def admin_update(self, actor: str | None, key: str, *, locked: bool | None, quota: int | None,
                     revoke: bool) -> dict[str, Any]:
        if actor == key and locked:
            raise LibraryError("admin_self_lock", 409)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT quota,locked FROM users WHERE id=?", (key,)).fetchone()
            if row is None:
                raise LibraryError("missing", 404)
            db.execute("UPDATE users SET quota=?,locked=? WHERE id=?",
                       (row["quota"] if quota is None else quota, row["locked"] if locked is None else int(locked), key))
            if locked or revoke:
                db.execute("DELETE FROM sessions WHERE user_id=?", (key,))
            if locked is not None:
                self.audit(db, "account_locked" if locked else "account_unlocked", actor, key)
            if quota is not None:
                self.audit(db, "quota_changed", actor, key)
            if revoke:
                self.audit(db, "sessions_revoked", actor, key)
            return dict(db.execute(f"SELECT {SAFE_USER} FROM users WHERE id=?", (key,)).fetchone())

    def admin_audit(self) -> list[dict[str, Any]]:
        with self.db() as db:
            return [dict(row) for row in db.execute(
                "SELECT action,actor,target,created FROM audit ORDER BY id DESC LIMIT 100"
            )]

    def token_cookie(self, request_scheme: str, remember: bool = False) -> dict[str, Any]:
        return dict(httponly=True, samesite="strict", secure=request_scheme == "https",
                    path="/", max_age=604800 if remember else None)


def account_environment() -> dict[str, int]:
    return {
        "lifetime": max(60, min(604800, int(os.environ.get("PIANO_SESSION_SECONDS", "28800")))),
        "quota": max(1, min(4096, int(os.environ.get("PIANO_ACCOUNT_QUOTA_MIB", "500")))) * 1024**2,
        "maximum": max(2, min(200, int(os.environ.get("PIANO_MAX_ACCOUNTS", "50")))),
    }
