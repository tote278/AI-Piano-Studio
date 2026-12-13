"""Enroll fixed push monitors through the pinned Kuma browser client, after owner login."""
import argparse
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from probe import CADENCE, NAMES, ROOT

BACKUP_URL = "http://backup-health:8080/backup"

CONNECT = """async () => {
    window.kuma = io(location.origin, {forceNew:true});
    window.records = {};
    kuma.on('monitorList', rows => {window.records = rows;});
    window.rpc = (name, ...args) => new Promise((resolve,reject) => {
        kuma.timeout(15000).emit(name, ...args, (err, answer) => {
            if(err || !answer?.ok) reject(new Error(name + ': ' + (answer?.msg || 'failed')));
            else resolve(answer);
        });
    });
    await new Promise((resolve,reject) => {
        kuma.once('connect', resolve); kuma.once('connect_error', reject);
    });
}"""


def connect(page, origin):
    path = origin + "/phase15c4-local-client"
    page.route(path, lambda route: route.fulfill(content_type="text/html", body="<title>Kuma local setup</title>"))
    page.goto(path)
    page.add_script_tag(url=origin + "/socket.io/socket.io.js")
    page.evaluate(CONNECT)


def rpc(page, event, *args):
    return page.evaluate("([name,...args]) => rpc(name,...args)", [event, *args])


def enroll(page, key, name, active, cadence):
    rpc(page, "getMonitorList")
    existing = page.evaluate("name => Object.values(records).find(m => m.name === name)?.id", name)
    if existing:
        row = rpc(page, "getMonitor", existing)["monitor"]
        if row["type"] != "push" or not row.get("pushToken"):
            raise RuntimeError("Name already used by a different monitor: " + name)
        return existing, row["pushToken"], bool(row["active"])
    token = secrets.token_hex(16)
    record = {"type": "push", "name": name, "pushToken": token, "interval": cadence + 45,
              "retryInterval": 30, "maxretries": 1, "active": active, "parent": None,
              "accepted_statuscodes": ["200-299"], "notificationIDList": {}, "conditions": [],
              "description": "Fixed host probe / " + key}
    return rpc(page, "add", record)["monitorID"], token, active


def enroll_backup(page):
    rpc(page, "getMonitorList")
    existing = page.evaluate("name => Object.values(records).find(m => m.name === name)?.id", NAMES["backup"])
    record = {"type": "http", "name": NAMES["backup"], "url": BACKUP_URL, "method": "GET",
              "pushToken": None, "interval": 60, "timeout": 5, "retryInterval": 20, "maxretries": 1,
              "accepted_statuscodes": ["200"], "description": "Host backup health over the private monitoring bridge"}
    if existing:
        current = rpc(page, "getMonitor", existing)["monitor"]
        if current["type"] not in {"push", "http"}:
            raise RuntimeError("Backup monitor name belongs to a different monitor")
        if current["type"] == "http" and current["url"] == BACKUP_URL and not current["pushToken"]:
            return existing
        rpc(page, "editMonitor", {**current, **record})
        return existing
    record.update({"active": True, "parent": None, "notificationIDList": {}, "conditions": []})
    return rpc(page, "add", record)["monitorID"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup-only", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from tests.phase15c1_container import BROWSER_PATH, CHROMIUM
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(BROWSER_PATH)
    origin = "http://127.0.0.1:3001"
    with sync_playwright() as pw, pw.chromium.launch(headless=False, **CHROMIUM) as browser:
        page = browser.new_page()
        page.goto(origin)
        print("Complete setup or sign in in the local Kuma window.", flush=True)
        page.wait_for_function("() => !!(localStorage.token || sessionStorage.token)", timeout=900000)
        connect(page, origin)
        page.evaluate("() => rpc('loginByToken',localStorage.token || sessionStorage.token).then(() => true)")
        monitor_id = enroll_backup(page)
        probe = Path(__file__).with_name("probe.py")
        if args.backup_only:
            subprocess.run(["sudo", "python3", "-B", str(probe), "retire-backup-token"], check=True)
            print(f"Backup HTTP monitor configured: {monitor_id}", flush=True)
            return
        output = {}
        for key, name in NAMES.items():
            if key == "backup":
                continue
            active = key in {"piano", "portainer", "certs"}
            if key in {"native", "preview", "staging", "local", "public"}:
                active = subprocess.run(["sudo", "python3", "-B", str(Path(__file__).with_name("probe.py")), "available", key]).returncode == 0
            _, token, enabled = enroll(page, key, name, active, CADENCE[key])
            output[key] = token
            print(name, "enabled" if enabled else "paused")
        subprocess.run(["sudo", "python3", "-B", str(Path(__file__).with_name("probe.py")), "install"],
                       input=json.dumps(output), text=True, check=True)
        print("Enrollment saved. Use start-monitoring to run host probes.")


if __name__ == "__main__":
    main()
