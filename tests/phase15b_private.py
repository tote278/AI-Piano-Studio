"""Private HTTPS acceptance on an isolated WSL loopback and Chromium mobile emulation."""
import hashlib
import http.client
import json
import os
import secrets
import shutil
import socket
import ssl
import subprocess
import tempfile
import time
from contextlib import contextmanager
from http.cookies import SimpleCookie
from pathlib import Path

from playwright.sync_api import Error, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".release-build/phase15b-work"
TRUST = ROOT / ".release-build/phase15b-trust"
STAGE = Path.home() / ".local/share/ai-piano-studio-phase15b"
T = ROOT / "tests"
CA = TRUST / "ca-test.pem"
HOST = "piano-pilot.home.arpa"
PORT = 9446
URL = f"https://{HOST}:{PORT}"
AUTHORITY = f"{HOST}:{PORT}"
COOKIE = "__Host-piano_private"
AUDIO = T / "phase09-final.mp3"
WAV = T / "phase09-final.wav"
TRACK = bytes.fromhex("00903c648170803c008170904364836080430000ff2f00")
MID = bytes.fromhex("4d546864000000060000000101e0") + b"MTrk" + len(TRACK).to_bytes(4, "big") + TRACK


class Client:
    def __init__(self, context=None):
        self.browser = context
        self.token = ""
        self.ssl = ssl.create_default_context(cafile=str(CA))

    def credential(self):
        if self.browser:
            return next((c["value"] for c in self.browser.cookies(URL) if c["name"] == COOKIE), "")
        return self.token

    def request(self, path, method="GET", body=None, status=200, *, extra=None, origin=URL, with_csrf=True):
        headers = {"Origin": origin, "X-Studio-Library": "1", **(extra or {})}
        token = self.credential()
        if token:
            headers.setdefault("Cookie", f"{COOKIE}={token}")
        if with_csrf and method not in {"GET", "HEAD"} and token:
            raw, _ = self.request("account/status")
            csrf = json.loads(raw)["csrf"]
            if csrf:
                headers["X-Studio-CSRF"] = csrf
        if body is not None and not isinstance(body, bytes):
            body = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        with socket.create_connection(("127.0.0.1", PORT), timeout=15) as tcp:
            connection = http.client.HTTPSConnection(HOST, PORT, context=self.ssl)
            connection.sock = self.ssl.wrap_socket(tcp, server_hostname=HOST)
            try:
                connection.request(method, "/api/" + path, body=body, headers=headers)
                response = connection.getresponse()
                data = response.read()
                assert response.status == status, (path, status, response.status, data[:140])
                if response.status in (200, 204, 206, 401, 403, 404, 413, 429):
                    assert response.getheader("Cache-Control") == "no-store", (path, response.status)
                cookie = response.getheader("Set-Cookie")
                if cookie and not self.browser:
                    parsed = SimpleCookie(cookie)
                    if COOKIE in parsed:
                        self.token = parsed[COOKIE].value
                return data, dict(response.headers)
            finally:
                connection.close()

    def api(self, *args, **kwargs):
        data, _ = self.request(*args, **kwargs)
        return json.loads(data) if data else None


def launch_options(xdg_path):
    return {"channel": "chromium", "env": {**os.environ, "XDG_DATA_HOME": str(xdg_path)},
            "args": [f"--host-resolver-rules=MAP {HOST} 127.0.0.1", "--no-proxy-server"]}


