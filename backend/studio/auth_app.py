"""Loopback-only account entry point and principal-based Studio dispatch."""

import hmac
import json
import os
import sqlite3
import time
from asyncio import Lock
from collections import deque
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.background import BackgroundTask
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import community
from .accounts import COOKIE, Accounts, account_environment, csrf, secret_user_key
from .app import ROOT, SERVER_VERSION, create_app
from .diagnostics import working_set
from .library import read_json
from .portable_data import build_archive
from .private_origin import PRIVATE_PROFILE
from .provider import LibraryError
from .storage import Store
from .tls_boundary import TLSBoundary
from .transcription import TERMINAL, SharedAI, lease
from .tunnel_policy import QUICK_ORIGIN, TUNNEL_PROFILE, allowed_path

PRIVATE_VERSION = "1.1.0-server-preview.4"
PRIVATE = ("/api/library", "/api/ai", "/api/sessions")
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data:; media-src 'self' blob:; "
                               "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
}


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Login(Body):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class SignIn(Login):
    remember: bool = False


class Registration(Login):
    name: str = Field(min_length=1, max_length=80)


class PasswordChange(Body):
    current: str = Field(min_length=1, max_length=128)
    replacement: str = Field(min_length=12, max_length=128)


class Preferences(Body):
    values: dict[str, Any]


class AccountUpdate(Body):
    locked: bool | None = None
    quota: int | None = Field(None, ge=65536, le=4096 * 1024**2)
    revoke: bool = False


class Limits:
    def __init__(self) -> None:
        self.rates: dict[tuple[str, str], deque[float]] = {}
        self.limits = {
            "login-ip": self.configured("PIANO_AUTH_LOGIN_PER_MIN", 16, 120),
            "register-ip": self.configured("PIANO_AUTH_REGISTER_PER_10MIN", 6, 100),
            "upload": self.configured("PIANO_AUTH_UPLOAD_PER_MIN", 20, 120),
            "inference": self.configured("PIANO_AUTH_AI_PER_MIN", 15, 120),
        }

    @staticmethod
    def configured(name: str, default: int, ceiling: int) -> int:
        return max(1, min(ceiling, int(os.environ.get(name, str(default)))))

    def claim(self, name: str, subject: str, maximum: int, window: int = 60) -> None:
        maximum = self.limits.get(name, maximum)
        now = time.monotonic()
        if len(self.rates) > 2048:
            self.rates = {k: v for k, v in self.rates.items() if v and v[-1] > now - 600}
            if len(self.rates) > 2048:
                raise LibraryError("rate_limited", 429)
        calls = self.rates.setdefault((name, subject), deque())
        while calls and calls[0] <= now - window:
            calls.popleft()
        if len(calls) >= maximum:
            raise LibraryError("rate_limited", 429)
        calls.append(now)


class Tenants:
    def __init__(self, accounts: Accounts, profile: str, origin: str | None):
        self.accounts = accounts
        self.profile = profile
        self.origin = origin
        self.version = PRIVATE_VERSION if profile == PRIVATE_PROFILE else SERVER_VERSION
        self.began = time.monotonic()
        self.shared = SharedAI(
            limit=max(1, min(64, int(os.getenv("PIANO_AUTH_QUEUE", "12")))),
            per_owner_waiting=max(1, min(12, int(os.getenv("PIANO_AUTH_USER_WAITING", "3")))),
        )
        self.apps: dict[str, FastAPI] = {}
        self.stack = AsyncExitStack()
        self.activate = Lock()

    def store(self, key: str) -> Store:
        return Store(self.accounts.owner_dir(key) / "studio.sqlite3", lambda: self.accounts.quota_for(key))

    async def get(self, key: str) -> FastAPI:
        async with self.activate:
            if key not in self.apps:
                child = create_app(tenant_store=self.store(key), shared=self.shared, tenant_origin=self.origin)
                await self.stack.enter_async_context(child.router.lifespan_context(child))
                self.apps[key] = child
            return self.apps[key]

    async def close(self) -> None:
        for app in self.apps.values():
            app.state.conversions.request_stop()
        await self.stack.aclose()
        self.shared.pool.shutdown(wait=True)

    def dashboard(self) -> dict[str, Any]:
        users = self.accounts.admin_users()
        with self.accounts.db() as db:
            active = db.execute(
                "SELECT count(DISTINCT user_id) FROM sessions WHERE expires>?", (int(time.time()),)
            ).fetchone()[0]
            check = db.execute("PRAGMA quick_check").fetchone()[0]
        running, queued = 0, 0
        workers: list[int | None] = []
        for user in users:
            store = self.store(user["id"])
            if store.path.is_file():
                with store.db() as db:
                    jobs = dict(db.execute("SELECT state,count(*) FROM ai_jobs GROUP BY state"))
                queued += jobs.get("queued", 0)
                running += sum(n for state, n in jobs.items() if state not in (*TERMINAL, "queued"))
            child = self.apps.get(user["id"])
            if child:
                ai = child.state.conversions
                with ai.lock:
                    workers.extend(working_set(p.pid) for p in ai.children.values() if p.poll() is None)
        backup_at = None
        try:
            record = json.loads((self.accounts.folder / ".backup-status.json").read_text("utf-8"))
            if isinstance(record.get("completedAt"), int):
                backup_at = record["completedAt"]
        except (OSError, ValueError, AttributeError):
            pass
        return {
            "version": self.version, "profile": self.profile, "uptimeSeconds": int(time.monotonic() - self.began),
            "backendCpuSeconds": time.process_time(), "lastBackupAt": backup_at,
            "users": len(users), "active": active, "running": running, "queued": queued,
            "storageBytes": sum(self.store(user["id"]).used() for user in users),
            "backendBytes": working_set(os.getpid()), "workers": workers, "sqlite": check,
        }


