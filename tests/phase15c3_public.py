"""Owner-approved acceptance against the verified public edge."""
import gzip
import http.client
import json
import os
import socket
import ssl
import sys
import time
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio.tunnel_policy import QUICK_ORIGIN, TUNNEL_COOKIE  # noqa: E402
from tests import phase15b_private as ui  # noqa: E402
from tests import phase15c1_container as fixture  # noqa: E402

ORIGIN = sys.argv[1]
assert QUICK_ORIGIN.fullmatch(ORIGIN)
HOST = urlsplit(ORIGIN).hostname
TLS = ssl.create_default_context()
ADDRESS = sys.argv[2] if len(sys.argv) > 2 else None
ACCESS = Path.home() / ".local/share/ai-piano-studio-phase15c3/demo-access.json"
OUT = ROOT / "tests/phase15c3-public-qa.json"
ui.URL, ui.HOST, ui.AUTHORITY, ui.COOKIE = ORIGIN, HOST, HOST, TUNNEL_COOKIE
os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(fixture.BROWSER_PATH)


class Client:
    def __init__(self, browser=None):
        self.browser = browser
        self.token = ""

    def credential(self):
        if self.browser is not None:
            return next((c["value"] for c in self.browser.cookies(ORIGIN) if c["name"] == TUNNEL_COOKIE), "")
        return self.token

    def request_path(self, path, method="GET", body=None, *, headers=None):
        with_header = dict(headers or {})
        if isinstance(body, dict):
            body = json.dumps(body).encode()
            with_header["Content-Type"] = "application/json"
        conn = http.client.HTTPSConnection(HOST, context=TLS, timeout=45)
        try:
            if ADDRESS:
                conn.sock = TLS.wrap_socket(socket.create_connection((ADDRESS, 443), timeout=25), server_hostname=HOST)
            conn.request(method, path, body=body, headers=with_header)
            result = conn.getresponse()
            data = result.read()
            headers = dict(result.getheaders())
            if result.getheader("Content-Encoding") == "gzip":
                data = gzip.decompress(data)
            if result.getheader("Set-Cookie") and self.browser is None:
                cookie = SimpleCookie(result.getheader("Set-Cookie"))
                if TUNNEL_COOKIE in cookie:
                    self.token = cookie[TUNNEL_COOKIE].value
            return result.status, data, {k.lower(): v for k, v in headers.items()}
        finally:
            conn.close()

    def request(self, path, method="GET", body=None, status=200, *, extra=None, origin=ORIGIN, with_csrf=True):
        headers = {"Origin": origin, "X-Studio-Library": "1", **(extra or {})}
        token = self.credential()
        if token:
            headers.setdefault("Cookie", f"{TUNNEL_COOKIE}={token}")
            if method not in {"GET", "HEAD"} and with_csrf:
                csrf = self.api("account/status")["csrf"]
                if csrf:
                    headers["X-Studio-CSRF"] = csrf
        code, data, response_headers = self.request_path("/api/" + path, method, body, headers=headers)
        assert code == status, (path, code, status)
        assert "no-store" in response_headers.get("cache-control", ""), path
        assert response_headers.get("cf-cache-status", "") not in {"HIT", "STALE", "UPDATING", "REVALIDATED"}, path
        return data, response_headers

    def api(self, *args, **kwargs):
        data, _ = self.request(*args, **kwargs)
        return json.loads(data) if data else None


def save(report):
    OUT.write_text(json.dumps(report, indent=2), "utf-8")


