"""Exercise the dev deployment entirely offline, with disposable users and a fake edge origin."""

import ast
import http.client
import json
import os
import re
import secrets
import ssl
import sys
import tempfile
import time
import zipfile
from contextlib import closing
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "deploy/homelab/dev")]
import dev  # noqa: E402

from backend.studio.tunnel_policy import TUNNEL_COOKIE, allowed_path  # noqa: E402
from tests import phase15b_private as ui  # noqa: E402
from tests import phase15c1_container as fixture  # noqa: E402

EDGE_ORIGIN = "https://phase15c3-local-check.trycloudflare.com"
KEY = "0" * 64
QA_USER = """
from contextlib import closing
from pathlib import Path
import sys
from backend.studio.accounts import Accounts, account_environment
from backend.studio.tls_boundary import prepare_data
p = Path('/var/lib/piano-studio')
prepare_data(p, 'server-auth-tunnel')
a = Accounts(p, **account_environment())
a.initialize()
password = sys.stdin.read()
a.create('demo_alpha', 'Fixture Alpha', password)
b = a.create('demo_beta', 'Fixture Beta', password)
a.create('demo_admin', 'Fixture Admin', password, 'admin')
with a.db() as db:
    db.execute('UPDATE users SET quota=65536 WHERE id=?', (b['id'],))
"""


def check_inventory():
    prefixes = {"app": "", "auth_app": "", "library": "/api/library", "transcription": "/api/ai",
                "history": "/api/sessions"}
    denied = {
        "/api/account/register", "/api/system", "/api/data/backup", "/api/data/restore", "/api/data/status",
        "/api/admin/summary", "/api/admin/users", "/api/admin/users/{key}", "/api/admin/audit", "/api/admin/jobs",
        "/api/admin/jobs/{owner}/{key}", "/api/ai/setup", "/api/library/catalog", "/api/library/search",
        "/api/library/filters", "/api/library/downloads", "/api/library/downloads/{key}",
    }
    seen = set()
    for module, prefix in prefixes.items():
        source = ROOT / f"backend/studio/{module}.py"
        for node in ast.walk(ast.parse(source.read_text("utf-8"))):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if not isinstance(node.func.value, ast.Name) or node.func.value.id not in ("app", "api"):
                continue
            if node.func.attr not in ("get", "post", "delete", "patch", "put", "head"):
                continue
            pattern = prefix + str(ast.literal_eval(node.args[0]))
            seen.add(pattern)
            actual = re.sub(r"\{[^}]+\}", KEY, pattern)
            assert allowed_path(actual, actual.encode()) == (pattern not in denied), pattern
    assert denied <= seen
    return sorted(seen - denied), sorted(denied)


def api_workflow(password, report):
    a, b, admin = fixture.Client(), fixture.Client(), fixture.Client()
    for client, name in ((a, "alpha"), (b, "beta"), (admin, "admin")):
        client.api("account/login", "POST", {"username": "demo_" + name, "password": password})
    session, csrf = a.token, a.api("account/status")["csrf"]
    assert a.api("account/status")["registration"] is False
    a.api("account/register", "POST", {}, 404)
    a.api("account/preferences", "PATCH", {"values": {}}, 403, with_csrf=False)
    a.api("account/status", status=403, origin="https://invalid.example")
    a.api("account/status", status=403, extra={"Sec-Fetch-Site": "cross-site"})
    a.api("account/status", extra={"X-Forwarded-Host": "invalid.example", "X-Forwarded-Proto": "http",
                                   "CF-Connecting-IP": "192.0.2.17", "X-Piano-Proxy-Key": "client"})
    a.api("health", status=421, extra={"Host": "invalid.example"})
    admin.api("admin/summary", status=404)
    admin.api("system", status=404)
    admin.api("data/backup", "POST", {}, 404)
    admin.api("ai/setup", "POST", {}, 404)
    admin.api("library/downloads", "POST", {"url": "https://localhost:9460/"}, 404)
    admin.api("library/search", status=404)
    admin.api("admin%2fusers", status=404)
    admin.api("library/songs/../downloads", status=404)
    b.api("library/import?name=quota.wav", "POST", ui.WAV.read_bytes(), 413)
    a.request("library/import?name=oversize.wav", "POST", b"", 413,
              extra={"Content-Length": str(64 * 1024**2 + 1)})

    report["audio"] = {}
    for path in (ui.WAV, ui.AUDIO):
        began = time.monotonic()
        asset = a.api("library/import?name=" + path.name, "POST", path.read_bytes())
        upload = time.monotonic() - began
        began = time.monotonic()
        job = a.api("ai/jobs", "POST", {"source": asset["id"], "settings": {}})
        assert fixture.wait_job(a, job["id"])["state"] == "completed"
        midi, _ = a.request(f"ai/jobs/{job['id']}/midi")
        assert midi.startswith(b"MThd")
        a.request(f"ai/jobs/{job['id']}/result")
        b.request(f"ai/jobs/{job['id']}/midi", status=404)
        report["audio"][path.suffix] = {
            "bytes": path.stat().st_size, "uploadMs": round(upload * 1000),
            "queueAndInferenceMs": round((time.monotonic() - began) * 1000),
        }
        segment, _ = a.request("library/assets/" + asset["id"], status=206, extra={"Range": "bytes=0-15"})
        assert segment == path.read_bytes()[:16]
        b.request("library/assets/" + asset["id"], status=404)
    original = a.api("library/import?name=origin.mid", "POST", ui.MID)["id"]
    arrangement = a.api(f"library/arrangements/{original}?name=derived.mid&level=beginner",
                        "POST", (ROOT / "frontend/public/examples/chords.mid").read_bytes())
    a.request("library/assets/" + arrangement["id"])
    b.request("library/assets/" + arrangement["id"], status=404)
    exported, _ = a.request("account/export", "POST", {})
    assert exported.startswith(b"PK")
    a.api("account/login", "POST", {"username": "demo_alpha", "password": password})
    assert a.token != session and a.api("account/status")["csrf"] != csrf
    assert a.api("account/status", extra={"Cookie": f"{TUNNEL_COOKIE}={session}"})["user"] is None
    revoked = a.token
    a.api("account/logout", "POST", status=204)
    assert a.api("account/status", extra={"Cookie": f"{TUNNEL_COOKIE}={revoked}"})["user"] is None
    for _ in range(6):
        b.api("account/login", "POST", {"username": "fixture_rate", "password": password}, 401)
    b.api("account/login", "POST", {"username": "fixture_rate", "password": password}, 429)
    assert a.api("health") == {"status": "ok"}


