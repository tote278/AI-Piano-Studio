"""Production-image HTTPS, ownership, inference and volume acceptance on the Home Lab Engine."""
import hashlib
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests import phase15b_private as ui  # noqa: E402
from tests.phase13_linux import sample_wav  # noqa: E402

ENGINE = ("sudo", "docker", "--context", "default")
IMAGE = "ai-piano-studio:homelab-15c1"
APP = "/var/lib/piano-studio"
BROWSER_PATH = ui.STAGE / "browser-binaries"
CHROMIUM = {"channel": "chromium", "args": ["--no-proxy-server"]}
COOKIE = "__Host-piano_staging"


def run(args, data=None, timeout=100):
    command = [*map(str, args)]
    result = subprocess.run(command, cwd=ROOT, input=data, capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{' '.join(command[:12])}: {result.stderr.decode('utf-8', 'replace')[-1200:]}")
    return result.stdout


def context(project, env):
    return (*ENGINE, "compose", "-p", project, "--env-file", env,
            "-f", "compose.yaml", "-f", "compose.https.yaml", "-f", "deploy/homelab/piano/compose.override.yaml")


class Client(ui.Client):
    def request(self, *args, origin=None, **kwargs):
        return super().request(*args, origin=origin or ui.URL, **kwargs)


def web_at(port, ca):
    ui.HOST, ui.PORT = "localhost", port
    ui.AUTHORITY = f"localhost:{port}"
    ui.URL, ui.CA, ui.COOKIE = f"https://{ui.AUTHORITY}", ca, COOKIE


def tls_health():
    for _ in range(50):
        try:
            if Client().api("health") == {"status": "ok"}:
                return
        except (OSError, AssertionError):
            time.sleep(.2)
    raise AssertionError("TLS health failed")


def fixture(compose, password):
    source = """import sys
from pathlib import Path
from backend.studio.accounts import Accounts
p=Path('/var/lib/piano-studio')
(p/'.https-staging').touch()
store=Accounts(p)
store.initialize()
secret=sys.stdin.read().strip()
store.create('mobile_alpha','Fixture Alpha',secret)
store.create('mobile_beta','Fixture Beta',secret)
store.create('pilot_admin','Fixture Admin',secret,'admin')
"""
    run([*compose, "run", "--no-deps", "--rm", "-T", "--entrypoint", "python",
         "studio", "-c", source], password.encode())


def config(folder, bundle, volume, port):
    dest = folder / f"compose-{port}.env"
    dest.write_text(f"PIANO_TLS_HOST_PORT={port}\nPIANO_TLS_BUNDLE_PATH={bundle}\nPIANO_HOMELAB_DATA_VOLUME={volume}\n")
    return dest


def install_nss(folder, ca):
    xdg = folder / "chrome"
    nss = xdg / "pki/nssdb"
    nss.mkdir(parents=True)
    certutil = next(Path("/tmp").glob("piano-nss.*/tool/usr/bin/certutil"))
    run([certutil, "-N", "-d", f"sql:{nss}", "--empty-password"])
    run([certutil, "-A", "-d", f"sql:{nss}", "-i", ca, "-n", "Piano container test", "-t", "C,,"])
    return {**os.environ, "XDG_DATA_HOME": str(xdg), "PLAYWRIGHT_BROWSERS_PATH": str(BROWSER_PATH)}


def wait_job(client, identifier, terminal="completed"):
    for _ in range(350):
        current = client.api("ai/jobs/" + identifier)
        if current["state"] in ("completed", "cancelled", "failed"):
            assert current["state"] == terminal, current["error"]
            return current
        time.sleep(.05)
    raise AssertionError("Timed out waiting for AI")


def piano_pcm(page, context):
    key = page.locator('[data-midi="60"]')
    key.tap()
    cdp = context.new_cdp_session(page)
    cdp.send("Input.dispatchTouchEvent", {"type":"touchStart","touchPoints":[ui.point(page,60,1)]})
    try:
        return ui.read_pcm(page)
    finally:
        cdp.send("Input.dispatchTouchEvent", {"type":"touchEnd","touchPoints":[]})
        cdp.detach()


def run_workflow(compose, browser_env, password):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSER_PATH)
    assert not (Path.home() / ".pki/nssdb").is_dir()
    evidence = {"browserErrors": []}
    with sync_playwright() as playwright, playwright.chromium.launch(env=browser_env, **CHROMIUM) as browser:
        mobile = browser.new_context(**playwright.devices["Pixel 7"], accept_downloads=True)
        other = browser.new_context(viewport={"width":1280,"height":760})
        page, second = mobile.new_page(), other.new_page()
        ui.install_probe(page, evidence["browserErrors"])
        ui.install_probe(second, evidence["browserErrors"])
        for tab in (page, second):
            assert tab.goto(ui.URL).ok
            assert tab.evaluate("isSecureContext && !!crypto.subtle")
        a, b, admin = Client(mobile), Client(other), Client()
        a.api("library/songs", status=401)
        evidence["guestPianoPCM"] = piano_pcm(page, mobile)
        ui.sign_in(page, "mobile_alpha", password, tap=True)
        ui.sign_in(second, "mobile_beta", password)
        cookie, = [c for c in mobile.cookies(ui.URL) if c["name"] == COOKIE]
        assert cookie["secure"] and cookie["httpOnly"] and cookie["sameSite"] == "Strict"
        a.api("account/preferences", "PATCH", {"values":{}}, 403, with_csrf=False)
        a.api("account/status", status=403, origin="https://outside.invalid")
        a.api("admin/summary", status=403)
        a.api("account/status", extra={"X-Piano-Proxy-Key":"ignored", "X-Forwarded-Host":"outside.invalid",
                                      "X-Forwarded-For":"192.0.2.20","X-Forwarded-Proto":"http"})
        a.request("health", status=421, extra={"Host":"example.invalid"})
        assert run([*compose,"exec","-T","studio","python","-c",
                    "import socket; s=socket.socket(socket.AF_UNIX); s.connect('/var/lib/piano-studio/.proxy/studio.sock'); "
                    "s.sendall(b'GET /api/health HTTP/1.1\\r\\nHost: localhost:9451\\r\\nConnection: close\\r\\n\\r\\n'); "
                    "assert b'403' in s.recv(2048); print('403')"]).strip() == b"403"
        admin.api("account/login","POST",{"username":"pilot_admin","password":password})
        evidence["idleAdmin"] = admin.api("admin/summary")
        b_user = b.api("account/status")["user"]["id"]
        admin.api("admin/users/" + b_user, "PATCH", {"quota":65536})
        b.api("library/import?name=blocked.wav","POST",ui.WAV.read_bytes(),413)
        admin.api("admin/users/" + b_user, "PATCH", {"quota":500*1024**2})
        midi = a.api("library/import?name=qa-original.mid","POST",ui.MID)["id"]
        media = a.api("library/import?name=qa-audio.mp3","POST",ui.AUDIO.read_bytes())["id"]
        arrangement_bytes = (ROOT/"frontend/public/examples/chords.mid").read_bytes()
        arrangement = a.api("library/arrangements/" + midi + "?name=QA-arranged.mid&level=beginner",
                            "POST", arrangement_bytes)["id"]
        assert a.request("library/assets/"+media,status=206,extra={"Range":"bytes=0-15"})[0] == ui.AUDIO.read_bytes()[:16]
        b.request("library/assets/"+midi,status=404,extra={"Range":"bytes=0-3"})
        b.request("library/assets/"+arrangement,status=404)
        ui.lesson(page)
        for mode in ("falling", "wait", "auto"):
            page.locator(f'[data-mode="{mode}"]').tap()
            ui.button(page, "Phát nhạc").tap()
            expect(page.get_by_test_id("midi-state")).to_have_attribute("data-state","waiting" if mode=="wait" else "playing")
            ui.button(page,"Dừng").tap()
        ui.button(page,"Bắt đầu Game").tap()
        expect(page.get_by_test_id("practice-result")).to_be_visible(timeout=30000)
        for _ in range(50):
            history = a.api("sessions")
            if history:
                break
            time.sleep(.05)
        assert len(history) == 1
        ui.button(page, "Bắt đầu Practice").tap()
        expect(page.get_by_test_id("midi-state")).to_have_attribute("data-state", "playing")
        ui.button(page,"Dừng").tap()
        job = ui.inference(page,a,b,evidence)
        ui.owner_cache(b,job)
        ui.button(page,"Chỉnh sửa MIDI").tap()
        expect(page.get_by_test_id("arrangement-roll")).to_be_visible()
        long_key = a.api("library/import?name=qa-180.wav","POST",sample_wav(180))["id"]
        short_key = a.api("library/import?name=qa-30.wav","POST",sample_wav(30))["id"]
        initial = a.api("ai/jobs","POST",{"source":long_key,"force":True})["id"]
        now = time.monotonic()
        pending = a.api("ai/jobs","POST",{"source":short_key,"force":True})["id"]
        ui.button(page,"Studio").tap()
        evidence["pianoDuringAI"] = piano_pcm(page, mobile)
        evidence["busy"] = admin.api("admin/summary")
        evidence["containerStats"] = run([*ENGINE,"stats","--no-stream","--format","{{json .}}",
                                          run([*compose,"ps","-q","studio"]).decode().strip()]).decode().strip()
        evidence["bench180"] = wait_job(a,initial)["summary"]
        evidence["bench30"] = wait_job(a,pending)["summary"]
        evidence["queueAndBothJobsSeconds"] = time.monotonic() - now
        cancelled = a.api("ai/jobs","POST",{"source":long_key,"force":True})["id"]
        a.api("ai/jobs/"+cancelled,"DELETE")
        wait_job(a,cancelled,"cancelled")
        admin.api("admin/users/"+b_user,"PATCH",{"revoke":True})
        b.api("library/songs",status=401)
        assert not evidence["browserErrors"], evidence["browserErrors"]
        ids = {"midi":midi,"media":media,"arrangement":arrangement,"game":history[0]["id"]}
        return evidence,ids,a.credential()


