import hashlib
import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal, TypeVar
from uuid import uuid4

from fastapi import APIRouter, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .downloads import Downloads
from .media import LIMIT, MIDI_LIMIT, MIME
from .provider import LibraryError, Provider
from .storage import Derivation, Store, clean_name

Short = Annotated[str, Query(max_length=160)]
Page = Annotated[int, Query(ge=0, le=10000)]


class Download(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=1, max_length=2048)


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(None, min_length=1, max_length=255)
    favorite: bool | None = None


Body = TypeVar("Body", bound=BaseModel)


async def read_json(request: Request, model: type[Body]) -> Body:
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            raise LibraryError("size", 413)
        body.extend(chunk)
    try:
        return model.model_validate_json(body)
    except ValidationError as exc:
        raise LibraryError("invalid_request") from exc


@asynccontextmanager
async def staged_upload(request: Request, store: Store, maximum: int) -> AsyncIterator[Path]:
    length = request.headers.get("content-length", "")
    n = int(length) if length.isdecimal() else None
    if n is not None and n > maximum:
        raise LibraryError("size", 413)
    allowed = n if n is not None else maximum
    with store.claim(allowed):
        part = store.temp / (uuid4().hex + ".part")
        try:
            with part.open("xb") as f:
                size = 0
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > allowed:
                        raise LibraryError("size", 413)
                    await run_in_threadpool(f.write, chunk)
            yield part
        finally:
            part.unlink(missing_ok=True)


