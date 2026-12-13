"""Fixed actions in the root-owned addition to the existing launcher snapshot."""
import fcntl
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from deploy.homelab.launcher import operations as ops  # noqa: E402

HERE = Path(__file__).resolve().parent
PROJECTS = {"piano": ("piano-homelab-app", ("proxy", "studio")),
            "kuma": ("piano-homelab-monitoring", ("kuma", "backup-health")),
            "portainer": ("piano-homelab-management", ("portainer",))}
ENV = {**ops.ENV, "PIANO_HOMELAB_HOME": str(ROOT / "backup-state")}
DEV = "piano-studio-dev-studio-dev-1"


def run(*args, timeout=180):
    return subprocess.run(args, cwd=ROOT, env=ENV, check=True, text=True,
                          stdout=subprocess.PIPE, timeout=timeout).stdout.strip()


def docker(*args):
    return run(*ops.DOCKER, *args)


def active(target):
    project, services = PROJECTS[target]
    result = []
    for service in services:
        ids = docker("ps", "-q", "--no-trunc", "--filter", "label=com.docker.compose.project=" + project,
                     "--filter", "label=com.docker.compose.service=" + service)
        if not ids:
            continue
        if len(ids.splitlines()) != 1 or docker("inspect", "-f", "{{.Name}}", ids) != f"/{project}-{service}-1":
            raise RuntimeError(f"Unexpected container identity in {project}/{service}")
        result.append(ids)
    return result


def idle(container):
    if not ops.running(container):
        return
    docker("exec", "--user", "10001:10001", container, "python", "-IBc",
           (HERE / "queue_check.py").read_text(), "/var/lib/piano-studio")


@contextmanager
def quiesce(target, restore):
    ids = active(target)
    paused = []
    try:
        for cid in ids:
            # The proxy is closed before checking the writer a second time.
            if target == "piano":
                idle("piano-homelab-app-studio-1")
            docker("stop", "-t", "45", cid)
            paused.append(cid)
        yield
    except BaseException:
        restore = True
        raise
    finally:
        if restore:
            for cid in reversed(paused):
                docker("start", cid)


def dev_stop():
    # Hold the same lock as enable-public. Fence new requests before checking the queue again.
    dev = ops.dev
    with (dev.STATE / ".operator-lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not any(dev.running(s) for s in ("studio-dev", "caddy-dev", "cloudflared", "caddy-local")):
            return
        idle(DEV)
        ingress = [s for s in ("caddy-local", "caddy-dev") if dev.running(s)]
        if ingress:
            dev.compose("stop", *ingress)
        try:
            idle(DEV)
        except BaseException:
            if ingress:
                dev.compose("start", *ingress)
            raise
        dev.stop()
        dev.revoke()


def metrics():
    counts = docker("ps", "-a", "--format", "{{.State}}").splitlines()
    dates = {}
    for name in ("piano", "dev"):
        base = Path("/var/lib/piano-home-backups", name)
        dates[name] = max((p.stat().st_mtime for p in base.glob("*.verified")
                           if p.with_suffix(".zip.gpg").is_file() and p.with_suffix(".zip.gpg.sha256").is_file()),
                          default=None)
    ops.probe.publish_json(ops.RUNTIME / "detail.json",
                           {"checked": time.time(), "running": counts.count("running"),
                            "stopped": counts.count("exited") + counts.count("created") + counts.count("dead"),
                            "backups": dates}, 0o644)


def main(action):
    ops.dev.EMPTY_ENV = ops.ENV
    if action == "metrics":
        metrics()
        return
    with (ops.RUNTIME / "core.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if action == "stop":
            idle(DEV)
            idle("piano-homelab-app-studio-1")
            dev_stop()
            for target in PROJECTS:
                with quiesce(target, restore=False):
                    pass
            for name in ("piano-kuma-probe.service", "totet-homelab-probe.service"):
                if subprocess.run(["/usr/bin/systemctl", "is-active", "--quiet", name]).returncode == 0:
                    run("/usr/bin/systemctl", "stop", name)
        elif action == "backup-piano":
            with quiesce("piano", restore=True):
                run("/usr/bin/bash", "deploy/homelab/scripts/home_lab.sh", "backup-piano", timeout=1800)
        elif action == "backup-dev":
            if any(ops.dev.running(s) for s in ("studio-dev", "cloudflared", "caddy-dev", "caddy-local")):
                raise RuntimeError("Close Dev ingress before starting the offline backup.")
            run("/usr/bin/bash", "deploy/homelab/scripts/home_lab.sh", "backup-dev", timeout=1800)
        elif action == "close-demo":
            idle(DEV)
            if (ops.dev.STATE / "public-url").is_file():
                dev_stop()
        elif action.startswith("restart-") and action[8:] in PROJECTS:
            target = action[8:]
            if len(active(target)) != len(PROJECTS[target][1]):
                raise RuntimeError("Service incomplete. Start the local system first.")
            with quiesce(target, restore=True):
                pass
        else:
            raise ValueError("Unknown fixed operation")


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1])
