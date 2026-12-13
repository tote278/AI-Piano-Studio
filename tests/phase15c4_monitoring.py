"""Exercise a separate Kuma installation and disposable health service using loopback only."""
import http.client
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "deploy/homelab/monitoring"), str(ROOT)]
from configure import connect, enroll, rpc  # noqa: E402

from tests.phase15c1_container import BROWSER_PATH, CHROMIUM  # noqa: E402

DOCKER = ["sudo", "docker", "--context", "default"]
ORIGIN = "http://127.0.0.1:13001"
APP = "http://127.0.0.1:13002"
FIXTURE = """
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import time
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        mode=Path('/tmp/mode')
        value=mode.read_text() if mode.exists() else '200'
        if value=='timeout': time.sleep(4)
        self.send_response(503 if value=='503' else 200)
        self.end_headers()
    def log_message(self, *args): pass
ThreadingHTTPServer(('0.0.0.0',8080),Handler).serve_forever()
"""


def docker(*args):
    return subprocess.check_output([*DOCKER, *args], text=True, timeout=100).strip()


def request(port, path, timeout=3):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", path)
        res = conn.getresponse()
        return res.status, res.read(2048)
    finally:
        conn.close()


def ready(port):
    for _ in range(80):
        try:
            if request(port, "/")[0] in (200, 302):
                return
        except OSError:
            pass
        time.sleep(1)
    raise RuntimeError("QA listener startup timed out")


def run(report):
    suffix = secrets.token_hex(5)
    kuma, fixture = "phase15c4-kuma-" + suffix, "phase15c4-health-" + suffix
    volume = "phase15c4-qa-" + suffix
    password = secrets.token_urlsafe(30)
    image = docker("inspect", "--format", "{{.Image}}", "piano-homelab-monitoring-kuma-1")
    docker("volume", "create", "--label", "org.piano.purpose=monitoring-qa", volume)
    report["qaVolume"] = volume
    started = []
    try:
        for name, options in (
            (fixture, ["-p", "127.0.0.1:13002:8080", "--entrypoint", "python", "ai-piano-studio:homelab-15c1", "-c", FIXTURE]),
            (kuma, ["-p", "127.0.0.1:13001:3001", "-v", volume + ":/app/data", "-e", "UPTIME_KUMA_DB_TYPE=sqlite", image]),
        ):
            docker("run", "-d", "--name", name, "--security-opt", "no-new-privileges", *options)
            started.append(name)
        ready(13001)
        ready(13002)
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSER_PATH)
        with sync_playwright() as pw, pw.chromium.launch(**CHROMIUM) as browser:
            page = browser.new_page()
            connect(page, ORIGIN)
            rpc(page, "setup", "qa_operator", password)
            def login():
                page.evaluate("""async credentials => {
                    const login = await rpc('login', credentials);
                    localStorage.setItem('token', login.token);
                }""", {"username": "qa_operator", "password": password})
            login()
            mid, token, _ = enroll(page, "qa", "QA / disposable health service", True, 60)
            row = rpc(page, "getMonitor", mid)["monitor"]
            row["description"] = "QA incident and recovery"
            row["maxretries"] = 0
            rpc(page, "editMonitor", row)
            rpc(page, "pauseMonitor", mid)
            assert not rpc(page, "getMonitor", mid)["monitor"]["active"]
            rpc(page, "resumeMonitor", mid)
            assert rpc(page, "getMonitor", mid)["monitor"]["active"]
            report["addEditPauseResume"] = True
            cases = []
            for case, expected in (("200", "200"), ("503", "503"), ("timeout", "timeout"),
                                   ("stop", "stopped"), ("restart", "200")):
                if case == "stop":
                    docker("stop", "-t", "2", fixture)
                elif case == "restart":
                    docker("start", fixture)
                    docker("exec", fixture, "python", "-c", "from pathlib import Path; Path('/tmp/mode').write_text('200')")
                    ready(13002)
                else:
                    docker("exec", fixture, "python", "-c", f"from pathlib import Path; Path('/tmp/mode').write_text('{case}')")
                start = time.monotonic()
                try:
                    actual = str(request(13002, "/health", timeout=.8)[0])
                except TimeoutError:
                    actual = "timeout"
                except (ConnectionError, http.client.HTTPException):
                    actual = "stopped"
                assert actual == expected, (case, actual)
                ping = round((time.monotonic()-start)*1000)
                query = urllib.parse.urlencode({"status": "up" if actual=="200" else "down", "msg": actual, "ping": ping})
                code, body = request(13001, "/api/push/" + token + "?" + query)
                assert code == 200 and json.loads(body)["ok"], (case, code)
                cases.append({"case":case,"outcome":actual,"elapsedMs":ping})
                time.sleep(1)
            report["healthCases"] = cases
            def beats():
                return [{k:b.get(k) for k in ("status","msg","ping","important")} for b in rpc(page, "getMonitorBeats", mid, 1)["data"]]
            before = beats()
            assert any(b["status"]==0 for b in before) and before[-1]["status"]==1
            assert any(b["ping"] is not None for b in before)
            docker("restart", "-t", "30", kuma)
            ready(13001)
            connect(page, ORIGIN)
            login()
            after = beats()
            assert all(b in after for b in before)
            assert rpc(page, "getMonitor", mid)["monitor"]["description"] == row["description"]
            page.goto(ORIGIN + "/dashboard/" + str(mid))
            page.get_by_text("QA / disposable health service", exact=True).first.wait_for()
            assert page.url.endswith("/dashboard/" + str(mid))
            report["dashboard"] = True
            report.update(incidentRecovered=True, responseTime=True, persistedAfterRestart=True, beats=after)
    finally:
        for name in reversed(started):
            docker("stop", "-t", "15", name)


if __name__ == "__main__":
    report = {}
    try:
        run(report)
    finally:
        (ROOT / "tests/phase15c4-incident.json").write_text(json.dumps(report, indent=2))
