"""Fixed operations for the root-owned Home Lab launcher snapshot."""
import fcntl
import http.client
import os
import sqlite3
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from deploy.homelab.dev import dev  # noqa: E402
from deploy.homelab.monitoring import probe  # noqa: E402

RUNTIME = Path("/run/totet-homelab")
DOCKER = ("/usr/bin/docker", "--context", "default")
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root", "DOCKER_CONFIG": str(ROOT / "docker")}
STACKS = {
    "piano-homelab-management": (("deploy/homelab/management/compose.yaml",), ("portainer",),
                                ("piano-homelab-management_management_data",)),
    "piano-homelab-app": (("compose.yaml", "compose.https.yaml", "deploy/homelab/piano/compose.override.yaml"),
                         ("studio", "proxy"), ("piano-homelab-app_data", "piano-homelab-app_https_socket")),
    "piano-homelab-monitoring": (("deploy/homelab/monitoring/compose.yaml",), ("kuma", "backup-health"),
                                ("piano-homelab-monitoring_monitoring_data",)),
}
DASHBOARD = "http://127.0.0.1:3001/dashboard"
LOCAL = {
    "portainer": "https://localhost:9446", "piano": "https://localhost:9448",
    "native": "http://127.0.0.1:8767", "staging": "https://localhost:9443",
    "preview": "relay 127.0.0.1:9445 (exact private origin)", "local": "https://localhost:9460",
}


def command(*args, capture=False, env=ENV):
    return subprocess.run(args, cwd=ROOT, env=env, text=True, check=True,
                          timeout=120, stdout=subprocess.PIPE if capture else None).stdout


def running(name):
    return name in command(*DOCKER, "ps", "--format", "{{.Names}}", capture=True).splitlines()


def ensure_core():
    command("/usr/bin/systemctl", "start", "docker.service")
    variables = {**ENV, "PIANO_PORTAINER_PORT": "9446", "PIANO_TLS_HOST_PORT": "9448",
                 "PIANO_MANAGEMENT_TLS": str(ROOT / "management-tls"),
                 "PIANO_TLS_BUNDLE_PATH": str(ROOT / "piano-tls")}
    errors = []
    for project, (files, services, volumes) in STACKS.items():
        try:
            command(*DOCKER, "volume", "inspect", "--format", "{{.Name}}", *volumes, capture=True)
            compose = [*DOCKER, "compose", "--env-file", "/dev/null", "-p", project]
            for file in files:
                compose.extend(("-f", str(ROOT / file)))
            for service in services:
                name = f"{project}-{service}-1"
                if running(name):
                    continue
                # The root snapshot supplies the Compose model and every code/config bind mount.
                command(*compose, "up", "-d", "--wait", "--wait-timeout", "75",
                        "--no-deps", "--no-build", "--pull", "never", service, env=variables)
        except (OSError, subprocess.SubprocessError):
            errors.append(project)
    old = subprocess.run(["/usr/bin/systemctl", "is-active", "--quiet", "piano-kuma-probe.service"], env=ENV)
    if old.returncode != 0:
        command("/usr/bin/systemctl", "start", "totet-homelab-probe.service")
    if errors:
        raise RuntimeError("Core startup failed: " + ", ".join(errors))


def public_url():
    receipt = dev.STATE / "public-url"
    if not dev.ONLINE.is_file() or not receipt.is_file():
        return "closed", None
    origin = receipt.read_text("ascii").strip()
    if not dev.QUICK_ORIGIN.fullmatch(origin):
        return "invalid receipt", None
    if not all(dev.running(service) for service in ("cloudflared", "caddy-dev", "studio-dev")):
        return "receipt exists, Dev stack incomplete", None
    status, message, _ = probe.measure("public")
    if status != "up":
        return message, None
    try:
        dev.edge_homepage(origin)
    except (OSError, RuntimeError, http.client.HTTPException) as error:
        return f"homepage failed ({type(error).__name__})", None
    return "healthy", origin


def read_kuma():
    output = command(*DOCKER, "volume", "inspect", "--format", "{{.Mountpoint}}",
                     "piano-homelab-monitoring_monitoring_data", capture=True)
    database = Path(output.strip()) / "kuma.db"
    with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=3) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        rows = db.execute("""
            SELECT m.id, m.active, h.status, h.time, h.msg
            FROM monitor m LEFT JOIN heartbeat h ON h.id = (
                SELECT id FROM heartbeat WHERE monitor_id = m.id ORDER BY id DESC LIMIT 1
            )
        """).fetchall()
    statuses = {0: "Down", 1: "Up", 2: "Pending", 3: "Maintenance"}
    counts = Counter(statuses.get(status, "Unknown") if active else "Paused" for _, active, status, _, _ in rows)
    return counts, {row[0]: row[1:] for row in rows}


def report():
    services = {}
    for key, url in LOCAL.items():
        status, message, _ = probe.measure(key)
        if key == "local" and message == "ConnectionRefusedError":
            status, message = "standby", "Dev local stopped"
        services[key] = {"url": url, "state": status, "detail": message}
    dashboard = "down"
    try:
        with urllib.request.urlopen(DASHBOARD, timeout=5) as response:
            if response.status == 200:
                dashboard = "up"
    except (OSError, http.client.HTTPException):
        pass
    try:
        public, origin = public_url()
    except (OSError, ValueError, RuntimeError):
        public, origin = "receipt unavailable", None
    try:
        counts, monitors = read_kuma()
        active, status, timestamp, message = monitors.get(7, (None, None, None, ""))
        tracked = bool(active and status == 1 and origin and message == f"HTTPS verified: {origin[8:]}")
        message = ("Up, current hostname" if tracked else
                   "Paused" if active == 0 else "waiting for real heartbeat" if origin else "no verified public URL")
        kuma = {"counts": counts, "public": message, "heartbeatUTC": timestamp}
    except (OSError, ValueError, sqlite3.Error, subprocess.SubprocessError):
        kuma = {"error": "monitor database unavailable"}
    output = {"checked": int(time.time()), "services": services, "kuma": kuma,
              "dashboard": dashboard, "public": public, "url": origin,
              "tls": probe.measure("certs")[:2], "backup": probe.measure("backup")[:2]}
    probe.publish_json(RUNTIME / "status.json", output, 0o644)


def start_public():
    state, url = public_url()
    if url:
        print("Existing public demo passed health and homepage", flush=True)
        return
    if any(dev.running(service) for service in ("caddy-dev", "cloudflared", "studio-dev", "caddy-local")):
        raise RuntimeError(f"Dev is already running ({state}). Inspect it before changing profiles.")
    sys.argv = ["dev.py", "enable-public"]
    dev.main()


def main():
    action = sys.argv[1]
    os.umask(0o077)
    dev.EMPTY_ENV = ENV
    if action == "public":
        start_public()
    elif action == "close":
        sys.argv = ["dev.py", "disable-public"]
        dev.main()
    elif action == "start":
        with (RUNTIME / "core.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            ensure_core()
    elif action == "status":
        report()


if __name__ == "__main__":
    main()