def require_user(request: Request, *, admin: bool = False) -> dict[str, Any]:
    user = request.state.account
    if user is None:
        raise LibraryError("login_required", 401)
    if admin and user["role"] != "admin":
        raise LibraryError("admin_required", 403)
    return dict(user)


class AuthBoundary:
    def __init__(self, app: ASGIApp, accounts: Accounts, tenants: Tenants, limits: Limits,
                 tls: TLSBoundary | None = None):
        self.app = app
        self.accounts = accounts
        self.tenants = tenants
        self.limits = limits
        self.tls = tls
        self.cookie = tls.cookie if tls else COOKIE
        self.tunnel = tls is not None and tls.profile == TUNNEL_PROFILE

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"]
        api = path.startswith("/api/")

        started = False

        async def protected(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers.update(HEADERS)
                if api or (self.tunnel and path == "/"):
                    headers["Cache-Control"] = "no-store"
                elif self.tunnel and message["status"] in (200, 206, 304):
                    headers["Cache-Control"] = "public, max-age=3600"
            await send(message)

        try:
            if self.tls:
                scope = self.tls.accept(scope)
            if self.tunnel:
                if not allowed_path(path, scope.get("raw_path", b"")):
                    raise LibraryError("missing", 404)
                self.limits.claim("tunnel", "ingress", 600)
            req = Request(scope, receive)
            self.check_origin(req, self.tls.origin if self.tls else None, tunnel=self.tunnel)
            credential = req.cookies.get(self.cookie)
            user = await run_in_threadpool(self.accounts.current, credential) if api and credential else None
            req.state.account = user
            verb = req.method
            supplied = req.headers.get("x-studio-csrf")
            anonymous_entry = path in ("/api/account/login", "/api/account/register")
            if user and credential and not anonymous_entry and (supplied is not None or verb not in ("GET", "HEAD")):
                if not supplied or not supplied.isascii() or not hmac.compare_digest(supplied, csrf(credential)):
                    raise LibraryError("csrf_or_session_changed", 403)
            tenant = any(path == prefix or path.startswith(prefix + "/") for prefix in PRIVATE)
            if tenant:
                tenant_user = require_user(req)
                owner = tenant_user["id"]
                media_scope = req.query_params.get("scope")
                if media_scope is not None and media_scope != tenant_user["session_id"]:
                    raise LibraryError("missing", 404)
                if verb not in ("GET", "HEAD"):
                    if path in {"/api/library/import", "/api/library/downloads"} or path.startswith(
                        ("/api/library/arrangements/", "/api/library/editions/")
                    ):
                        self.limits.claim("upload", owner, 20)
                    if path == "/api/ai/jobs" or path.endswith("/retry"):
                        self.limits.claim("inference", owner, 15)
                if path == "/api/ai/setup":
                    raise LibraryError("admin_required", 403)
                inner = await self.tenants.get(owner)
                await inner(scope, receive, protected)
                return
            if path.startswith("/api/data/"):
                raise LibraryError("operator_only", 403)
            await self.app(scope, receive, protected)
        except (LibraryError, sqlite3.Error) as error:
            if started:
                raise
            status = error.status if isinstance(error, LibraryError) else 503
            detail = error.code if isinstance(error, LibraryError) else "storage"
            response = JSONResponse({"detail": detail}, status_code=status)
            await response(scope, receive, protected)

    @staticmethod
    def check_origin(request: Request, expected_origin: str | None = None, *, tunnel: bool = False) -> None:
        origin = request.headers.get("origin")
        hosts = request.headers.getlist("host")
        try:
            correct_origin = str(request.base_url).rstrip("/")
            host = request.url.hostname
            valid_host = (correct_origin == expected_origin if expected_origin else
                          host in {"127.0.0.1", "localhost", "::1"})
        except ValueError as error:
            raise LibraryError("local_origin", 403) from error
        sites = request.headers.getlist("sec-fetch-site")
        public_navigation = (
            tunnel and expected_origin is not None and QUICK_ORIGIN.fullmatch(expected_origin) is not None
            and request.method == "GET" and request.url.path == "/"
            and request.headers.getlist("sec-fetch-mode") == ["navigate"]
            and request.headers.getlist("sec-fetch-dest") == ["document"]
        )
        if (
            len(hosts) != 1 or not valid_host
            or len(request.headers.getlist("origin")) > 1
            or origin is not None and origin != correct_origin
            or len(sites) > 1 or (sites == ["cross-site"] and not public_navigation)
            or request.method not in ("GET", "HEAD") and (
                origin != correct_origin or request.headers.get("x-studio-library") != "1"
            )
        ):
            raise LibraryError("local_origin", 403)


def create_auth_app(folder: Path, *, public_assets: Path | None = None,
                    tls: TLSBoundary | None = None) -> FastAPI:
    accounts = Accounts(folder, **account_environment())
    profile = tls.profile if tls else "server-auth"
    cookie = tls.cookie if tls else COOKIE
    tenants = Tenants(accounts, profile, tls.origin if tls else None)
    limits = Limits()
    registration = (tls is None or profile == TUNNEL_PROFILE) and os.getenv("PIANO_AUTH_REGISTER", "0") == "1"

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        accounts.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with lease(accounts.folder / ".studio-live.lock") as exclusive:
            if not exclusive:
                raise RuntimeError("This server-auth data directory is in use.")
            accounts.initialize()
            with accounts.db() as catalog:
                community.initialize(catalog)
            try:
                for user in accounts.admin_users():
                    if tenants.store(user["id"]).path.is_file():
                        await tenants.get(user["id"])
                yield
            finally:
                await tenants.close()

    app = FastAPI(lifespan=lifespan, version=tenants.version, openapi_url=None, docs_url=None, redoc_url=None)
    app.include_router(community.router(accounts, tenants, limits))
    app.add_middleware(AuthBoundary, accounts=accounts, tenants=tenants, limits=limits, tls=tls)

    @app.exception_handler(LibraryError)
    async def library_problem(_: Request, error: LibraryError) -> JSONResponse:
        return JSONResponse({"detail": error.code}, status_code=error.status)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        with accounts.db() as db:
            db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        return {"status": "ok"}

    @app.get("/api/account/status")
    def account(request: Request) -> dict[str, Any]:
        user = request.state.account
        return {"profile": profile, "version": tenants.version, "registration": registration, "user": user,
                "csrf": csrf(request.cookies[cookie]) if user else None}

    @app.post("/api/account/register", status_code=201)
    async def register(request: Request) -> dict[str, Any]:
        if not registration:
            raise LibraryError("registration_closed", 403)
        limits.claim("register-ip", request.client.host if request.client else "local", 6, 600)
        form = await read_json(request, Registration)
        return await run_in_threadpool(accounts.create, form.username, form.name, form.password)

    @app.post("/api/account/login")
    async def login(request: Request) -> Response:
        limits.claim("login-ip", request.client.host if request.client else "local", 16, 60)
        form = await read_json(request, SignIn)
        limits.claim("login-user", secret_user_key(form.username.strip()), 6, 60)
        old = request.cookies.get(cookie)
        if request.state.account:
            candidate = request.headers.get("x-studio-csrf", "")
            if not old or not candidate.isascii() or not hmac.compare_digest(candidate, csrf(old)):
                raise LibraryError("csrf_or_session_changed", 403)
        token = await run_in_threadpool(accounts.login, form.username, form.password, old, form.remember)
        result = JSONResponse({"status": "ok"})
        result.set_cookie(cookie, token, **accounts.token_cookie(request.url.scheme, form.remember))
        return result

    @app.post("/api/account/logout", status_code=204)
    def logout(request: Request) -> Response:
        user = require_user(request)
        accounts.revoke(user["id"], user["session_id"])
        response = Response(status_code=204)
        response.delete_cookie(cookie, path="/", httponly=True, samesite="strict", secure=request.url.scheme == "https")
        return response

    @app.get("/api/account/sessions")
    def sessions(request: Request) -> list[dict[str, Any]]:
        return accounts.sessions(require_user(request)["id"])

    @app.delete("/api/account/sessions/{key}", status_code=204)
    def revoke(key: str, request: Request) -> Response:
        accounts.revoke(require_user(request)["id"], key)
        return Response(status_code=204)

    @app.post("/api/account/password", status_code=204)
    async def password(request: Request) -> Response:
        user = require_user(request)
        limits.claim("password", user["id"], 6, 600)
        form = await read_json(request, PasswordChange)
        await run_in_threadpool(accounts.change_password, user["id"], form.current, form.replacement)
        response = Response(status_code=204)
        response.delete_cookie(cookie, path="/", httponly=True, samesite="strict", secure=request.url.scheme == "https")
        return response

    @app.patch("/api/account/preferences", status_code=204)
    async def preferences(request: Request) -> Response:
        user = require_user(request)
        form = await read_json(request, Preferences)
        await run_in_threadpool(accounts.set_preferences, user["id"], form.values)
        return Response(status_code=204)

    @app.get("/api/account/stats")
    async def stats(request: Request) -> dict[str, Any]:
        user = require_user(request)
        await tenants.get(user["id"])
        store = tenants.store(user["id"])
        with store.db() as db:
            practice = db.execute("SELECT count(*) FROM practice_sessions").fetchone()[0]
            songs = db.execute("SELECT count(*) FROM library_songs").fetchone()[0]
            arrangements = db.execute("SELECT count(DISTINCT song) FROM song_sources WHERE json_extract(metadata, '$.parentId') IS NOT NULL").fetchone()[0]
            recent = [row[0] for row in db.execute("SELECT started FROM practice_sessions ORDER BY started DESC LIMIT 8")]
        return {"songs": songs, "arrangements": arrangements, "recentPractice": recent, "practiceSessions": practice, "storageBytes": store.used(), "quota": user["quota"]}

    @app.post("/api/account/export")
    async def my_export(request: Request) -> FileResponse:
        user = require_user(request)
        limits.claim("export", user["id"], 3, 600)
        await tenants.get(user["id"])
        store = tenants.store(user["id"])
        target = store.temp / (uuid4().hex + ".backup")
        try:
            await run_in_threadpool(build_archive, store.path.parent, target, json.dumps(user["preferences"]))
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return FileResponse(target, filename="AI-Piano-Studio-my-data.zip", media_type="application/zip",
                            background=BackgroundTask(target.unlink, missing_ok=True))

    @app.get("/api/system")
    @app.get("/api/admin/summary")
    def admin_summary(request: Request) -> dict[str, Any]:
        require_user(request, admin=True)
        return tenants.dashboard()

    @app.get("/api/admin/users")
    def admin_users(request: Request) -> list[dict[str, Any]]:
        require_user(request, admin=True)
        return accounts.admin_users()

    @app.post("/api/admin/users", status_code=201)
    async def admin_create(request: Request) -> dict[str, Any]:
        admin = require_user(request, admin=True)
        limits.claim("admin-create", admin["id"], 12, 60)
        form = await read_json(request, Registration)
        return await run_in_threadpool(accounts.create, form.username, form.name, form.password, "user", admin["id"])

    @app.patch("/api/admin/users/{key}")
    async def admin_update(key: str, request: Request) -> dict[str, Any]:
        admin = require_user(request, admin=True)
        form = await read_json(request, AccountUpdate)
        return await run_in_threadpool(
            accounts.admin_update, admin["id"], key, locked=form.locked, quota=form.quota, revoke=form.revoke
        )

    @app.get("/api/admin/audit")
    def admin_audit(request: Request) -> list[dict[str, Any]]:
        require_user(request, admin=True)
        return accounts.admin_audit()

    @app.get("/api/admin/jobs")
    def admin_jobs(request: Request) -> list[dict[str, Any]]:
        require_user(request, admin=True)
        jobs = []
        for owner, child in tenants.apps.items():
            for row in child.state.conversions.history():
                if row["state"] not in TERMINAL:
                    jobs.append({"owner": owner, "id": row["id"], "state": row["state"], "created": row["created"]})
        return jobs

    @app.delete("/api/admin/jobs/{owner}/{key}")
    async def admin_cancel(owner: str, key: str, request: Request) -> dict[str, str]:
        admin = require_user(request, admin=True)
        await run_in_threadpool(accounts.quota_for, owner)
        app = await tenants.get(owner)
        job = await run_in_threadpool(app.state.conversions.cancel, key)
        with accounts.db() as db:
            accounts.audit(db, "ai_cancelled", admin["id"], owner)
        return {"id": key, "state": str(job["state"])}

    app.mount("/", StaticFiles(directory=public_assets or ROOT / "dist", html=True), name="studio")
    return app