@contextmanager
def service(home, password):
    data = home / "data"
    fixture = """import sys
from pathlib import Path
from backend.studio.accounts import Accounts
path = Path(sys.argv[1])
path.mkdir(mode=0o700)
(path / '.https-private').touch()
accounts = Accounts(path)
accounts.initialize()
password = sys.stdin.read()
accounts.create('mobile_alpha', 'Mobile Alpha', password)
accounts.create('mobile_beta', 'Mobile Beta', password)
accounts.create('pilot_admin', 'Pilot Admin', password, 'admin')
"""
    subprocess.run([str(STAGE / "venv/bin/python"), "-c", fixture, str(data)], cwd=WORK,
                   input=password.encode(), check=True, timeout=20)
    command = ["bash", "../phase15b-test-server.sh"]
    env = {**os.environ, "PIANO_STUDIO_DATA": str(data), "PIANO_AUTH_REGISTER": "1"}
    with (T / "phase15b-private-e2e-service.log").open("wb") as log:
        proc = subprocess.Popen([*command, "run"], cwd=WORK, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 22
        while time.monotonic() < deadline and proc.poll() is None:
            try:
                if Client().api("health") == {"status": "ok"}:
                    break
            except OSError:
                time.sleep(.12)
        else:
            raise AssertionError("Review phase15b-private-e2e-service.log")
        subprocess.run([*command, "boundary"], cwd=WORK, env=env, check=True, timeout=10)
        yield data
    finally:
        if proc.poll() is None:
            subprocess.run([*command, "stop"], cwd=WORK, env=env, check=True, timeout=40)
            assert proc.wait(timeout=15) == 0


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def sign_in(page, user, password, tap=False):
    def act(control):
        control.tap() if tap else control.click()
    act(button(page, "Đăng nhập"))
    page.get_by_label("Tên đăng nhập", exact=True).fill(user)
    page.get_by_label("Mật khẩu", exact=True).fill(password)
    act(button(page, "Vào Studio"))
    expect(button(page, "Đăng xuất")).to_be_visible()


def read_pcm(page, deadline_seconds=10):
    expires = time.monotonic() + deadline_seconds
    while time.monotonic() < expires:
        rms = page.evaluate("window.__audioRms()")
        if rms > .0001:
            return rms
        time.sleep(.025)
    raise AssertionError("No browser piano PCM")


def install_probe(page, errors):
    page.add_init_script(path=T / "audio_probe.js")
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(12000)


def secure_page(page, client):
    assert page.goto(URL).ok
    state = page.evaluate("""async () => {
        const raw = await crypto.subtle.digest('SHA-256', new TextEncoder().encode('piano-private'));
        return {origin:location.origin, secure:isSecureContext,
                digest:[...new Uint8Array(raw)].map(b=>b.toString(16).padStart(2,'0')).join('')};
    }""")
    assert state == {"origin": URL, "secure": True, "digest": hashlib.sha256(b"piano-private").hexdigest()}
    status = client.api("account/status")
    assert status["profile"] == "server-auth-private" and status["version"].endswith(".4")
    assert status["registration"] is False
    return state


def lesson(page):
    page.locator(".midi-file").set_input_files({"name": "pilot.mid", "mimeType": "audio/midi", "buffer": MID})
    expect(page.get_by_test_id("midi-name")).to_have_text("pilot.mid")


def point(page, note, finger):
    key = page.locator(f'[data-midi="{note}"]')
    key.scroll_into_view_if_needed()
    box = key.bounding_box()
    assert box, note
    return {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] * .8, "id": finger}


def touch(page, cdp, evidence):
    for note in (60, 64):
        page.locator(f'[data-midi="{note}"]').scroll_into_view_if_needed()
    start = [point(page, 60, 1), point(page, 64, 2)]
    scroll_y = page.evaluate("scrollY")
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": start})
    expect(page.locator('[data-midi="60"].held')).to_have_count(1)
    expect(page.locator('[data-midi="64"].held')).to_have_count(1)
    try:
        evidence["multitouchPCM"] = read_pcm(page, 4)
    finally:
        cdp.send("Input.dispatchTouchEvent", {"type": "touchCancel", "touchPoints": []})
    expect(page.locator(".key.held")).to_have_count(0)
    assert page.evaluate("Math.abs(scrollY - " + str(scroll_y) + ")") < 2
    first = point(page, 60, 1)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [first]})
    expect(page.locator(".key.held")).to_have_count(1)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    expect(page.locator(".key.held")).to_have_count(0)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [point(page, 60, 1)]})
    expect(page.locator(".key.held")).to_have_count(1)
    page.evaluate("""() => {
      Object.defineProperty(document, 'hidden', {configurable:true, value:true});
      document.dispatchEvent(new Event('visibilitychange'));
      delete document.hidden;
    }""")
    expect(page.locator(".key.held")).to_have_count(0)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    assert page.evaluate("window.__audioProbe.contexts.length") == 1
    evidence["touchReleaseCancelVisibilityAndScroll"] = True


