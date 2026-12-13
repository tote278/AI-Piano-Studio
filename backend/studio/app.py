import json
import sqlite3
import threading
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from . import ai_runtime
from .db import check_database, default_database, initialize
from .diagnostics import snapshot
from .downloads import Downloads
from .history import router
from .library import library_router, staged_upload
from .portable_data import LIMIT, MANAGED, STAGED, apply_restore, build_archive, require_idle, stage
from .provider import LibraryError, Mutopia
from .storage import Store
from .transcription import SharedAI, Transcriptions, ai_router, lease

ROOT = Path(__file__).resolve().parents[2]
SERVER_VERSION = "1.1.0-server-preview.3"


def create_app(database: Path | None = None, assets: Path | None = None, *,
               tenant_store: Store | None = None, shared: SharedAI | None = None,
               tenant_origin: str | None = None) -> FastAPI:
    if tenant_store is None and (ai_runtime.PROFILE not in {"standalone", "server-local"} or (
        ai_runtime.PROFILE == "server-local" and not ai_runtime.LINUX_SERVER
    )):
        raise RuntimeError("Only standalone and Linux server-local profiles are available.")
    server_local = ai_runtime.LINUX_SERVER
    path = tenant_store.path if tenant_store else (database or default_database()).resolve()

    store = tenant_store or Store(path)
    conversions = Transcriptions(store, shared)
    restore_lock = threading.Lock()
    provider = Mutopia()
    jobs = Downloads(store, provider)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        path.parent.mkdir(parents=True, exist_ok=True)
        with lease(path.parent / ".studio-live.lock") as exclusive:
            if not exclusive:
                raise RuntimeError("This data directory is already in use.")
            conversions.wait_for_crashed_worker()
            if server_local and tenant_store is None:
                rollback = apply_restore(path.parent)
                if rollback:
                    print("Backup before restore:", rollback.name, flush=True)
            initialize(path)
            store.setup(discard_inflight=server_local)
            conversions.start()
            try:
                yield
            finally:
                conversions.close()
                jobs.close()

    app = FastAPI(
        title="AI Piano Studio",
        version=SERVER_VERSION if server_local else "1.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    app.state.conversions = conversions

    @app.get("/api/account/status")
    def profile() -> dict[str, str]:
        return {"profile": ai_runtime.PROFILE}

    @app.get("/api/health")
    def health() -> dict[str, str]:
        try:
            check_database(path)
        except sqlite3.Error as error:
            raise HTTPException(503, "Database unavailable") from error
        return {"status": "ok"}

    @app.get("/api/system")
    def system() -> dict[str, object]:
        return snapshot(store, conversions, app.version)

    @app.post("/api/data/backup")
    async def download_backup(request: Request) -> FileResponse:
        preferences = bytearray()
        async for chunk in request.stream():
            preferences.extend(chunk)
            if len(preferences) > 8192:
                raise LibraryError("size", 413)
        try:
            prefs = preferences.decode("utf-8") if preferences else None
            if prefs is not None and not isinstance(json.loads(prefs), dict):
                raise ValueError("preferences")
        except (UnicodeError, ValueError) as error:
            raise LibraryError("backup_invalid") from error
        output = store.temp / (uuid.uuid4().hex + ".backup")
        try:
            await run_in_threadpool(build_archive, path.parent, output, prefs)
        except BaseException:
            output.unlink(missing_ok=True)
            raise
        return FileResponse(
            output,
            media_type="application/zip",
            filename="AI-Piano-Studio-backup.zip",
            background=BackgroundTask(output.unlink, missing_ok=True),
        )

    @app.post("/api/data/restore", status_code=202)
    async def stage_restore(request: Request) -> dict[str, str]:
        def queue(part: Path) -> None:
            with restore_lock:
                with store.db() as db:
                    require_idle(db)
                stage(path.parent, part)

        async with staged_upload(request, store, LIMIT) as part:
            await run_in_threadpool(queue, part)
        return {"status": "restart_required"}

    @app.delete("/api/data/restore", status_code=204)
    def cancel_restore() -> Response:
        # Cancel only the validated application-owned staging directory while the server owns the lease.
        pending = path.parent / STAGED
        with restore_lock:
            if pending.exists():
                import shutil

                shutil.rmtree(pending)
        return Response(status_code=204)

    @app.get("/api/data/status")
    def data_status() -> dict[str, object]:
        restored = path.parent / MANAGED[-1]
        return {
            **({"profile": "server-local"} if server_local else {}),
            "pending": (path.parent / STAGED).is_dir(),
            "restored": json.loads(restored.read_text("utf-8")) if restored.is_file() else None,
        }

    @app.exception_handler(sqlite3.Error)
    async def database_unavailable(request: Request, exc: sqlite3.Error) -> JSONResponse:
        return JSONResponse({"detail": "Database unavailable"}, status_code=503)

    @app.exception_handler(LibraryError)
    async def library_error(request: Request, exc: LibraryError) -> JSONResponse:
        return JSONResponse({"detail": exc.code}, status_code=exc.status)

    @app.exception_handler(OSError)
    async def storage_error(request: Request, exc: OSError) -> JSONResponse:
        return JSONResponse({"detail": "storage"}, status_code=507)

    @app.middleware("http")
    async def local_library(request: Request, call_next: RequestResponseEndpoint) -> Response:
        if server_local or request.url.path.startswith(("/api/library", "/api/ai", "/api/system", "/api/data")):
            try:
                host = request.url.hostname
                origin = request.headers.get("origin")
                effective_origin = str(request.base_url).rstrip("/")
                invalid_origin = origin is not None and origin != effective_origin
                valid_host = (effective_origin == tenant_origin if tenant_origin else
                              host in {"127.0.0.1", "localhost", "::1"})
            except ValueError:
                return JSONResponse({"detail": "local_origin"}, status_code=403)
            if (
                not valid_host
                or invalid_origin
                or request.headers.get("sec-fetch-site") == "cross-site"
                or server_local and (
                    len(request.headers.getlist("host")) != 1 or len(request.headers.getlist("origin")) > 1
                )
                or request.method not in ("GET", "HEAD")
                and request.headers.get("x-studio-library") != "1"
            ):
                return JSONResponse({"detail": "local_origin"}, status_code=403)
        if server_local and request.url.path.startswith("/api/"):
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response
        return await call_next(request)

    app.include_router(library_router(store, provider, jobs))
    app.include_router(ai_router(conversions))
    app.include_router(router(path, tenant_store))
    static = assets if assets is not None else ROOT / "dist"
    if tenant_store is None and static.is_dir():
        app.mount("/", StaticFiles(directory=static, html=True), name="studio")
    return app