def edge_checks(report):
    guest = Client()
    began = time.monotonic()
    assert guest.api("health") == {"status": "ok"}
    report["apiLatencyMs"] = round((time.monotonic() - began) * 1000)
    assert guest.api("account/status")["registration"] is False
    guest.api("library/songs", status=401)
    guest.api("ai/status", status=401)
    for path in ("admin/users", "data/backup", "system", "status", "endpoints", "websocket/exec"):
        guest.api(path, status=404)
    guest.api("account/status", status=403, origin="https://example.invalid")
    spoofing = {}
    for name, value in (("X-Forwarded-Host", "example.invalid"), ("CF-Connecting-IP", "192.0.2.21")):
        status, body, headers = guest.request_path("/api/account/status", headers={name: value, "Origin": ORIGIN})
        assert status in (200, 403), (name, status)
        if status == 200:
            assert json.loads(body)["profile"] == "server-auth-tunnel"
            assert "no-store" in headers.get("cache-control", "")
        spoofing[name] = status
    report["spoofedHeaderStatus"] = spoofing
    code, _, headers = guest.request_path("/mark.svg")
    assert code == 200 and "public" in headers.get("cache-control", "")
    report["assetCFCacheStatus"] = headers.get("cf-cache-status")
    conn = http.client.HTTPConnection(HOST, timeout=8)
    try:
        if ADDRESS:
            conn.sock = socket.create_connection((ADDRESS, 80), timeout=8)
        conn.request("GET", "/api/health", headers={"X-Forwarded-Proto": "https"})
        rsp = conn.getresponse()
        report["plainHttpStatus"] = rsp.status
        assert rsp.status != 200 or b'{"status":"ok"}' not in rsp.read(512)
    finally:
        conn.close()
    report["guestAndManagementRoutes"] = "PASS"
    save(report)


def media_checks(a, b, report):
    report["audio"] = {}
    for source in (ui.WAV, ui.AUDIO):
        data = source.read_bytes()
        start = time.monotonic()
        song = a.api(f"library/import?name=public-demo-{source.name}", "POST", data)
        upload_ms = round((time.monotonic() - start) * 1000)
        asset = song["id"]
        start = time.monotonic()
        job = a.api("ai/jobs", "POST", {"source": asset, "settings": {}})
        fixture.wait_job(a, job["id"])
        elapsed = round((time.monotonic() - start) * 1000)
        result, headers = a.request(f"ai/jobs/{job['id']}/midi")
        assert result.startswith(b"MThd")
        assert b.request(f"ai/jobs/{job['id']}/result", status=404)
        assert a.api(f"ai/jobs/{job['id']}/save", "POST")["id"]
        segment, ranged = a.request("library/assets/" + asset, status=206, extra={"Range": "bytes=0-15"})
        assert segment == data[:16]
        b.request("library/assets/" + asset, status=404, extra={"Range": "bytes=0-15"})
        report["audio"][source.suffix] = {"bytes": len(data), "uploadMs": upload_ms,
                                        "queueAndInferenceMs": elapsed, "resultCFCacheStatus": headers.get("cf-cache-status"),
                                        "rangeCFCacheStatus": ranged.get("cf-cache-status")}
        save(report)


