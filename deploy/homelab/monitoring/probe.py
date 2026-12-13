"""Fixed-endpoint WSL health checks. Run under the host service account (root)."""
import http.client
import ipaddress
import json
import os
import re
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "dev"))
import dev  # noqa: E402

sys.path.insert(0, str(HERE.parent / "scripts"))
from backup_health import FILENAME  # noqa: E402
from tls_maintenance import date_field, issuer_for  # noqa: E402

STATE = Path("/var/lib/piano-monitoring")
TRUST = ROOT / ".release-build"
NAMES = {
    "portainer": "Core / Portainer 9446", "piano": "Core / Piano Docker 9448",
    "native": "Optional / Auth Native 8767", "staging": "Optional / HTTPS Staging 9443",
    "preview": "Optional / Private Preview 9445", "local": "Development / Dev local 9460",
    "public": "Development / Quick Tunnel", "remote": "Remote / Tailscale 10446",
    "backup": "Core / Monitoring backup (7 days)",
    "certs": "Core / Private TLS expiry (14 days)",
}
CADENCE = {k: (300 if k in {"public", "backup", "certs"} else 60) for k in NAMES}


def local_http(port, path, ca=None, host="localhost", authority=None, check_issuer=False):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.connect()
        days = None
        if ca:
            connection.sock = ssl.create_default_context(cafile=str(ca)).wrap_socket(
                connection.sock, server_hostname=host)
            expiry = connection.sock.getpeercert()["notAfter"]
            days = int((ssl.cert_time_to_seconds(expiry) - time.time()) // 86400)
            if check_issuer:
                pem = ssl.DER_cert_to_PEM_cert(connection.sock.getpeercert(binary_form=True)).encode()
                issuer = issuer_for(pem, ca)
                ca_days = (date_field(issuer, "-enddate") - datetime.now(UTC)).days
                if ca_days < 14:
                    raise ValueError(f"Issuing CA expires in {ca_days} days on {port}")
        connection.request("GET", path, headers={"Host": authority or f"{host}:{port}"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        return json.loads(response.read(4096)), days
    finally:
        connection.close()


def check(key):
    if key == "certs":
        warnings = []
        for target in ("portainer", "piano", "staging", "preview", "local"):
            try:
                _, days = service_health(target, check_issuer=True)
            except ConnectionRefusedError:
                if target != "local":
                    raise
                continue
            if days < 14:
                warnings.append(f"{target}: {days}d")
        if warnings:
            raise ValueError("Renew TLS: " + ", ".join(warnings))
        return "TLS validity exceeds 14 days"
    if key == "remote":
        raise ValueError("Pending policy and certificate approval")
    if key == "backup":
        archives = list((STATE / "backups").glob("*.tar.gpg"))
        if not archives or time.time() - max(p.stat().st_mtime for p in archives) > 7 * 86400:
            raise ValueError("No monitoring backup within 7 days")
        overdue = []
        for target in ("piano", "dev"):
            receipts = Path("/var/lib/piano-home-backups", target).glob("*.verified")
            newest = max((path.stat().st_mtime for path in receipts
                          if path.with_suffix(".zip.gpg").is_file()
                          and path.with_suffix(".zip.gpg.sha256").is_file()), default=0)
            if time.time() - newest > 7 * 86400:
                overdue.append(target)
        if overdue:
            raise ValueError("No verified encrypted backup within 7 days: " + ", ".join(overdue))
        return "Verified backups within 7 days: Kuma, Piano Docker, Dev"
    if key == "public":
        if not dev.ONLINE.is_file():
            raise ValueError("Public gate closed")
        origin = (dev.STATE / "public-url").read_text("ascii").strip()
        if not dev.QUICK_ORIGIN.fullmatch(origin):
            raise ValueError("Invalid gate receipt")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), dev.NoRedirect())
        status, _, body = dev.edge_request_via_doh(opener, origin)
        if status != 200 or json.loads(body) != {"status": "ok"}:
            raise ValueError(f"Public health failed (HTTP {status})")
        return "HTTPS verified: " + urllib.parse.urlsplit(origin).hostname
    _, days = service_health(key)
    return "HTTP 200" if days is None else f"HTTPS 200, certificate valid for {days} days"


def service_health(key, check_issuer=False):
    endpoints = {
        "native": (8767, None), "staging": (9443, TRUST / "phase15a-trust/ca.pem"),
        "piano": (9448, TRUST / "phase15c1-trust/piano.pem"),
        "portainer": (9446, TRUST / "phase15c1-trust/management.pem"),
        "local": (9460, dev.STATE / "tls/ca.pem"), "preview": (9445, TRUST / "phase15b-trust/ca-lan.pem"),
    }
    port, ca = endpoints[key]
    host, authority = "localhost", None
    if key == "preview":
        cfg = json.loads((ROOT / "tests/phase15b-lan-tls.json").read_text())
        candidate = urllib.parse.urlsplit(cfg["candidateUrl"])
        host = str(ipaddress.IPv4Address(candidate.hostname))
        authority = f"{host}:{candidate.port}"
    path = "/api/status" if key == "portainer" else "/api/health"
    body, days = local_http(port, path, ca, host, authority, check_issuer)
    if not (body.get("Version") if key == "portainer" else body.get("status") == "ok"):
        raise ValueError("Unexpected health payload")
    return body, days


def measure(key):
    start = time.monotonic()
    try:
        message = check(key)
        status = "up"
    except ssl.SSLCertVerificationError as error:
        status, message = "down", "TLS: " + error.verify_message
    except (OSError, ValueError, http.client.HTTPException, KeyError, subprocess.CalledProcessError) as error:
        status = "down"
        message = str(error) if isinstance(error, ValueError) else type(error).__name__
    return status, message, round((time.monotonic() - start) * 1000)


def send(token, result):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{16,128}", token):
        raise ValueError("Invalid push configuration")
    status, msg, elapsed = result
    query = urllib.parse.urlencode(dict(status=status, msg=msg, ping=elapsed))
    conn = http.client.HTTPConnection("127.0.0.1", 3001, timeout=5)
    try:
        conn.request("GET", "/api/push/" + token + "?" + query)
        res = conn.getresponse()
        return res.status == 200 and json.loads(res.read(1024)).get("ok") is True
    finally:
        conn.close()


def run():
    config = STATE / "push.json"
    failures, schedule = {}, {}
    while True:
        if time.monotonic() >= schedule.get("backup_health", 0):
            status, message, _ = measure("backup")
            publish_json(STATE / "health" / FILENAME, {"status": status, "message": message}, 0o644)
            schedule["backup_health"] = time.monotonic() + 30
        if config.exists():
            stat = config.stat()
            if stat.st_uid != 0 or stat.st_mode & 0o077:
                raise PermissionError("Expected root-only push configuration")
            tokens = json.loads(config.read_text())
            for key in tokens:
                if key == "remote" or key not in CADENCE or time.monotonic() < schedule.get(key, 0):
                    continue
                result = measure(key)
                failures[key] = failures.get(key, 0) + 1 if result[0] == "down" else 0
                schedule[key] = time.monotonic() + (10 if failures[key] == 1 else CADENCE[key])
                if failures[key] != 1:
                    try:
                        send(tokens[key], result)
                    except (OSError, ValueError, http.client.HTTPException):
                        print("Kuma push unavailable: " + key, flush=True)
        time.sleep(2)


def publish_json(path, data, mode=0o600):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        json.dump(data, stream)
        os.fchmod(stream.fileno(), mode)
    os.replace(stream.name, path)


if __name__ == "__main__":
    if sys.argv[1:] == ["run"]:
        run()
    elif sys.argv[1:] == ["install"]:
        if os.geteuid() != 0:
            sys.exit("Root is required")
        values = json.load(sys.stdin)
        if set(values) != set(NAMES) - {"backup"} or not all(re.fullmatch(r"[a-zA-Z0-9_-]{16,128}", v) for v in values.values()):
            sys.exit("Invalid monitor list")
        STATE.mkdir(mode=0o700, exist_ok=True)
        publish_json(STATE / "push.json", values)
    elif sys.argv[1:] == ["retire-backup-token"]:
        path = STATE / "push.json"
        tokens = json.loads(path.read_text())
        tokens.pop("backup", None)
        publish_json(path, tokens)
    elif len(sys.argv) == 3 and sys.argv[1] == "available" and sys.argv[2] in NAMES:
        sys.exit(0 if measure(sys.argv[2])[0] == "up" else 1)
    elif sys.argv[1:] == ["status"]:
        status = {k: measure(k) for k in NAMES if k != "remote"}
        status["remote"] = ("paused", "Pending policy and certificate approval", 0)
        if status["local"][1] == "ConnectionRefusedError" and dev.ONLINE.is_file():
            status["local"] = ("standby", "Local listener closed during public profile", 0)
        print(json.dumps(status, indent=2))
    else:
        sys.exit("Use status or run")
