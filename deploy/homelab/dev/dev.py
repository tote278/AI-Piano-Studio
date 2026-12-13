#!/usr/bin/env python3
"""Operate the isolated Studio demo on the local Docker Engine."""

import argparse
import fcntl
import http.client
import ipaddress
import json
import os
import re
import secrets
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from backend.studio.tunnel_policy import LOCAL_ORIGIN, PUBLIC_PATHS, QUICK_ORIGIN, tunnel_origin  # noqa: E402

STATE = Path("/var/lib/piano-studio-dev")
DOCKER = ("docker", "--context", "default")
COMPOSE = (*DOCKER, "compose", "-p", "piano-studio-dev", "-f", str(HERE / "compose.yaml"),
           "--profile", "local", "--profile", "edge")
EMPTY_ENV = {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"}
EDGE_URL = re.compile(r"(?<![a-zA-Z0-9./-])https://[a-z0-9-]+\.trycloudflare\.com(?=[\s|]|$)")
ONLINE = STATE / "control/enabled"


def command(*args, capture=False, timeout=180, env=None, **kwargs):
    return subprocess.run(args, check=True, timeout=timeout, capture_output=capture, text=True,
                          env=env or EMPTY_ENV, **kwargs).stdout


def compose(*args, origin=LOCAL_ORIGIN, config="Caddyfile.maintenance", **kwargs):
    env = {**EMPTY_ENV, "DEV_STATE": str(STATE), "DEV_ORIGIN": tunnel_origin(origin),
           "DEV_REGISTRATION": "1" if (STATE / "registration-enabled").is_file() else "0",
           "DEV_PATHS": PUBLIC_PATHS, "DEV_CADDY_CONFIG": config}
    return command(*COMPOSE, *args, env=env, **kwargs)


def install_directory(path, uid=0):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or not path.is_dir():
        raise RuntimeError("Expected a private directory.")
    os.chmod(path, 0o700)
    os.chown(path, uid, uid)


def prepare():
    for directory in ("tls", "edge", "probe", "control", "backups"):
        install_directory(STATE / directory, uid=10001 if directory != "control" else 0)
    os.chmod(STATE / "control", 0o755)
    if not (STATE / "tls/ca.pem").exists():
        # A loopback-only leaf. Keep the CA key in the operator's private state.
        openssl = ("openssl",)
        ca_key, ca = STATE / "ca.key", STATE / "tls/ca.pem"
        cert, key, req = (STATE / "tls" / name for name in ("localhost.pem", "localhost.key", "localhost.csr"))
        extensions = STATE / "localhost.ext"
        extensions.write_text("subjectAltName=DNS:localhost\nextendedKeyUsage=serverAuth\n", "ascii")
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        command(*openssl, "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                "-nodes", "-days", "365", "-subj", "/CN=Studio Dev Loopback CA", "-keyout", ca_key, "-out", ca,
                **quiet)
        command(*openssl, "req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                "-nodes", "-subj", "/CN=localhost", "-keyout", key, "-out", req, **quiet)
        command(*openssl, "x509", "-req", "-in", req, "-CA", ca, "-CAkey", ca_key, "-CAcreateserial",
                "-days", "365", "-extfile", extensions, "-out", cert, **quiet)
        for path in (cert, key):
            os.chown(path, 10001, 10001)
        req.unlink()


def rotate_key():
    temporary = STATE / "tls/.next"
    temporary.write_text(secrets.token_hex(32) + "\n", "ascii")
    os.chown(temporary, 10001, 10001)
    temporary.replace(STATE / "tls/proxy.token")


def clear_ingress():
    ONLINE.unlink(missing_ok=True)
    (STATE / "public-url").unlink(missing_ok=True)


def stop():
    clear_ingress()
    compose("down", "--timeout", "45")


def offline(*args):
    compose("run", "--no-deps", "--rm", "--entrypoint", "python", "studio-dev",
            "-m", "backend.studio.auth_ops", *args)


def revoke():
    compose("run", "--no-deps", "--rm", "-T", "--entrypoint", "python", "studio-dev",
            "-m", "backend.studio.auth_ops", "revoke-all-dev")


def start():
    if running("caddy-local") and running("studio-dev") and not running("cloudflared"):
        print(LOCAL_ORIGIN)
        return
    stop()
    rotate_key()
    revoke()
    compose("up", "-d", "--wait", "--wait-timeout", "60", "studio-dev", "caddy-local")
    command("curl", "--fail", "--silent", "--show-error", "--retry", "3", "--cacert", STATE / "tls/ca.pem",
            LOCAL_ORIGIN + "/api/health")
    print(f"\n{LOCAL_ORIGIN}")


def running(service):
    return bool(compose("ps", "--status", "running", "-q", service, capture=True).strip())


def unix_request(path, origin, endpoint, *, host=None, extra=None):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(5)
        sock.connect(str(path))
        headers = {"Host": host or origin.removeprefix("https://"), "Connection": "close", **(extra or {})}
        data = "\r\n".join([f"GET {endpoint} HTTP/1.1", *(f"{k}: {v}" for k, v in headers.items()), "", ""])
        sock.sendall(data.encode("ascii"))
        result = http.client.HTTPResponse(sock)
        result.begin()
        return result.status, result.getheader("Cache-Control"), result.read(4096)


def candidate_origin():
    deadline = time.monotonic() + 65
    cid = compose("ps", "--all", "-q", "cloudflared", capture=True).strip()
    if not cid:
        raise RuntimeError("Missing Dev connector container.")
    while time.monotonic() < deadline:
        # Read exactly this container's logs. Avoid accepting URLs from HTTP input or arbitrary redirects.
        result = subprocess.run([*DOCKER, "logs", cid], capture_output=True, check=True,
                                text=True, env=EMPTY_ENV, timeout=10)
        log = result.stdout + result.stderr
        if not running("cloudflared"):
            exit_code = command(*DOCKER, "inspect", "--format", "{{.State.ExitCode}}", cid, capture=True).strip()
            messages = re.findall(r"(?i)\b(?:status(?:_code| code)?[= :]+[45]\d\d|429 Too Many Requests|"
                                  r"too many requests|timeout|no such host|connection refused|"
                                  r"tls handshake|network is unreachable|unexpected status code|"
                                  r"failed to unmarshal|certificate has expired|context deadline exceeded)\b", log)
            reason = ", ".join(dict.fromkeys(messages)) or "no recognized transport error"
            raise RuntimeError(f"Dev connector exited {exit_code} during registration ({reason}).")
        origins = set(EDGE_URL.findall(log))
        if len(origins) > 1:
            raise RuntimeError("Cloudflared announced multiple hostnames.")
        if origins and "Registered tunnel connection" in log:
            origin = origins.pop()
            if QUICK_ORIGIN.fullmatch(origin):
                return origin
        time.sleep(1)
    raise RuntimeError("Cloudflared did not register a Quick Tunnel.")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def edge_request_via_doh(opener, origin, path="/api/health", headers=None):
    hostname = urlsplit(origin).hostname
    query = urlencode({"name": hostname, "type": "A"})
    request = urllib.request.Request("https://cloudflare-dns.com/dns-query?" + query,
                                     headers={"Accept": "application/dns-json"})
    with opener.open(request, timeout=5) as response:
        answer = json.loads(response.read(16_384))
    addresses = [ipaddress.IPv4Address(item["data"]) for item in answer.get("Answer", ())
                 if item.get("type") == 1 and item.get("name", "").rstrip(".") == hostname]
    address = next((ip for ip in addresses if ip.is_global), None)
    if answer.get("Status") != 0 or address is None:
        raise OSError("No public address from Cloudflare DNS.")
    context = ssl.create_default_context()
    with closing(http.client.HTTPSConnection(hostname, context=context, timeout=5)) as connection:
        with socket.create_connection((str(address), 443), timeout=5) as raw:
            connection.sock = context.wrap_socket(raw, server_hostname=hostname)
            connection.request("GET", path, headers={"User-Agent": "Piano-Studio-Dev-Check/1.0", **(headers or {})})
            result = connection.getresponse()
            return result.status, result.headers, result.read(4096).strip()


def edge_homepage(origin):
    if not QUICK_ORIGIN.fullmatch(origin):
        raise ValueError("Invalid public origin for homepage check.")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    headers = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
    status, response, body = edge_request_via_doh(opener, origin, "/", headers)
    if status != 200 or response.get_content_type() != "text/html" or b'id="root"' not in body:
        raise RuntimeError(f"Public homepage check failed (HTTP {status}).")


def edge_health(origin, expected):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    deadline = time.monotonic() + 95
    outcomes = set()
    while time.monotonic() < deadline:
        request = urllib.request.Request(origin + "/api/health", headers={"User-Agent": "Piano-Studio-Dev-Check/1.0"})
        try:
            response = None
            try:
                response = opener.open(request, timeout=5)
            except urllib.error.HTTPError as error:
                response = error
            except urllib.error.URLError as error:
                if not isinstance(error.reason, socket.gaierror):
                    raise
                status, headers, body = edge_request_via_doh(opener, origin)
            if response is not None:
                with response:
                    status, headers, body = response.code, response.headers, response.read(4096).strip()
        except (OSError, http.client.HTTPException) as error:
            detail = type(getattr(error, "reason", error)).__name__
            if detail not in outcomes:
                outcomes.add(detail)
                print(f"HTTPS {expected} probe: {detail}", flush=True)
            time.sleep(2)
            continue
        maintenance = headers.get("X-Piano-Maintenance") == "phase15c3"
        valid = ((status == 503 and (maintenance or body == b"Demo maintenance")) if expected == "maintenance"
                 else status == 200 and body == b'{"status":"ok"}')
        if valid:
            print(f"HTTPS {expected} verified (HTTP {status}).", flush=True)
            return
        detail = f"HTTP {status}, maintenance marker={maintenance}, cf={bool(headers.get('CF-Ray'))}"
        if detail not in outcomes:
            outcomes.add(detail)
            print(f"HTTPS {expected} probe: {detail}", flush=True)
        time.sleep(2)
    raise RuntimeError(f"HTTPS {expected} did not pass: {', '.join(sorted(outcomes))}.")


def check_candidate(origin):
    probe = STATE / "probe/origin.sock"
    navigation = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
    checks = (
        ("/?utm_source=chatgpt.com", 200, None, navigation),
        ("/", 403, None, {**navigation, "Sec-Fetch-Dest": "iframe"}),
        ("/", 403, None, {**navigation, "Sec-Fetch-Mode": "cors"}),
        ("/api/health", 200, None, {}),
        ("/api/health", 421, "invalid.example", {}),
        ("/api/account/status", 403, None, {"Origin": "https://invalid.example"}),
        ("/api/account/status", 403, None, {"Sec-Fetch-Site": "cross-site"}),
        ("/api/account/status", 200, None, {"X-Forwarded-Host": "invalid.example", "CF-Connecting-IP": "192.0.2.4"}),
        ("/api/library/songs", 401, None, {}),
        ("/api/admin/users", 404, None, {}),
        ("/api/system", 404, None, {}),
        ("/api/data/backup", 404, None, {}),
        ("/api/library/downloads", 404, None, {}),
    )
    status, cache, body = unix_request(probe, origin, "/api/account/status")
    registration_enabled = (STATE / "registration-enabled").is_file()
    if status != 200 or cache != "no-store" or json.loads(body).get("registration") is not registration_enabled:
        raise RuntimeError("Registration policy does not match the operator configuration.")
    for path, expected, host, headers in checks:
        status, cache, _ = unix_request(probe, origin, path, host=host, extra=headers)
        if status != expected or cache != "no-store":
            raise RuntimeError(f"Private candidate probe {path}: expected {expected}, got {status}.")


def public():
    print("Temporary HTTPS demo: random trycloudflare.com hostname, demo registry, guest piano,")
    print("signed-in AI, saved library and practice. Admin, diagnostics and backups stay private.")
    print("Studio: 2 CPUs, 1536 MiB, one AI worker. Close with the stop command or Ctrl+C.")
    if input("Type OPEN PIANO DEMO to authorize a temporary public URL: ") != "OPEN PIANO DEMO":
        raise RuntimeError("Public launch cancelled.")
    stop()
    rotate_key()
    revoke()
    try:
        compose("up", "-d", "caddy-dev")
        compose("up", "-d", "cloudflared")
        origin = candidate_origin()
        print(f"Candidate maintenance origin: {origin}", flush=True)
        edge_health(origin, "maintenance")
        command(sys.executable, HERE / "network_check.py", "--live")
        compose("up", "-d", "--wait", "--wait-timeout", "60", "studio-dev", "caddy-dev",
                origin=origin, config="Caddyfile.public")
        edge_health(origin, "maintenance")
        check_candidate(origin)
        if not running("cloudflared") or candidate_origin() != origin:
            raise RuntimeError("The original tunnel is no longer available.")
        staged = STATE / "control/.next"
        staged.touch()
        staged.chmod(0o444)
        staged.replace(ONLINE)
        edge_health(origin, (200, b'{"status":"ok"}'))
        edge_homepage(origin)
        (STATE / "public-url").write_text(origin + "\n", "ascii")
        identity = connector_instance()
        print(origin, flush=True)
        return origin, identity
    except BaseException:
        stop()
        revoke()
        raise


def connector_instance():
    cid = compose("ps", "-q", "cloudflared", capture=True).strip()
    if not cid:
        raise RuntimeError("Cloudflared is no longer running.")
    state = command(*DOCKER, "inspect", "--format", "{{.State.Running}} {{.State.StartedAt}}",
                    cid, capture=True, timeout=10).strip()
    if not state.startswith("true "):
        raise RuntimeError("Cloudflared is no longer running.")
    return cid, state


def monitor_public(origin, identity):
    receipt = STATE / "public-url"
    alive = True

    def closing(*_):
        nonlocal alive
        alive = False

    signal.signal(signal.SIGTERM, closing)
    signal.signal(signal.SIGINT, closing)
    try:
        while alive and receipt.is_file() and receipt.read_text("ascii").strip() == origin:
            if connector_instance() != identity:
                raise RuntimeError("Cloudflared restarted. The prior approval has expired.")
            time.sleep(2)
    finally:
        with (STATE / ".operator-lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            if receipt.is_file() and receipt.read_text("ascii").strip() == origin:
                stop()
                revoke()

def status():
    compose("ps", "--all")
    if ONLINE.exists() and (STATE / "public-url").exists() and running("cloudflared") and running("caddy-dev"):
        print("Public:", (STATE / "public-url").read_text("ascii").strip())
    elif running("caddy-local"):
        print("Loopback:", LOCAL_ORIGIN)
    else:
        print("Public disabled. Check container statuses above.")
    if running("studio-dev"):
        compose("exec", "-T", "studio-dev", "python", "-m", "backend.studio.server", "status")
        compose("exec", "-T", "studio-dev", "python", "-c",
                "from backend.studio import ai_runtime; print('Basic Pitch CPU ready:', ai_runtime.ready())")
    if running("cloudflared"):
        compose("exec", "-T", "cloudflared", "cloudflared", "--version")


def backup(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}\.zip", name):
        raise RuntimeError("Use a new filename ending in .zip.")
    if ONLINE.exists() or (STATE / "public-url").exists() or compose("ps", "-q", "--status", "running", capture=True).strip():
        raise RuntimeError("Stop the Dev stack in the approved maintenance window before backup.")
    compose("run", "--no-deps", "--rm", "-T", "-v", f"{STATE}/backups:/backup", "--entrypoint", "python",
            "studio-dev", "-m", "backend.studio.auth_ops", "backup", "--archive", f"/backup/{name}",
            timeout=600)
    command("sha256sum", STATE / "backups" / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "start", "status", "logs", "stop", "disable-public", "backup",
                                           "enable-public", "create-demo", "trust-file", "verify-network"))
    parser.add_argument("archive", nargs="?")
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.exit(1, "Run with sudo in the Ubuntu Home Lab terminal.\n")
    os.umask(0o077)
    install_directory(STATE)
    try:
        activation = None
        with (STATE / ".operator-lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            prepare()
            match args.action:
                case "build":
                    if not (STATE / "tls/proxy.token").is_file():
                        rotate_key()
                    compose("build", "studio-dev", timeout=900)
                    compose("pull", "cloudflared", timeout=180)
                    compose("run", "--no-deps", "--rm", "-T", "cloudflared", "--version")
                    help_text = compose("run", "--no-deps", "--rm", "-T", "cloudflared", "tunnel",
                                        "--no-autoupdate", "--protocol", "http2", "--url", "http://caddy-dev:8080",
                                        "--help", capture=True)
                    if "--url" not in help_text:
                        raise RuntimeError("The pinned connector lacks the required Quick Tunnel flags.")
                    print("Quick Tunnel CLI verified. Email flag available:", "--allowed-mail" in help_text)
                case "start":
                    start()
                case "status":
                    status()
                case "logs":
                    compose("logs", "--tail", "80")
                case "stop" | "disable-public":
                    if args.action == "disable-public" and not (STATE / "public-url").is_file():
                        print("No active public demo.")
                        return
                    stop()
                    if (STATE / "tls/proxy.token").is_file():
                        revoke()
                case "create-demo":
                    if not (STATE / "tls/proxy.token").is_file():
                        rotate_key()
                    stop()
                    offline("create-demo")
                case "backup":
                    if not args.archive:
                        parser.error("backup requires a .zip filename")
                    backup(args.archive)
                case "trust-file":
                    print((STATE / "tls/ca.pem").read_text("ascii"), end="")
                case "verify-network":
                    command(sys.executable, HERE / "network_check.py")
                case "enable-public":
                    activation = public()
        if activation:
            monitor_public(*activation)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError, http.client.HTTPException) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
