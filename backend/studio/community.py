"""Moderated MIDI snapshots. The v5 registry backup includes the entire catalog."""
import argparse
import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from .accounts import Accounts
from .library import read_json
from .provider import LibraryError
from .storage import Store

MAX_BYTES = 2 * 1024**2
FIELDS = "id,title,composer,genre,difficulty,duration,fingerprint,license,credit,source,shared,downloads,state"
DDL = (
    """CREATE TABLE IF NOT EXISTS community_scores(
    id TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),fingerprint TEXT NOT NULL,
    title TEXT NOT NULL,composer TEXT NOT NULL,genre TEXT NOT NULL,difficulty TEXT NOT NULL,
    duration REAL NOT NULL,license TEXT NOT NULL,credit TEXT NOT NULL,source TEXT NOT NULL,
    shared INTEGER NOT NULL,downloads INTEGER NOT NULL DEFAULT 0,state TEXT NOT NULL DEFAULT 'pending',
    midi BLOB NOT NULL,UNIQUE(owner,fingerprint))""",
    """CREATE TABLE IF NOT EXISTS community_marks(
    score TEXT NOT NULL REFERENCES community_scores(id) ON DELETE CASCADE,
    owner TEXT NOT NULL REFERENCES users(id),kind TEXT NOT NULL,PRIMARY KEY(score,owner,kind))""",
)


def initialize(db: sqlite3.Connection) -> None:
    for statement in DDL:
        db.execute(statement)