def browser_workflow(browser_home, password, report):
    with tempfile.TemporaryDirectory(prefix="piano-dev-browser.") as folder:
        fixture.BROWSER_PATH = browser_home
        browser_env = fixture.install_nss(Path(folder), dev.STATE / "tls/ca.pem")
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(browser_home)
        with sync_playwright() as pw, pw.chromium.launch(env=browser_env, **fixture.CHROMIUM) as browser:
            mobile = browser.new_context(**pw.devices["Pixel 7"])
            page = mobile.new_page()
            report["errors"] = []
            ui.install_probe(page, report["errors"])
            assert page.goto(ui.URL).ok
            assert page.evaluate("isSecureContext && !!crypto.subtle")
            report["guestPianoPCM"] = fixture.piano_pcm(page, mobile)
            ui.lesson(page)
            for mode in ("falling", "wait", "auto"):
                page.locator(f'[data-mode="{mode}"]').tap()
                ui.button(page, "Phát nhạc").tap()
                expect(page.get_by_test_id("midi-state")).to_have_attribute(
                    "data-state", "waiting" if mode == "wait" else "playing")
                ui.button(page, "Dừng").tap()
            ui.button(page, "Bắt đầu Game").tap()
            expect(page.get_by_test_id("practice-result")).to_be_visible(timeout=30000)
            ui.sign_in(page, "demo_admin", password, tap=True)
            expect(ui.button(page, "Quản trị")).to_have_count(0)
            cookie, = (c for c in mobile.cookies(ui.URL) if c["name"] == TUNNEL_COOKIE)
            assert cookie["secure"] and cookie["httpOnly"] and cookie["sameSite"] == "Strict"
            assert cookie["path"] == "/" and cookie["domain"] == "localhost"
            assert not report["errors"]


def check_edge_lifecycle(report):
    dev.stop()
    dev.rotate_key()
    dev.revoke()
    dev.compose("up", "-d", "caddy-dev")
    edge = dev.STATE / "edge/origin.sock"
    for _ in range(30):
        try:
            status, cache, content = dev.unix_request(edge, EDGE_ORIGIN, "/")
            break
        except OSError:
            time.sleep(.2)
    else:
        raise AssertionError("Maintenance socket is unavailable.")
    assert (status, cache, content) == (503, "no-store", b"Demo maintenance")
    dev.compose("up", "-d", "--wait", "studio-dev", "caddy-dev", origin=EDGE_ORIGIN,
                config="Caddyfile.public")
    dev.check_candidate(EDGE_ORIGIN)
    assert dev.unix_request(edge, EDGE_ORIGIN, "/api/health")[0] == 503
    # This socket is shared only with a stopped connector in the disposable test project.
    dev.ONLINE.touch()
    dev.ONLINE.chmod(0o444)
    https_proof = {"X-Forwarded-Proto": "https"}
    assert dev.unix_request(edge, EDGE_ORIGIN, "/api/health")[0] == 503
    result = dev.unix_request(edge, EDGE_ORIGIN, "/api/health", extra=https_proof)
    assert result[0] == 200, result
    assert dev.unix_request(edge, EDGE_ORIGIN, "/api/health", host="different.trycloudflare.com",
                            extra=https_proof)[0] == 421
    check_tcp = """
from http.client import HTTPConnection
import sys
connection = HTTPConnection("caddy-dev", 8080, timeout=3)
connection.request("GET", "/api/health", headers={"Host": sys.argv[1], "X-Forwarded-Proto": "https"})
result = connection.getresponse()
assert result.status == 200, result.status
"""
    project = dev.COMPOSE[dev.COMPOSE.index("-p") + 1]
    dev.command(*dev.DOCKER, "run", "--rm", "--network", project + "_ingress", "--read-only",
                "--cap-drop", "ALL", "--entrypoint", "python", "ai-piano-studio:homelab-15c3-dev",
                "-c", check_tcp, EDGE_ORIGIN.removeprefix("https://"))
    for _ in range(601):
        if dev.unix_request(edge, EDGE_ORIGIN, "/api/health", extra=https_proof)[0] == 429:
            break
    else:
        raise AssertionError("Aggregate ingress rate limit did not engage.")
    report["ingressRate429"] = True
    dev.clear_ingress()
    assert dev.unix_request(edge, EDGE_ORIGIN, "/api/health")[0] == 503
    report["maintenanceAndExactHost"] = True