def security(alpha, beta, admin, data, password, evidence):
    for headers in ({"Sec-Fetch-Site": "cross-site"}, {"Origin":"https://other.home.arpa:9446"}):
        alpha.api("account/status", status=403, extra=headers)
    alpha.api("account/preferences", "PATCH", {"values":{"lang":"en"}}, 403, with_csrf=False)
    alpha.api("account/status", extra={"X-Forwarded-Host":"outside.invalid","X-Forwarded-Proto":"http",
                                      "X-Forwarded-For":"192.0.2.5","X-Piano-Proxy-Key":"client-value"})
    ctx = ssl.create_default_context(cafile=str(CA))
    with socket.create_connection(("127.0.0.1", PORT), timeout=5) as tcp:
        try:
            with ctx.wrap_socket(tcp, server_hostname="other.home.arpa"):
                raise AssertionError("Wrong SNI was accepted with full verification.")
        except (ssl.SSLCertVerificationError, ssl.SSLError):
            pass
    alpha.request("health", status=421, extra={"Host":"other.home.arpa:9446"})
    alpha.request("health", status=403, extra={"Host":f"{HOST}:9445"})
    zero = subprocess.check_output(["curl", "-sS", "--unix-socket", str(data / ".proxy/studio.sock"),
        "-H", f"Host: {AUTHORITY}", "-H", "X-Forwarded-Proto: https", "-o", "/dev/null", "-w", "%{http_code}",
        "http://localhost/api/health"], text=True, timeout=8)
    assert zero == "403"
    alpha.api("admin/summary", status=403)
    beta.api("admin/users", status=403)
    admin.api("account/login", "POST", {"username":"pilot_admin","password":password})
    snapshot = admin.api("admin/summary")
    assert snapshot["users"] == 3 and snapshot["sqlite"] == "ok"
    beta_id = beta.api("account/status")["user"]["id"]
    route = "admin/users/" + beta_id
    admin.api(route, "PATCH", {"quota":65536})
    beta.api("library/import?name=too-large.wav", "POST", WAV.read_bytes(), 413)
    admin.api(route, "PATCH", {"quota":500 * 1024**2})
    evidence["hostOriginCSRFSNIProxyAdminQuota"] = True


def inference(phone, client, other, evidence):
    button(phone, "Audio → MIDI").tap()
    phone.locator(".ai-studio input[type=file]").set_input_files(AUDIO)
    button(phone, "Phân tích âm thanh").tap()
    expect(button(phone, "Chỉnh sửa MIDI")).to_be_enabled(timeout=45000)
    jobs = client.api("ai/jobs")
    job = next(row for row in jobs if row["state"] == "completed")
    job_id = job["id"]
    other.api("ai/jobs/" + job_id, status=404)
    other.request("ai/jobs/" + job_id + "/midi", status=404, extra={"Range":"bytes=0-3"})
    button(phone, "B · Nghe MIDI AI").tap()
    evidence["aiPreviewPCM"] = read_pcm(phone)
    with phone.expect_download() as pending:
        phone.get_by_role("link", name="Tải MIDI").tap()
    path = pending.value.path()
    assert path is not None and path.read_bytes().startswith(b"MThd")
    button(phone, "Lưu vào thư viện").tap()
    expect(phone.get_by_text("Đã lưu MIDI vào thư viện.", exact=True)).to_be_visible()
    return job


