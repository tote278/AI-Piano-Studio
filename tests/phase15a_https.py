"""Exercise the real loopback proxy, private Firefox trust, and an offline restore."""
import hashlib
import io
import json
import os
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from contextlib import ExitStack, contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.phase13_linux import sample_wav  # noqa: E402
from tests.phase14_browser import button, read_pcm  # noqa: E402

OUT = ROOT / "tests"
BUILD = ROOT / ".release-build"
CA = BUILD / "phase15a-trust/ca.pem"
NSS = CA.parent / "nss"
WSL = ["wsl.exe", "-d", "Ubuntu-24.04", "--cd", str(BUILD / "phase15a-work"), "--exec"]
PORT = int(os.getenv("PIANO_PHASE15_TEST_PORT", "9444"))
URL = f"https://localhost:{PORT}"
COOKIE = "__Host-piano_staging"
TERMINAL = {"completed", "failed", "cancelled"}


def wsl(*args, input=None):
    result = subprocess.run([*WSL, *args], input=input.encode("utf-8") if input else None,
                            capture_output=True, timeout=70)
    assert result.returncode == 0, (args[0], result.returncode, result.stderr.decode("utf-8", "replace"))
    return result.stdout.decode("utf-8", "replace").strip()


def environment(data):
    return ["env", "PIANO_PROFILE=server-auth-https", "PIANO_STUDIO_DATA=" + data,
            "PIANO_TLS_ORIGIN=" + URL, "PIANO_AUTH_REGISTER=1"]


