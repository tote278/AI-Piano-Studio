"""Verify HTTPS termination over a private Unix socket."""

import hmac
import http.client
import os
import re
import socket
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from starlette.types import Scope

from .private_origin import PRIVATE_COOKIE, PRIVATE_PROFILE, lan_ipv4, private_origin, private_port
from .provider import LibraryError
from .tunnel_policy import TUNNEL_COOKIE, TUNNEL_PROFILE, tunnel_origin

PROXY_HEADER = b"x-piano-proxy-key"
STAGING_COOKIE = "__Host-piano_staging"
STAGING_PROFILE = "server-auth-https"
ORIGIN_PATTERN = re.compile(r"https://localhost:(?:[1-9][0-9]{3,4})")
KEY_PATTERN = re.compile(r"[0-9a-f]{64}")
TLS_PROFILES = {STAGING_PROFILE: ".https-staging", PRIVATE_PROFILE: ".https-private", TUNNEL_PROFILE: ".https-tunnel"}


def prepare_data(folder: Path, profile: str) -> None:
    marker = TLS_PROFILES.get(profile)
    if any((folder / name).exists() for name in TLS_PROFILES.values() if name != marker):
        raise RuntimeError("This data directory belongs to another HTTPS profile.")
    if marker is None:
        return
    identity = folder / marker
    if (folder / "studio.sqlite3").exists() or (
        (folder / "accounts.sqlite3").exists() and not identity.is_file()
    ):
        raise RuntimeError("Use a separate HTTPS data directory.")
    if profile == PRIVATE_PROFILE and folder.stat().st_mode & 0o077:
        raise RuntimeError("The private data directory must have mode 0700.")
    identity.touch(exist_ok=True)


@dataclass(frozen=True)
class TLSBoundary:
    origin: str
    key: str
    socket: Path
    profile: str
    bundle: Path
    bind: str
    listen_port: int

    @classmethod
    def configured(cls, folder: Path, profile: str) -> "TLSBoundary":
        if profile == TUNNEL_PROFILE:
            origin = tunnel_origin(os.environ["PIANO_TLS_ORIGIN"])
            bind = "127.0.0.1"
            listen_port = urlsplit(origin).port or 443
        elif profile == PRIVATE_PROFILE:
            origin = os.environ["PIANO_TLS_ORIGIN"]
            private_origin(origin)
            bind = os.environ["PIANO_PRIVATE_BIND"]
            if bind != "127.0.0.1" and not lan_ipv4(bind):
                raise ValueError("Bind Caddy to exact loopback or an RFC 1918 IPv4 interface.")
            listen_port = private_port(os.environ["PIANO_PRIVATE_PORT"])
        else:
            origin = os.environ.get("PIANO_TLS_ORIGIN", "https://localhost:9443")
            if not ORIGIN_PATTERN.fullmatch(origin) or not 1024 <= int(origin.rsplit(":", 1)[1]) <= 65535:
                raise ValueError("Staging origin must be https://localhost on a dedicated unprivileged port.")
            bind = "127.0.0.1"
            listen_port = int(origin.rsplit(":", 1)[1])
        bundle = Path(os.environ["PIANO_TLS_BUNDLE"]).resolve()
        key_file = bundle / "proxy.token"
        if profile == PRIVATE_PROFILE and (
            bundle.stat().st_mode & 0o077 or (bundle / "private.key").stat().st_mode & 0o077
        ):
            raise ValueError("The private TLS bundle and leaf key must be accessible only by the operator.")
        if key_file.stat().st_mode & 0o077:
            raise ValueError("The staging proxy credential must be readable only by its owner.")
        key = key_file.read_text("ascii").strip()
        if not KEY_PATTERN.fullmatch(key):
            raise ValueError("Invalid staging proxy credential.")
        path = folder / ".proxy" / "studio.sock"
        if len(os.fsencode(path)) > 103:
            raise ValueError("Use a shorter staging data path for the private socket.")
        return cls(origin, key, path, profile, bundle, bind, listen_port)

    @property
    def authority(self) -> str:
        return urlsplit(self.origin).netloc

    @property
    def host(self) -> str:
        return self.authority.rsplit(":", 1)[0]

    @property
    def cookie(self) -> str:
        return {PRIVATE_PROFILE: PRIVATE_COOKIE, TUNNEL_PROFILE: TUNNEL_COOKIE}.get(self.profile, STAGING_COOKIE)

    def accept(self, scope: Scope) -> Scope:
        headers = scope["headers"]
        key = [value for name, value in headers if name == PROXY_HEADER]
        hosts = [value for name, value in headers if name == b"host"]
        if (
            scope.get("client") is not None
            or hosts != [self.authority.encode("ascii")]
            or len(key) != 1
            or not hmac.compare_digest(key[0], self.key.encode("ascii"))
        ):
            raise LibraryError("trusted_proxy_required", 403)
        return {
            **scope,
            "scheme": "https",
            "server": (self.host, self.listen_port),
            "headers": [
                (k, v) for k, v in headers
                if k not in (PROXY_HEADER, b"forwarded", b"x-real-ip") and not k.startswith((b"x-forwarded-", b"cf-"))
            ],
        }

    def https_health(self) -> str:
        import ssl

        context = ssl.create_default_context(cafile=str(self.bundle / "ca.pem"))
        with socket.create_connection((self.bind, self.listen_port), timeout=4) as connection:
            with context.wrap_socket(connection, server_hostname=self.host) as secured:
                request = f"GET /api/health HTTP/1.1\r\nHost: {self.authority}\r\nConnection: close\r\n\r\n"
                secured.sendall(request.encode("ascii"))
                response = http.client.HTTPResponse(secured)
                response.begin()
                if response.status != 200:
                    raise RuntimeError("The configured HTTPS endpoint is not healthy.")
                return response.read(1024).decode("utf-8")

    def health(self) -> str:
        with socket.socket(socket.AddressFamily["AF_UNIX"], socket.SOCK_STREAM) as connection:
            connection.settimeout(4)
            connection.connect(str(self.socket))
            request = (
                f"GET /api/health HTTP/1.1\r\nHost: {self.authority}\r\n"
                f"X-Piano-Proxy-Key: {self.key}\r\nConnection: close\r\n\r\n"
            )
            connection.sendall(request.encode("ascii"))
            response = http.client.HTTPResponse(connection)
            response.begin()
            if response.status != 200:
                raise RuntimeError("The staging backend is not healthy.")
            return response.read(1024).decode("utf-8")