def browser_checks(report):
    access = json.loads(ACCESS.read_text("utf-8"))
    (a_name, a_password), (b_name, b_password) = access.items()
    launch = dict(fixture.CHROMIUM)
    if ADDRESS:
        launch["args"] = [*launch["args"], f"--host-resolver-rules=MAP {HOST} {ADDRESS}"]
    with sync_playwright() as pw, pw.chromium.launch(**launch) as browser:
        mobile = browser.new_context(**pw.devices["Pixel 7"], accept_downloads=True)
        desktop = browser.new_context()
        tab = mobile.new_page()
        other = desktop.new_page()
        errors = []
        ui.install_probe(tab, errors)
        assert tab.goto(ORIGIN, wait_until="domcontentloaded").ok
        assert tab.evaluate("isSecureContext && !!crypto.subtle")
        report["guestPianoPCM"] = fixture.piano_pcm(tab, mobile)
        ui.lesson(tab)
        for mode in ("falling", "wait", "auto"):
            tab.locator(f'[data-mode="{mode}"]').tap()
            ui.button(tab, "Phát nhạc").tap()
            expect(tab.get_by_test_id("midi-state")).to_have_attribute(
                "data-state", "waiting" if mode == "wait" else "playing")
            ui.button(tab, "Dừng").tap()
        ui.button(tab, "Bắt đầu Game").tap()
        expect(tab.get_by_test_id("practice-result")).to_be_visible(timeout=30000)
        ui.sign_in(tab, a_name, a_password, tap=True)
        assert other.goto(ORIGIN, wait_until="domcontentloaded").ok
        ui.sign_in(other, b_name, b_password)
        a, b = Client(mobile), Client(desktop)
        assert a.api("account/status")["user"]["id"] != b.api("account/status")["user"]["id"]
        a.api("account/preferences", "PATCH", {"values": {}}, 403, with_csrf=False)
        cookies, = [c for c in mobile.cookies(ORIGIN) if c["name"] == TUNNEL_COOKIE]
        assert cookies["secure"] and cookies["httpOnly"] and cookies["sameSite"] == "Strict"
        report["guestAndTwoBrowserSessions"] = "PASS"
        save(report)
        media_checks(a, b, report)
        midi = a.api("library/import?name=public-demo.mid", "POST", ui.MID)["id"]
        asset = a.api(f"library/arrangements/{midi}?name=arranged-demo.mid&level=beginner",
                      "POST", (ROOT / "frontend/public/examples/chords.mid").read_bytes())["id"]
        binary, _ = a.request("library/assets/" + asset)
        assert binary.startswith(b"MThd")
        b.request("library/assets/" + asset, status=404)
        export, headers = a.request("account/export", "POST", {})
        assert export.startswith(b"PK")
        report["exportCFCacheStatus"] = headers.get("cf-cache-status")
        old = b.credential()
        b.api("account/logout", "POST", status=204)
        guest = Client()
        assert guest.api("account/status", extra={"Cookie": f"{TUNNEL_COOKIE}={old}"})["user"] is None
        assert not errors
        report["mediaIsolationExportAndRevoke"] = "PASS"
        save(report)


def editor_checks(report):
    access = json.loads(ACCESS.read_text("utf-8"))
    (a_name, a_password), _ = access.items()
    launch = dict(fixture.CHROMIUM)
    if ADDRESS:
        launch["args"] = [*launch["args"], f"--host-resolver-rules=MAP {HOST} {ADDRESS}"]
    with sync_playwright() as pw, pw.chromium.launch(**launch) as browser:
        context = browser.new_context(accept_downloads=True, viewport={"width": 1280, "height": 760})
        page = context.new_page()
        assert page.goto(ORIGIN).ok
        ui.sign_in(page, a_name, a_password)
        ui.button(page, "Audio → MIDI").click()
        page.locator(".ai-studio input[type=file]").set_input_files(ui.AUDIO)
        ui.button(page, "Phân tích âm thanh").click()
        edit = ui.button(page, "Chỉnh sửa MIDI")
        expect(edit).to_be_enabled(timeout=45_000)
        with page.expect_download() as download:
            page.get_by_role("link", name="Tải MIDI").click()
        assert download.value.path().read_bytes().startswith(b"MThd")
        ui.button(page, "Lưu vào thư viện").click()
        expect(page.get_by_text("Đã lưu MIDI vào thư viện.", exact=True)).to_be_visible()
        edit.click()
        expect(page.get_by_test_id("arrangement-roll")).to_be_visible()
        note = page.get_by_test_id("arrangement-note").first
        expect(note).to_be_visible()
        page.get_by_label("Tên bản mới").fill("Public editor check")
        ui.button(page, "Lưu vào thư viện").click()
        expect(page.get_by_text("Đã lưu bản MIDI mới.", exact=True)).to_be_visible()
    report["editorDownloadAndSave"] = "PASS"


def main():
    if len(sys.argv) > 3 and sys.argv[3] == "--editor-only":
        report = json.loads(OUT.read_text("utf-8"))
        assert report["url"] == ORIGIN
        editor_checks(report)
        save(report)
        return
    report = {"url": ORIGIN, "tlsVerified": True, "mobileEnvironment": "Chromium Pixel 7 emulation"}
    try:
        edge_checks(report)
        browser_checks(report)
        report["passed"] = True
    finally:
        save(report)


if __name__ == "__main__":
    main()