def owner_cache(client, job):
    identifier = client.api("library/import?name=second-owner.mp3", "POST", AUDIO.read_bytes())["id"]
    assert identifier == job["source"]
    fresh = client.api("ai/jobs", "POST", {"source":identifier})
    assert not fresh.get("cached") and fresh["id"] != job["id"]
    end = time.monotonic() + 45
    while time.monotonic() < end:
        result = client.api("ai/jobs/" + fresh["id"])
        if result["state"] == "completed":
            assert client.api("ai/jobs", "POST", {"source":identifier})["cached"]
            return
        assert result["state"] not in ("failed", "cancelled"), result["state"]
        time.sleep(.06)
    raise AssertionError("Independent MP3 inference timed out.")


def main():
    os.umask(0o077)
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(STAGE / "browser-binaries")
    assert not (Path.home() / ".pki/nssdb").is_dir()
    password = secrets.token_urlsafe(24)
    evidence = {}
    errors = []
    with tempfile.TemporaryDirectory(prefix="phase15b-e2e.") as temporary, sync_playwright() as driver:
        folder = Path(temporary)
        with service(folder, password) as data:
            with driver.chromium.launch(**launch_options(folder / "untrusted")) as clean:
                try:
                    clean.new_page().goto(URL, timeout=10000)
                except Error as error:
                    assert "CERT_AUTHORITY_INVALID" in str(error), str(error)
                else:
                    raise AssertionError("Untrusted Chromium accepted the pilot CA")
            nss = folder / "trusted/pki/nssdb"
            nss.mkdir(parents=True)
            for filename in ("cert9.db", "key4.db"):
                shutil.copyfile(TRUST / "nss-test" / filename, nss / filename)
            with driver.chromium.launch(**launch_options(folder / "trusted")) as browser:
                evidence["chromium"] = browser.version
                mobile = browser.new_context(**driver.devices["Pixel 7"], accept_downloads=True)
                desktop = browser.new_context(viewport={"width":390, "height":844})
                beta_context = browser.new_context(viewport={"width":1280,"height":800})
                phone, narrow, laptop = (ctx.new_page() for ctx in (mobile, desktop, beta_context))
                for page in (phone, narrow, laptop):
                    install_probe(page, errors)
                alpha, same, beta = (Client(ctx) for ctx in (mobile, desktop, beta_context))
                evidence["tls"] = secure_page(phone, alpha)
                secure_page(narrow, same)
                secure_page(laptop, beta)
                evidence["untrustedCertificateRejected"] = True
                for page in (phone, narrow):
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    expect(page.get_by_text("Chế độ khách", exact=True)).to_be_visible()
                for restricted in ("library/songs", "ai/jobs", "sessions"):
                    alpha.api(restricted, status=401)
                alpha.api("account/register","POST",{},403)
                evidence["touchTargetSizesPx"] = {
                    "login": button(phone, "Đăng nhập").bounding_box()["height"],
                    "mode": phone.locator('[data-mode="auto"]').bounding_box()["height"],
                    "file": button(phone, "Mở MIDI").bounding_box()["height"],
                }
                assert min(evidence["touchTargetSizesPx"].values()) >= 44
                lesson(phone)
                # A real touchscreen tap is a user gesture before the held chord.
                phone.locator('[data-midi="60"]').tap()
                phone.bring_to_front()
                cdp = mobile.new_cdp_session(phone)
                touch(phone, cdp, evidence)
                print("Trusted TLS, guest, multitouch and cancel", flush=True)
                sign_in(phone, "mobile_alpha", password, tap=True)
                sign_in(narrow, "mobile_alpha", password)
                sign_in(laptop, "mobile_beta", password)
                cookie, = [c for c in mobile.cookies(URL) if c["name"] == COOKIE]
                assert cookie["secure"] and cookie["httpOnly"] and cookie["sameSite"] == "Strict"
                assert cookie["path"] == "/" and cookie["domain"] == HOST
                assert phone.evaluate("!document.cookie.includes('__Host-piano_private')")
                evidence["secureCookie"] = True
                admin = Client()
                security(alpha, beta, admin, data, password, evidence)
                print("Private auth boundary and quota", flush=True)
                track_id = alpha.api("library/import?name=phone-session.mid","POST",MID)["id"]
                payload, _ = alpha.request("library/assets/" + track_id, status=206, extra={"Range":"bytes=0-3"})
                assert payload == b"MThd"
                beta.request("library/assets/" + track_id, status=404, extra={"Range":"bytes=0-3"})
                beta.api("library/songs/" + track_id, status=404)
                alpha.api("library/import?name=phone-take.wav","POST",WAV.read_bytes())
                lesson(phone)
                state = phone.get_by_test_id("midi-state")
                phone.locator('[data-mode="falling"]').tap()
                expect(phone.locator(".falling-canvas")).to_be_visible()
                button(phone, "Phát nhạc").tap()
                expect(state).to_have_attribute("data-state", "playing")
                button(phone, "Dừng").tap()
                phone.locator('[data-mode="wait"]').tap()
                button(phone, "Phát nhạc").tap()
                expect(state).to_have_attribute("data-state", "waiting")
                phone.locator('[data-midi="60"]').tap()
                expect(phone.locator('[data-target="67"]')).to_be_visible()
                button(phone, "Dừng").tap()
                phone.locator('[data-mode="auto"]').tap()
                button(phone, "Phát nhạc").tap()
                expect(state).to_have_attribute("data-state", "playing")
                button(phone, "Dừng").tap()
                phone.set_viewport_size({"width": 851, "height": 393})
                assert phone.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if phone.evaluate("document.fullscreenEnabled"):
                    button(phone, "Toàn màn hình").tap()
                    expect(button(phone, "Thoát toàn màn hình")).to_be_visible()
                    button(phone, "Thoát toàn màn hình").tap()
                    evidence["fullscreen"] = True
                phone.set_viewport_size({"width":393, "height":851})
                button(phone, "Bắt đầu Game").tap()
                expect(phone.get_by_test_id("practice-result")).to_be_visible(timeout=30000)
                for _ in range(50):
                    saved_history = alpha.api("sessions")
                    if saved_history:
                        break
                    time.sleep(.04)
                assert len(saved_history) == 1 and same.api("sessions")[0]["id"] == saved_history[0]["id"]
                beta.api("sessions/" + saved_history[0]["id"], status=404)
                assert phone.evaluate("window.__audioProbe.contexts.length") == 1
                evidence["mobileModesAndGame"] = True
                print("Mobile Falling, Wait, Auto, Game and landscape", flush=True)
                phone.bring_to_front()
                job = inference(phone, alpha, beta, evidence)
                owner_cache(beta, job)
                library = same.api("library/songs")
                assert {r["format"] for r in library["items"]} >= {"midi"}
                saved_id = job.get("output")
                assert saved_id and any(r["id"] == saved_id for r in library["items"]), library
                button(narrow, "Thư viện").click()
                expect(narrow.get_by_text("phone-session.mid", exact=True).first).to_be_visible()
                evidence["crossDeviceLibraryAndOwnerCache"] = True
                print("Mobile MP3/WAV, AI MIDI export, library sync and cache", flush=True)
                blocked = admin.api("admin/users")
                target = next(row["id"] for row in blocked if row["username"] == "mobile_alpha")
                old = alpha.credential()
                admin.api("admin/users/" + target, "PATCH", {"revoke":True})
                for client in (alpha, same):
                    client.api("library/songs", status=401)
                assert old
                button(laptop, "Đăng xuất").click()
                expect(laptop.get_by_text("Chế độ khách", exact=True)).to_be_visible()
                beta.api("library/songs", status=401)
                for attempt in range(7):
                    admin.api("account/login", "POST", {"username":"missing_pilot","password":password},
                              401 if attempt < 6 else 429, extra={"X-Forwarded-For":f"192.0.2.{attempt + 1}"})
                evidence["revokeLogoutAndRateLimit"] = True
                assert not errors, errors
                evidence["browserErrors"] = 0
    (T / "phase15b-private-e2e.json").write_text(json.dumps(evidence, indent=2), "utf-8")


if __name__ == "__main__":
    main()