def library_router(store: Store, provider: Provider, jobs: Downloads) -> APIRouter:
    api = APIRouter(prefix="/api/library", tags=["library-v1"])

    @api.get("/providers")
    def providers() -> dict[str, Any]:
        with store.db() as db:
            cache = db.execute(
                "SELECT count(*),coalesce(sum(length(CAST(payload AS BLOB))),0),max(fetched) FROM catalog_cache"
            ).fetchone()
            used = db.execute("SELECT coalesce(sum(size),0) FROM library_songs").fetchone()[0]
        return {
            "version": 1,
            "providers": [provider.name],
            "cachePages": cache[0],
            "cacheBytes": cache[1],
            "lastFetch": cache[2],
            "mediaBytes": used,
        }

    @api.delete("/cache", status_code=204)
    def clear() -> Response:
        with store.db() as db:
            db.execute("DELETE FROM catalog_cache")
        return Response(status_code=204)

    @api.get("/filters")
    def filters(offline: bool = False) -> dict[str, Any]:
        entry = store.cache("filters")
        if entry and (offline or entry[0] > time.time() - 604800):
            return entry[1]
        if offline:
            return {}
        try:
            options = provider.filters()
        except LibraryError:
            if entry:
                return entry[1]
            raise
        store.put_cache("filters", options)
        return options

    @api.get("/catalog")
    @api.get("/search")
    def search(
        q: Short = "",
        composer: Short = "",
        instrument: Short = "",
        genre: Short = "",
        page: Page = 0,
        source: Short = "Mutopia",
        refresh: bool = False,
        offline: bool = False,
    ) -> dict[str, Any]:
        if source != provider.name:
            raise LibraryError("provider")
        key = json.dumps([source, q.strip().casefold(), composer, instrument, genre, page])
        cached = store.cache(key)
        status = "cached"
        error = None
        if offline or (cached and not refresh and cached[0] > time.time() - 86400):
            if not cached:
                result = store.cached_matches(q, composer, instrument, genre, page)
                if not result["items"] and not store.catalog_items():
                    raise LibraryError("no_cache", 503)
            else:
                result = cached[1]
            if offline:
                status = "offline_cache"
        else:
            try:
                result = provider.search(q.strip(), composer, instrument, genre, page)
                if not result["items"]:
                    local = store.cached_matches(q, composer, instrument, genre, page)
                    if local["items"]:
                        result = local
                store.put_cache(key, result)
                status = "online"
            except LibraryError as exc:
                result = cached[1] if cached else store.cached_matches(q, composer, instrument, genre, page)
                if not cached and not result["items"]:
                    raise

                status = "offline_cache"
                error = exc.code
        with store.db() as db:
            items = []
            for item in result["items"]:
                row = db.execute("SELECT song FROM song_sources WHERE asset=?", (item["asset"],)).fetchone()
                items.append({**item, "saved": row[0] if row and store.file(row[0]).is_file() else None})
        return {**result, "items": items, "status": status, "error": error, "page": page}

    editions = Path(__file__).with_name("editions")

    @api.get("/editions")
    def list_editions() -> list[dict[str, Any]]:
        return list(json.loads((editions / "catalog.json").read_text("utf-8")))

    def edition_file(key: str) -> tuple[dict[str, Any], bytes]:
        row = next((item for item in list_editions() if item["id"] == key), None)
        if not row:
            raise LibraryError("missing", 404)
        data = (editions / (row["id"] + ".mid")).read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise LibraryError("metadata", 500)
        return row, data

    @api.get("/editions/{key}")
    def download_edition(key: str) -> Response:
        _, data = edition_file(key)
        return Response(data, media_type="audio/midi", headers={"Content-Disposition": 'attachment; filename="score.mid"'})

    @api.post("/editions/{key}")
    def save_edition(key: str) -> dict[str, Any]:
        row, data = edition_file(key)
        with store.claim(len(data)):
            part = store.temp / (uuid4().hex + ".part")
            try:
                part.write_bytes(data)
                return store.add(part, "mutopia.mid", row)
            finally:
                part.unlink(missing_ok=True)

    @api.get("/songs")
    def songs(q: Short = "", view: Short = "all", sort: Short = "added", page: Page = 0, difficulty: Short = "") -> dict[str, Any]:
        return store.songs(q, view, sort, page, difficulty)

    @api.get("/songs/{key}")
    def song(key: str) -> dict[str, Any]:
        return store.song(key)

    @api.patch("/songs/{key}")
    async def edit(key: str, request: Request) -> dict[str, Any]:
        patch = await read_json(request, Edit)
        return await run_in_threadpool(apply_edit, key, patch)

    def apply_edit(key: str, patch: Edit) -> dict[str, Any]:
        title = patch.title.strip() if patch.title is not None else None
        if title == "" or title is None and patch.favorite is None:
            raise LibraryError("name")
        with store.db() as db:
            db.execute(
                "UPDATE library_songs SET title=coalesce(?,title),favorite=coalesce(?,favorite) WHERE id=?",
                (title, patch.favorite, key),
            )
        return store.song(key)

    @api.post("/songs/{key}/play")
    def played(key: str) -> dict[str, Any]:
        with store.db() as db:
            db.execute("UPDATE library_songs SET played=? WHERE id=?", (datetime.now(UTC).isoformat(), key))
        return store.song(key)

    @api.delete("/songs/{key}", status_code=204)
    def delete(key: str) -> Response:
        store.delete(key)
        return Response(status_code=204)

    @api.get("/assets/{key}")
    def asset(key: str) -> FileResponse:
        r = store.song(key)
        if not r["available"]:
            raise LibraryError("missing", 404)
        return FileResponse(
            store.file(key), media_type=MIME[r["format"]], headers={"X-Content-Type-Options": "nosniff"}
        )

    @api.post("/import")
    async def upload(
        request: Request, name: Annotated[str, Query(min_length=1, max_length=255)], recording: bool = False,
        creator: bool = False, difficulty: Literal["beginner", "intermediate", "advanced"] = "beginner",
    ) -> dict[str, Any]:
        clean_name(name)
        midi = name.lower().endswith((".mid", ".midi"))
        if not midi and (recording or not name.lower().endswith((".mp3", ".wav"))):
            raise LibraryError("format")
        maximum = MIDI_LIMIT if midi else LIMIT
        async with staged_upload(request, store, maximum) as part:
            source = {"provider": "Studio Creator", "asset": "creator:procedural", "level": difficulty} if creator and midi else None
            return await run_in_threadpool(store.add, part, name, source, recording)

    @api.post("/arrangements/{parent}")
    async def arrangement(
        parent: str,
        request: Request,
        name: Annotated[str, Query(min_length=1, max_length=255)],
        level: Literal["beginner", "intermediate", "advanced", "custom"],
    ) -> dict[str, Any]:
        clean_name(name)
        if not name.lower().endswith((".mid", ".midi")):
            raise LibraryError("format")
        store.file(parent)  # Validate the content-addressed ID before staging.
        async with staged_upload(request, store, MIDI_LIMIT) as part:
            return await run_in_threadpool(store.add, part, name, derivation=Derivation(parent, level))

    @api.get("/downloads")
    def downloads() -> list[dict[str, Any]]:
        return jobs.list()

    @api.post("/downloads")
    async def start(request: Request) -> dict[str, Any]:
        body = await read_json(request, Download)
        return await run_in_threadpool(jobs.start, body.url)

    @api.get("/downloads/{key}")
    def status(key: str) -> dict[str, Any]:
        return jobs.get(key)

    @api.delete("/downloads/{key}")
    def cancel(key: str) -> dict[str, Any]:
        return jobs.cancel(key)

    return api