@contextmanager
def service(data, label):
    command = [*environment(data), "bash", "scripts/https_staging.sh"]
    with (OUT / f"phase15a-{label}-service.log").open("wb") as log:
        proc = subprocess.Popen([*WSL, *command, "run"], stdout=log, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 30
        context = ssl.create_default_context(cafile=str(CA))
        while time.monotonic() < deadline and proc.poll() is None:
            try:
                with urllib.request.urlopen(URL + "/api/health", context=context, timeout=2) as response:
                    assert json.load(response) == {"status": "ok"}
                assert wsl(*command, "status").startswith(URL)
                break
            except OSError:
                time.sleep(.15)
        else:
            raise AssertionError(f"Review phase15a-{label}-service.log")
        yield
    finally:
        if proc.poll() is None:
            wsl(*command, "stop")
            assert proc.wait(timeout=25) == 0


def profile(stack, driver, firefox):
    path = stack.enter_context(tempfile.TemporaryDirectory(prefix="piano-isolated-firefox-"))
    for name in ("cert9.db", "key4.db"):
        shutil.copyfile(NSS / name, Path(path) / name)
    context = driver.firefox.launch_persistent_context(
        path, executable_path=str(firefox), viewport={"width": 1366, "height": 768},
        firefox_user_prefs={"security.enterprise_roots.enabled": False},
    )
    stack.callback(context.close)
    return context


def session_cookie(context):
    cookie, = [item for item in context.cookies(URL) if item["name"] == COOKIE]
    assert cookie["secure"] and cookie["httpOnly"] and cookie["sameSite"] == "Strict"
    assert cookie["path"] == "/" and cookie["domain"] == "localhost"
    return cookie["value"]


def ask(client, path, method="GET", data=None, status=200, *, headers=None, csrf=None):
    fields = {"Origin": URL, "X-Studio-Library": "1", **(headers or {})}
    if csrf:
        fields["X-Studio-CSRF"] = csrf
    response = client.fetch(URL + "/api/" + path, method=method, data=data, headers=fields,
                            timeout=25000, max_redirects=0)
    try:
        body = response.body()
        assert response.status == status, (path, status, response.status, body[:150])
        assert response.headers["cache-control"] == "no-store"
        return body, response.headers
    finally:
        response.dispose()


def account(client):
    return json.loads(ask(client, "account/status")[0])


def api(client, path, method="GET", data=None, status=200, **opts):
    if method not in ("GET", "HEAD") and "csrf" not in opts:
        opts["csrf"] = account(client)["csrf"]
    body, _ = ask(client, path, method, data, status, **opts)
    return json.loads(body) if body else None


def sign_in(page, username, password):
    button(page, "Đăng nhập").click()
    page.get_by_label("Tên đăng nhập", exact=True).fill(username)
    page.get_by_label("Mật khẩu", exact=True).fill(password)
    button(page, "Vào Studio").click()
    expect(button(page, "Đăng xuất")).to_be_visible(timeout=15000)


def boundary(a, storage, root, evidence):
    for headers in ({"Origin": "https://outside.invalid"}, {"Sec-Fetch-Site": "cross-site"}):
        ask(a, "account/status", status=403, headers=headers)
    spoof = {"X-Forwarded-Host": "outside.invalid", "X-Forwarded-Proto": "http",
             "X-Forwarded-For": "192.0.2.99", "Forwarded": "proto=http;host=outside.invalid",
             "X-Piano-Proxy-Key": "client-supplied"}
    assert json.loads(ask(a, "account/status", headers=spoof)[0])["profile"] == "server-auth-https"
    assert api(a, "account/preferences", "PATCH", {"values": {}}, 403, csrf=None)
    # Check the actual socket listener and allowlist from the server host.
    cert = root + "/tls/ca.pem"
    wrong_host = wsl("curl", "-sS", "--noproxy", "localhost", "--cacert", cert, "-o", "/dev/null",
                     "-w", "%{http_code}", "-H", "Host: outside.invalid", URL + "/api/health")
    assert wrong_host in {"400", "403", "404", "421"}, wrong_host
    no_proof = wsl("curl", "-sS", "--unix-socket", storage + "/.proxy/studio.sock",
                   "-H", f"Host: localhost:{PORT}", "-H", "X-Forwarded-Proto: https",
                   "-o", "/dev/null", "-w", "%{http_code}", "http://localhost/api/health")
    assert no_proof == "403", no_proof
    listeners = [line for line in wsl("ss", "-H", "-ltn").splitlines() if f":{PORT} " in line]
    assert len(listeners) == 1 and f"127.0.0.1:{PORT}" in listeners[0], listeners
    assert ask(a, "health")[0] == b'{"status":"ok"}'
    evidence["edgeBoundary"] = {"foreignHostStatus": int(wrong_host), "socketWithoutProofStatus": 403,
                                "loopbackOnly": True, "forwardedHeadersIgnored": True, "csrfAndOrigin": True}


def jobs(a, b, page, admin, evidence):
    wave = sample_wav(180)
    started = time.perf_counter()
    wave_a = api(a, "library/import?name=Alpha-loop.wav", "POST", wave)["id"]
    wave_b = api(b, "library/import?name=Beta-loop.wav", "POST", wave)["id"]
    evidence["twoUploadsMs"] = round(1000 * (time.perf_counter() - started), 2)
    evidence["twoUploadsBytes"] = 2 * len(wave)
    first = api(a, "ai/jobs", "POST", {"source": wave_a, "force": True})["id"]
    queued_at = time.monotonic()
    second = api(b, "ai/jobs", "POST", {"source": wave_b, "force": True})["id"]
    pending = {first: a, second: b}
    observed = {key: {} for key in pending}
    results = {}
    for key, client in pending.items():
        stage = api(client, "ai/jobs/" + key)["state"]
        observed[key][stage] = time.monotonic() - queued_at
    assert observed[second].get("queued") is not None, observed
    inflight = api(admin, "admin/summary")
    assert inflight["queued"] >= 1 and inflight["running"] == 1, inflight
    evidence["adminDuringAI"] = {key: inflight[key] for key in ("running", "queued", "workers", "backendBytes")}
    page.bring_to_front()
    page.keyboard.down("a")
    evidence["pcmDuringAI"] = read_pcm(page)
    page.keyboard.up("a")
    deadline = time.monotonic() + 90
    while pending and time.monotonic() < deadline:
        for key, client in list(pending.items()):
            job = api(client, "ai/jobs/" + key)
            observed[key].setdefault(job["state"], time.monotonic() - queued_at)
            if job["state"] in TERMINAL:
                assert job["state"] == "completed", job["state"]
                results[key] = job["summary"]
                del pending[key]
        time.sleep(.05)
    assert not pending
    assert first != second and wave_a == wave_b
    for source, target in ((a, second), (b, first)):
        for suffix in ("", "/result", "/midi"):
            ask(source, "ai/jobs/" + target + suffix, status=404)
        api(source, "ai/jobs/" + target, "DELETE", status=404)
    assert api(a, "ai/jobs", "POST", {"source": wave_a})["cached"]
    started = time.perf_counter()
    midi, _ = ask(a, "ai/jobs/" + first + "/midi")
    evidence["aiMidiDownloadMs"] = round(1000 * (time.perf_counter() - started), 2)
    assert midi.startswith(b"MThd")
    evidence["ai180s"] = [{k: results[key][k] for k in ("workerSeconds", "peakBytes", "cpuSeconds")}
                          for key in (first, second)]
    evidence["queueWaitObservedSeconds"] = round(min(v for k, v in observed[second].items()
                                                      if k != "queued"), 3)
    evidence["ownerAIIsolation"] = True


def owner_cache(a, b, audio_key):
    for client in (a, b):
        job = api(client, "ai/jobs", "POST", {"source": audio_key})
        assert not job.get("cached")
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            state = api(client, "ai/jobs/" + job["id"])["state"]
            if state in TERMINAL:
                assert state == "completed"
                break
            time.sleep(.1)
        else:
            raise AssertionError("Short MP3 job did not complete.")
        assert api(client, "ai/jobs", "POST", {"source": audio_key})["cached"]


def main():
    password = secrets.token_urlsafe(25)
    evidence = {}
    scratch = wsl("mktemp", "-d", "/tmp/phase15a-e2e.XXXXXXXX")
    assert scratch.startswith("/tmp/phase15a-e2e.")
    data, restored, backup = (scratch + "/" + name for name in ("original", "restored", "backup"))
    home = wsl("printenv", "HOME") + "/.local/share/ai-piano-studio-phase15a"
    wsl("mkdir", "-m", "700", backup)
    wsl(home + "/venv/bin/python", "-m", "tests.phase15a_https_fixture", data,
        input=json.dumps({"password": password}))
    firefox = next((BUILD / "phase15a-tools/playwright").glob("firefox-*/firefox/firefox.exe"))
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(firefox.parents[2])
    os.environ["NODE_EXTRA_CA_CERTS"] = str(CA)
    errors = []
    with sync_playwright() as driver, ExitStack() as stack:
        a_context, b_context = [profile(stack, driver, firefox) for _ in range(2)]
        a, b = [ctx.new_page() for ctx in (a_context, b_context)]
        admin = driver.request.new_context()
        stack.callback(admin.dispose)
        for page in (a, b):
            page.set_default_timeout(15000)
            page.add_init_script(path=OUT / "audio_probe.js")
            page.on("pageerror", lambda error: errors.append(str(error)))
        with service(data, "primary"):
            for page in (a, b):
                assert page.goto(URL).ok and page.evaluate("isSecureContext && !!crypto.subtle")
                expect(page.get_by_text("Chế độ khách", exact=True)).to_be_visible()
                expect(button(page, "Đăng ký")).to_have_count(0)
            print("Guest", flush=True)
            for path in ("library/songs", "ai/jobs", "sessions", "admin/summary"):
                ask(a.request, path, status=401)
            api(a.request, "account/register", "POST", {}, 403)
            a.bring_to_front()
            a.keyboard.down("a")
            evidence["guestPCM"] = read_pcm(a)
            a.keyboard.up("a")
            midi = (OUT / "phase09-final.mid").read_bytes()
            fixture = OUT / "phase09-final.mid"
            a.locator(".midi-file").set_input_files(fixture)
            expect(a.get_by_test_id("midi-name")).to_have_text(fixture.name)
            # An HTTP-preview cookie at the same hostname survives staging login/logout.
            a_context.add_cookies([{"name": "piano_session", "value": "preview-fixture",
                                    "url": f"http://localhost:{PORT}"}])
            assert account(a.request)["user"] is None
            for page, who in ((a, "alpha_phase"), (b, "beta_phase")):
                sign_in(page, who, password)
            assert session_cookie(a_context) and session_cookie(b_context)
            assert a.evaluate("!document.cookie.includes('__Host-piano_staging')")
            evidence["cookie"] = {"name": COOKIE, "secure": True, "httpOnly": True, "sameSite": "Strict"}
            api(admin, "account/login", "POST", {"username": "operator_phase", "password": password})
            check = api(admin, "admin/summary")
            assert check["profile"] == "server-auth-https" and check["version"].endswith(".3"), check
            ask(a.request, "admin/summary", status=403)
            ask(a.request, "system", status=403)
            boundary(a.request, data, home, evidence)
            _, headers = ask(a.request, "account/status")
            assert {"referrer-policy", "x-content-type-options", "content-security-policy"} <= headers.keys()
            assert "access-control-allow-origin" not in headers
            evidence["responseHeaders"] = {k: headers[k] for k in
                ("cache-control", "content-security-policy", "x-content-type-options", "referrer-policy")}
            midi_key = api(a.request, "library/import?name=Alpha-private.mid", "POST", midi)["id"]
            audio = (OUT / "phase09-final.mp3").read_bytes()
            audio_key = api(a.request, "library/import?name=Alpha-private.mp3", "POST", audio)["id"]
            assert api(b.request, "library/songs")["total"] == 0
            assert ask(a.request, "library/assets/" + midi_key, status=206, headers={"Range": "bytes=0-3"})[0] == b"MThd"
            chunk, headers = ask(a.request, "library/assets/" + audio_key, status=206,
                                 headers={"Range": "bytes=0-15"})
            assert chunk == audio[:16] and headers["content-range"].startswith("bytes 0-15/")
            for key in (midi_key, audio_key):
                ask(b.request, "library/assets/" + key, status=404, headers={"Range": "bytes=0-3"})
                ask(admin, "library/assets/" + key, status=404)
            derivative = (ROOT / "frontend/public/examples/melody.mid").read_bytes()
            arrangement = f"library/arrangements/{midi_key}?name=Alpha-arranged.mid&level=beginner"
            derived = api(a.request, arrangement, "POST", derivative)["id"]
            api(b.request, arrangement, "POST", derivative, 404)
            ask(b.request, "library/assets/" + derived, status=404)
            assert api(b.request, "library/import?name=Beta-original.mp3", "POST", audio)["id"] == audio_key
            beta = account(b.request)["user"]["id"]
            admin_path = "admin/users/" + beta
            api(admin, admin_path, "PATCH", {"quota": 65536})
            api(b.request, "library/import?name=Too-large-for-quota.wav", "POST", sample_wav(5), 413)
            api(admin, admin_path, "PATCH", {"quota": 500 * 1024**2})
            print("Owners and quota", flush=True)
            jobs(a.request, b.request, a, admin, evidence)
            owner_cache(a.request, b.request, audio_key)
            evidence["ownerMP3CacheIsolation"] = True
            print("AI 180s and owner cache", flush=True)
            a.locator(".midi-file").set_input_files(fixture)
            expect(a.get_by_test_id("midi-name")).to_have_text(fixture.name)
            assert page_canvas(a)
            button(a, "Bắt đầu Game").click()
            expect(a.get_by_test_id("practice-result")).to_be_visible(timeout=35000)
            for _ in range(80):
                history = api(a.request, "sessions")
                if history:
                    break
                time.sleep(.075)
            assert len(history) == 1
            assert api(b.request, "sessions") == []
            ask(b.request, "sessions/" + history[0]["id"], status=404)
            export, _ = ask(a.request, "account/export", "POST", csrf=account(a.request)["csrf"])
            with zipfile.ZipFile(io.BytesIO(export)) as archive:
                assert archive.testzip() is None and "accounts.sqlite3" not in archive.namelist()
                assert archive.read("library-media/" + audio_key + ".media") == audio
                assert beta.encode() not in archive.read("manifest.json")
            evidence["userExportBytes"] = len(export)
            started = time.perf_counter()
            for _ in range(20):
                ask(a.request, "account/stats")
            evidence["meanAccountStatsMs"] = round((time.perf_counter() - started) * 50, 2)
            check = api(admin, "admin/summary")
            evidence["adminMetrics"] = check
            print("Game and export", flush=True)
            original = session_cookie(a_context)
            api(a.request, "account/login", "POST", {"username": "alpha_phase", "password": password})
            assert original != session_cookie(a_context)
            assert ask(admin, "library/songs", headers={"Cookie": COOKIE + "=" + original}, status=401)
            a.reload()
            expect(button(a, "Đăng xuất")).to_be_visible()
            extra = a_context.new_page()
            extra.goto(URL)
            expect(button(extra, "Đăng xuất")).to_be_visible()
            button(a, "Đăng xuất").click()
            for page in (a, extra):
                expect(page.get_by_text("Chế độ khách", exact=True)).to_be_visible(timeout=15000)
            assert any(c["name"] == "piano_session" and c["value"] == "preview-fixture" for c in a_context.cookies())
            sign_in(a, "beta_phase", password)
            assert set(r["title"] for r in api(a.request, "library/songs")["items"]) == {"Beta-original.mp3", "Beta-loop.wav"}
            expect(button(extra, "Đăng xuất")).to_be_visible()
            api(admin, admin_path, "PATCH", {"revoke": True})
            for client in (a.request, b.request):
                ask(client, "library/songs", status=401)
            a.reload()
            sign_in(a, "alpha_phase", password)
            evidence["multiTabRotationLogoutAndRevoke"] = True
            for attempt in range(7):
                status = 401 if attempt < 6 else 429
                api(admin, "account/login", "POST",
                    {"username": "unknown_phase", "password": password}, status,
                    headers={"X-Forwarded-For": f"192.0.2.{attempt + 1}"})
            evidence["rateLimitStatus"] = 429
        archived = wsl(*environment(data), "bash", "scripts/backup_staging.sh", backup).splitlines()[-1]
        filename = archived.rsplit("/", 1)[1]
        checksum = wsl("sha256sum", archived).split()[0]
        assert checksum == wsl("cat", archived + ".sha256").split()[0]
        assert wsl("stat", "-c", "%a", archived) == "600"
        wsl(*environment(data), "bash", "scripts/auth_admin.sh", "restore", "--archive", archived,
            "--target", restored, input="RESTORE\n")
        print("Backup restored to an independent directory", flush=True)
        with service(data, "after-backup"):
            assert isinstance(api(admin, "admin/summary")["lastBackupAt"], int)
            evidence["backupVisibleInMonitor"] = True
        with service(restored, "restore"):
            assert account(a.request)["user"] is None
            ask(a.request, "library/songs", status=401)
            assert account(admin)["user"] is None
            for page, who in ((a, "alpha_phase"), (b, "beta_phase")):
                page.reload()
                sign_in(page, who, password)
            actual, _ = ask(a.request, "library/assets/" + audio_key)
            assert hashlib.sha256(actual).hexdigest() == audio_key
            assert ask(a.request, "library/assets/" + midi_key)[0] == midi
            assert ask(a.request, "library/assets/" + derived)[0] == derivative
            ask(b.request, "library/assets/" + midi_key, status=404)
            assert api(a.request, "sessions")[0]["id"] == history[0]["id"]
            assert api(b.request, "sessions") == []
            evidence["restore"] = {"checksum": checksum, "archive": filename, "mediaSha256": audio_key,
                                   "sessionsRevoked": True, "loginAndOwnerIsolation": True,
                                   "gameAndArrangementRestored": True}
    assert not errors, errors
    evidence["browserErrors"] = errors
    (OUT / "phase15a-https-e2e.json").write_text(json.dumps(evidence, indent=2), "utf-8")


def page_canvas(page):
    return page.evaluate("Array.from(document.querySelectorAll('canvas')).some(c => c.width > 0 && c.height > 0)")


if __name__ == "__main__":
    main()