def volume_check(compose, restored, path, ids, password, token):
    a = Client()
    a.token = token
    run([*compose,"restart"])
    tls_health()
    assert hashlib.sha256(a.request("library/assets/"+ids["media"])[0]).hexdigest() == ids["media"]
    run([*compose,"up","-d","--wait","--force-recreate","--no-build"])
    tls_health()
    assert a.request("library/assets/"+ids["midi"])[0] == ui.MID
    run([*compose,"stop"])
    source = f"piano-homelab-qa-{path.name.rsplit('-',1)[1]}_data"
    backup = path / "backup"
    run(["sudo","install","-d","-m","0700","-o","10001","-g","10001",backup])
    operation = (*ENGINE,"run","--rm","--network","none","--pull","never",
                 "-e","PIANO_PROFILE=server-auth-https","-e",f"PIANO_STUDIO_DATA={APP}","--entrypoint","python")
    run([*operation,"--mount",f"type=volume,source={source},target={APP}",
         "--mount",f"type=bind,source={backup},target=/backup",IMAGE,
         "-m","backend.studio.auth_ops","backup","--archive","/backup/drill.zip"])
    verified_sha = run(["sudo","sha256sum",backup/"drill.zip"]).decode().split()[0]
    volume = f"piano-homelab-restore-{path.name.rsplit('-',1)[1]}"
    run([*ENGINE,"volume","create",volume])
    run([*operation,"--mount",f"type=volume,source={volume},target={APP}",
         "--mount",f"type=bind,source={backup},target=/backup,readonly",
         "--mount",f"type=bind,source={ROOT}/deploy/homelab/scripts/restore_volume.py,target=/app/restore_volume.py,readonly",
         IMAGE,"/app/restore_volume.py","/backup/drill.zip",APP])
    run([*restored,"up","-d","--wait","--no-build"])
    web_at(9452,ui.CA)
    tls_health()
    a.api("library/songs",status=401)
    a.token = ""
    a.api("account/login","POST",{"username":"mobile_alpha","password":password})
    assert a.request("library/assets/"+ids["midi"])[0] == ui.MID
    assert hashlib.sha256(a.request("library/assets/"+ids["media"])[0]).hexdigest() == ids["media"]
    assert a.request("library/assets/"+ids["arrangement"])[0] == (ROOT/"frontend/public/examples/chords.mid").read_bytes()
    assert any(r["id"]==ids["game"] for r in a.api("sessions"))
    b = Client()
    b.api("account/login","POST",{"username":"mobile_beta","password":password})
    b.request("library/assets/"+ids["midi"],status=404)
    return {"restart":True,"recreate":True,"newVolume":volume,"backupSHA256":verified_sha,
            "restoredMediaAndHistory":True,"oldSessionRejected":True}


