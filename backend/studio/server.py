"""Single-process Linux entry point and loopback-only operations client."""
import argparse
import asyncio
import json
import os
import secrets
import shutil
import time
import urllib.request
from pathlib import Path

import uvicorn

from . import ai_runtime
from .app import create_app
from .db import default_database
from .private_origin import PRIVATE_PROFILE, san_kind
from .tls_boundary import TLS_PROFILES, TLSBoundary, prepare_data
from .transcription import lease
from .tunnel_policy import TUNNEL_PROFILE

CONTAINER = (ai_runtime.ROOT / ".container").is_file()
LOCK = ".server-launcher.lock"
STATUS = ".server-running.json"
STOP = ".server-stop"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def running_url(folder: Path, tls: TLSBoundary | None = None) -> tuple[str, str]:
    with lease(folder / LOCK) as free:
        if free:
            raise RuntimeError("Studio server-local is stopped.")
    state = json.loads((folder / STATUS).read_bytes())
    url = state["url"]
    valid = url == tls.origin if tls else (
        url.startswith("http://127.0.0.1:") and url.rsplit(":", 1)[1].isdecimal()
    )
    if not valid:
        raise RuntimeError("The server URL is invalid.")
    return url, state["token"]


async def serve(folder: Path, port: int, log: str, tls: TLSBoundary | None = None) -> None:
    if not ai_runtime.ready():
        raise RuntimeError("Run the Linux bootstrap to verify the CPU runtime and model.")
    if not (ai_runtime.ROOT / "dist/index.html").is_file():
        raise RuntimeError("Build the frontend with npm run build.")
    with lease(folder / LOCK) as free:
        if not free:
            raise RuntimeError("This server data directory already has a launcher.")
        prepare_data(folder, ai_runtime.PROFILE)
        if tls:
            tls.socket.parent.mkdir(mode=0o700, exist_ok=True)
            if tls.socket.parent.stat().st_mode & 0o077:
                raise RuntimeError("The staging socket directory must be private.")
            if tls.socket.exists():
                if not tls.socket.is_socket():
                    raise RuntimeError("The staging socket path is occupied.")
                tls.socket.unlink()
        status, signal = folder / STATUS, folder / STOP
        status.unlink(missing_ok=True)
        signal.unlink(missing_ok=True)
        token = secrets.token_hex(24)
        authenticated = ai_runtime.PROFILE in {"server-auth", *TLS_PROFILES}
        if authenticated:
            if not tls and (CONTAINER or port == 8766):
                raise RuntimeError("Use a separate Windows/WSL loopback port for server-auth.")
            from .auth_app import create_auth_app

            app = create_auth_app(folder, tls=tls)
        else:
            app = create_app()
        config = uvicorn.Config(
            app, host="0.0.0.0" if CONTAINER else "127.0.0.1",
            port=port, uds=str(tls.socket) if tls else None, access_log=False, proxy_headers=False, log_level=log,
            timeout_graceful_shutdown=25,
        )
        http = uvicorn.Server(config)
        task = asyncio.create_task(http.serve())
        proxy: asyncio.subprocess.Process | None = None
        try:
            published = False
            while not task.done():
                if http.started and not published:
                    if tls:
                        url = tls.origin
                        if not CONTAINER:
                            private = tls.profile == PRIVATE_PROFILE
                            leaf = "private" if private else "localhost"
                            config_name = "Caddyfile.private" if private else "Caddyfile.staging"
                            env = {
                                **os.environ, "PIANO_CADDY_PORT": str(tls.listen_port),
                                "PIANO_CADDY_BIND": tls.bind, "PIANO_TLS_SOCKET": str(tls.socket),
                                "PIANO_TLS_CERT": str(tls.bundle / f"{leaf}.pem"),
                                "PIANO_TLS_CERT_KEY": str(tls.bundle / f"{leaf}.key"),
                                "PIANO_CADDY_CONFIG": str(ai_runtime.ROOT / "deploy" / config_name),
                            }
                            if private:
                                env["PIANO_PRIVATE_HOST"] = tls.host
                                env["PIANO_PRIVATE_SAN_KIND"] = san_kind(tls.host)
                                env["XDG_DATA_HOME"] = str(tls.socket.parent / "caddy-data")
                                env["XDG_CONFIG_HOME"] = str(tls.socket.parent / "caddy-config")
                            if not env.get("PIANO_CADDY_BIN"):
                                raise RuntimeError("Set PIANO_CADDY_BIN to a verified Caddy executable.")
                            proxy = await asyncio.create_subprocess_exec(
                                "sh", str(ai_runtime.ROOT / "scripts/caddy_staging.sh"),
                                env=env, stdin=asyncio.subprocess.DEVNULL,
                            )
                    else:
                        actual = http.servers[0].sockets[0].getsockname()[1]
                        url = f"http://127.0.0.1:{actual}"
                    staged = status.with_suffix(".tmp")
                    staged.write_text(json.dumps({"url": url, "token": token}))
                    staged.replace(status)
                    print(f"Studio {ai_runtime.PROFILE} {url}", flush=True)
                    published = True
                if proxy and proxy.returncode is not None:
                    raise RuntimeError("The staging proxy stopped.")
                if signal.is_file() and signal.read_text() == token:
                    http.should_exit = True
                await asyncio.sleep(0.1)
            await task
            if not published:
                raise RuntimeError("Studio did not start.")
        finally:
            http.should_exit = True
            try:
                await task
            finally:
                if proxy and proxy.returncode is None:
                    proxy.terminate()
                    try:
                        await asyncio.wait_for(proxy.wait(), timeout=6)
                    except TimeoutError:
                        proxy.kill()
                        await proxy.wait()
                status.unlink(missing_ok=True)
            signal.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("serve", "status", "stop", "backup", "restore"))
    parser.add_argument("archive", nargs="?", type=Path)
    args = parser.parse_args()
    if not ai_runtime.LINUX_SERVER or not os.environ.get("PIANO_STUDIO_DATA"):
        parser.exit(1, "The Linux server-local profile requires a separate PIANO_STUDIO_DATA directory.\n")
    folder = default_database().resolve().parent
    os.umask(0o077)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        profile = ai_runtime.PROFILE
        if profile == TUNNEL_PROFILE and not CONTAINER:
            raise RuntimeError("Use the isolated dev Compose deployment for server-auth-tunnel.")
        if profile == PRIVATE_PROFILE and CONTAINER:
            raise RuntimeError("The private pilot uses the native WSL profile.")
        tls = TLSBoundary.configured(folder, profile) if profile in TLS_PROFILES else None
        if args.action == "serve":
            default_port = "8767" if ai_runtime.PROFILE == "server-auth" else "8766"
            asyncio.run(serve(folder, int(os.getenv("PIANO_SERVER_PORT", default_port)), os.getenv("PIANO_LOG_LEVEL", "info"), tls))
            return
        if ai_runtime.PROFILE in {"server-auth", *TLS_PROFILES} and args.action in {"backup", "restore"}:
            raise RuntimeError("Use the operator maintenance CLI for a v5 server backup or restore.")
        url, token = running_url(folder, tls)
        if args.action == "stop":
            staged = folder / (".stop-" + secrets.token_hex(6))
            staged.write_text(token)
            staged.replace(folder / STOP)
            deadline = time.monotonic() + 50
            while time.monotonic() < deadline:
                with lease(folder / LOCK) as free:
                    if free:
                        return
                time.sleep(0.1)
            raise RuntimeError("Server is still shutting down.")
        if args.action == "status":
            if tls:
                local = tls.health()
                print(url, local if CONTAINER else tls.https_health())
                return
            with OPENER.open(url + "/api/health", timeout=4) as response:
                print(url, response.read().decode())
            return
        if args.archive is None:
            raise RuntimeError("Specify a backup ZIP path.")
        headers = {"X-Studio-Library": "1"}
        if args.action == "backup":
            request = urllib.request.Request(url + "/api/data/backup", data=b"", headers=headers)
            with OPENER.open(request, timeout=300) as response, args.archive.open("xb") as out:
                shutil.copyfileobj(response, out)
        else:
            headers["Content-Length"] = str(args.archive.stat().st_size)
            with args.archive.open("rb") as source:
                request = urllib.request.Request(url + "/api/data/restore", data=source, headers=headers)
                with OPENER.open(request, timeout=300) as response:
                    print(response.read().decode())
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