class Share(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    song: str = Field(pattern="^[a-f0-9]{64}$")
    rights: Literal[True]
    license: Literal["CC0", "CC BY 4.0", "CC BY-SA 4.0", "Public Domain", "Creative Commons Attribution-ShareAlike 4.0"]
    composer: str = Field(min_length=1, max_length=100)
    genre: str = Field(min_length=1, max_length=60)
    difficulty: Literal["beginner", "intermediate", "advanced"]


def publish(accounts: Accounts, owner: str, store: Store, form: Share) -> str:
    song = store.song(form.song)
    if song["format"] != "midi" or song["size"] > MAX_BYTES:
        raise LibraryError("format_or_size", 422)
    if song.get("license") and song["license"] != form.license:
        raise LibraryError("license")
    data = store.file(form.song).read_bytes()
    if len(data) > MAX_BYTES or hashlib.sha256(data).hexdigest() != form.song:
        raise LibraryError("missing", 404)
    key = uuid4().hex
    with accounts.db() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT count(*) FROM community_scores WHERE owner=?", (owner,)).fetchone()[0] >= 16:
            raise LibraryError("quota_storage", 413)
        try:
            db.execute("""INSERT INTO community_scores
                       (id,owner,fingerprint,title,composer,genre,difficulty,duration,license,credit,source,shared,midi)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (key, owner, form.song, song["title"], song.get("composer") or form.composer, form.genre,
                        form.difficulty, song["duration"], form.license, song.get("credit") or form.composer,
                        song.get("source") or "", int(time.time()), data))
        except sqlite3.IntegrityError as exc:
            raise LibraryError("already_shared", 409) from exc
    return key


def router(accounts: Accounts, tenants: Any, limits: Any) -> APIRouter:
    api = APIRouter(prefix="/api/community")

    def user(request: Request) -> str:
        principal = request.state.account
        if not principal:
            raise LibraryError("login_required", 401)
        scope = request.query_params.get("scope")
        if scope is not None and scope != principal["session_id"]:
            raise LibraryError("missing", 404)
        return str(principal["id"])

    @api.get("")
    def listing(request: Request, q: str = Query("", max_length=120), difficulty: str = Query("", max_length=20),
                page: int = Query(0, ge=0, le=10000), mine: bool = False) -> dict[str, Any]:
        owner = user(request)
        where = "owner=?" if mine else "state='approved'"
        params: list[Any] = [owner] if mine else []
        where += " AND instr(lower(title||' '||composer||' '||genre),lower(?))>0 AND (?='' OR difficulty=?)"
        with accounts.db() as db:
            rows = db.execute(f"SELECT {FIELDS},(SELECT count(*) FROM community_marks WHERE score=id AND kind='star') stars "
                              f"FROM community_scores WHERE {where} ORDER BY shared DESC,id LIMIT 13 OFFSET ?",
                              (*params, q, difficulty, difficulty, page * 12)).fetchall()
        return {"items": [dict(row) for row in rows[:12]], "next": len(rows) > 12}

    @api.post("", status_code=201)
    async def share(request: Request) -> dict[str, str]:
        owner = user(request)
        limits.claim("share", owner, 6)
        form = await read_json(request, Share)
        await tenants.get(owner)
        key = await run_in_threadpool(publish, accounts, owner, tenants.store(owner), form)
        return {"id": key, "state": "pending"}

    @api.delete("/{key}", status_code=204)
    def withdraw(key: str, request: Request) -> Response:
        with accounts.db() as db:
            if not db.execute("DELETE FROM community_scores WHERE id=? AND owner=?", (key, user(request))).rowcount:
                raise LibraryError("missing", 404)
        return Response(status_code=204)

    @api.get("/{key}/midi")
    def midi(key: str, request: Request) -> Response:
        user(request)
        with accounts.db() as db:
            row = db.execute("SELECT midi FROM community_scores WHERE id=? AND state='approved'", (key,)).fetchone()
            if not row:
                raise LibraryError("missing", 404)
            db.execute("UPDATE community_scores SET downloads=downloads+1 WHERE id=?", (key,))
        return Response(content=row[0], media_type="audio/midi", headers={"Content-Disposition": 'attachment; filename="score.mid"'})

    @api.post("/{key}/copy")
    async def copy(key: str, request: Request) -> dict[str, Any]:
        owner = user(request)
        limits.claim("upload", owner, 20)
        await tenants.get(owner)
        store: Store = tenants.apps[owner].state.conversions.store

        def save() -> dict[str, Any]:
            with accounts.db() as db:
                row = db.execute(f"SELECT {FIELDS},midi FROM community_scores WHERE id=? AND state='approved'",
                                 (key,)).fetchone()
                if not row:
                    raise LibraryError("missing", 404)
                meta = {k: row[k] for k in ("title", "composer", "genre", "license", "credit", "source", "difficulty")}
                part = store.temp / (uuid4().hex + ".part")
                with store.claim(len(row["midi"])):
                    try:
                        part.write_bytes(row["midi"])
                        item = store.add(part, "community.mid", {**meta, "asset": "community:" + key, "provider": "Community"})
                    finally:
                        part.unlink(missing_ok=True)
                db.execute("UPDATE community_scores SET downloads=downloads+1 WHERE id=?", (key,))
                return item
        return await run_in_threadpool(save)

    @api.post("/{key}/{mark}", status_code=204)
    def mark_score(key: str, mark: Literal["star", "report"], request: Request) -> Response:
        owner = user(request)
        limits.claim("community-mark", owner, 30)
        with accounts.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM community_scores WHERE id=? AND state='approved'", (key,)).fetchone():
                raise LibraryError("missing", 404)
            db.execute("INSERT OR IGNORE INTO community_marks VALUES(?,?,?)", (key, owner, mark))
        return Response(status_code=204)
    return api


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Local operator moderation")
    parser.add_argument("action", choices=("list", "approve", "hide"))
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--id")
    args = parser.parse_args()
    accounts = Accounts(args.data)
    with accounts.db() as connection:
        if args.action == "list":
            for row in connection.execute("SELECT id,title,state,(SELECT count(*) FROM community_marks WHERE score=id "
                                          "AND kind='report') reports FROM community_scores ORDER BY shared DESC"):
                print(json.dumps(dict(row), ensure_ascii=True))
        elif not connection.execute("UPDATE community_scores SET state=? WHERE id=?",
                                    ("approved" if args.action == "approve" else "hidden", args.id)).rowcount:
            parser.exit(1, "Unknown share ID\n")