def main():
    os.umask(0o077)
    lab = Path.home() / ".local/share/ai-piano-studio-phase15c1"
    folder = Path(tempfile.mkdtemp(prefix="qa-", dir=lab))
    suffix = folder.name.rsplit("-",1)[1].replace("_","x").lower()
    new_name = folder.with_name("qa-" + suffix)
    if new_name != folder:
        folder = folder.rename(new_name)
    run(["bash","scripts/tls_bundle.sh",folder/"tls"])
    bundle = folder / "tls"
    for file in ("proxy.token","localhost.pem","localhost.key"):
        run(["sudo","chown","10001:10001",bundle/file])
    ca = bundle / "ca.pem"
    web_at(9451, ca)
    project = f"piano-homelab-qa-{suffix}"
    compose = context(project, config(folder,bundle,project+"_data",9451))
    restored = context(f"piano-homelab-restore-{suffix}",
                       config(folder,bundle,f"piano-homelab-restore-{suffix}",9452))
    password = secrets.token_urlsafe(24)
    evidence = {}
    try:
        fixture(compose,password)
        started = time.perf_counter()
        run([*compose,"up","-d","--wait","--no-build"])
        tls_health()
        evidence,ids,token = run_workflow(compose,install_nss(folder,ca),password)
        evidence["volume"] = volume_check(compose,restored,folder,ids,password,token)
        evidence["totalSeconds"] = time.perf_counter() - started
    finally:
        for label, stack in (("qa",compose),("restore",restored)):
            try:
                (ROOT/"tests"/f"phase15c1-{label}-containers.log").write_bytes(run([*stack,"logs","--tail","100"]))
            finally:
                run([*stack,"stop"],timeout=70)
        (ROOT/"tests/phase15c1-container-e2e.json").write_text(json.dumps(evidence,indent=2),"utf-8")


if __name__ == "__main__":
    main()