def run(browser_home):
    allowed, denied = check_inventory()
    report = {"apiAllowed": allowed, "apiDenied": denied, "public": False}
    project = "piano-studio-dev-qa-" + secrets.token_hex(3)
    dev.STATE = Path("/var/lib") / project
    dev.ONLINE = dev.STATE / "control/enabled"
    dev.COMPOSE = tuple(project if arg == "piano-studio-dev" else arg for arg in dev.COMPOSE)
    os.umask(0o077)
    dev.install_directory(dev.STATE)
    dev.prepare()
    dev.rotate_key()
    password = secrets.token_urlsafe(24)
    try:
        dev.compose("run", "--no-deps", "--rm", "-T", "--entrypoint", "python", "studio-dev",
                    "-c", QA_USER, input=password)
        dev.start()
        fixture.COOKIE = TUNNEL_COOKIE
        fixture.web_at(9460, dev.STATE / "tls/ca.pem")
        code = r"""
import socket
from pathlib import Path
key = Path('/run/piano-tls/proxy.token').read_bytes().strip()
for path, proof, expected in (
    ('/api/health', b'', b'403'),
    ('/api/health', key, b'200'),
    ('/api/admin/summary', key, b'404'),
    ('/api/data/backup', key, b'404'),
):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(3)
        conn.connect('/var/lib/piano-studio/.proxy/studio.sock')
        headers = b'Host: localhost:9460\r\nConnection: close\r\n'
        if proof:
            headers += b'X-Piano-Proxy-Key: ' + proof + b'\r\n'
        conn.sendall(b'GET ' + path.encode() + b' HTTP/1.1\r\n' + headers + b'\r\n')
        assert conn.recv(128).split()[1] == expected
"""
        dev.compose("exec", "-T", "studio-dev", "python", "-c", code)
        for _ in range(2):
            fixture.Client().api("health")
        began = time.monotonic()
        for _ in range(10):
            fixture.Client().api("health")
        report["meanLoopbackTLSHealthMs"] = round((time.monotonic() - began) * 100, 2)
        report["resources"] = dev.command(*dev.DOCKER, "stats", "--no-stream", "--format",
                                           "{{.Name}} {{.CPUPerc}} {{.MemUsage}}",
                                           *dev.compose("ps", "-q", capture=True).split(), capture=True).splitlines()
        auth = fixture.Client()
        auth.api("account/login", "POST", {"username": "demo_alpha", "password": password})
        with closing(http.client.HTTPSConnection("localhost", 9460, context=ssl.create_default_context(
                cafile=str(dev.STATE / "tls/ca.pem")))) as connection:
            connection.request("GET", "/mark.svg")
            result = connection.getresponse()
            assert result.status == 200 and result.getheader("Cache-Control") == "public, max-age=3600"
            result.read()
        api_workflow(password, report)
        browser_workflow(browser_home, password, report)
        dev.backup("fixture.zip")
        with zipfile.ZipFile(dev.STATE / "backups/fixture.zip") as archive:
            assert archive.testzip() is None
        report["backupCRC"] = True
        evidence = ROOT / "tests/phase15c3-dev-qa.json"
        evidence.write_text(json.dumps(report, indent=2), "utf-8")
        check_edge_lifecycle(report)
        report["passed"] = True
    finally:
        dev.stop()
        dev.revoke()
    return report


if __name__ == "__main__":
    evidence = run(Path(sys.argv[1]))
    text = json.dumps(evidence, indent=2)
    (ROOT / "tests/phase15c3-dev-qa.json").write_text(text, "utf-8")
    print(text)
