"""Unprivileged WSL adapter. Native preview wrappers always run as the operator."""
import fcntl
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from queue_check import check  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
LIVE = Path("/run/totet-homelab")
LAUNCH = ROOT / "deploy/homelab/launcher/launch.sh"
PROFILES = {"native": ("phase14", 8767, "linux_server"), "staging": ("phase15a", 9443, "https_staging"),
            "preview": ("phase15b", 9445, "private_server")}
ORIGIN = ROOT / "tests/phase15b-lan-tls.json"


def run(*args, timeout=240, env=None):
    cmd = subprocess.run(args, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         timeout=timeout)
    if cmd.returncode:
        raise RuntimeError(cmd.stdout.strip()[-1800:] or f"{args[0]} failed ({cmd.returncode})")
    return cmd.stdout.strip()


def unit(name, timeout=250):
    try:
        return run("sudo", "-n", "/usr/bin/systemctl", "start", name + ".service", timeout=timeout)
    except RuntimeError as error:
        if "password" in str(error) or "not allowed" in str(error):
            raise RuntimeError("Chưa cài quyền sudo cố định cho " + name) from error
        log = run("journalctl", "-u", name, "-n", "10", "--no-pager", "-o", "cat")
        raise RuntimeError(str(error) + "\n" + log) from error


def native(name, action):
    profile, port, wrapper = PROFILES[name]
    folder = Path.home() / ".local/share" / ("ai-piano-studio-" + profile)
    env = {**os.environ, "PIANO_SERVER_HOME": str(folder), "PIANO_STUDIO_DATA": str(folder / "data"),
           "PIANO_SERVER_PORT": str(port)}
    if name == "native":
        env["PIANO_PROFILE"] = "server-auth"
    elif name == "preview":
        env.update(PIANO_TLS_ORIGIN=json.loads(ORIGIN.read_text())["candidateUrl"],
                   PIANO_PRIVATE_BIND="127.0.0.1", PIANO_PRIVATE_PORT="9445",
                   PIANO_TLS_BUNDLE=str(folder / "tls-lan"))
    listening = bool(run("ss", "-Hltn", f"sport = :{port}"))
    if listening:
        check(folder / "data")
        if action != "check":
            run("bash", f".release-build/{profile}-work/scripts/{wrapper}.sh", "stop", env=env)
    if action == "restart":
        run("bash", f".release-build/{profile}-work/scripts/{wrapper}.sh", "start", env=env)


def ticks():
    fields = [int(s) for s in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    return sum(fields), fields[3] + fields[4]


def tls_dates():
    trust = ROOT / ".release-build"
    targets = {"9446": ("localhost", "phase15c1-trust/management.pem"),
               "9448": ("localhost", "phase15c1-trust/piano.pem"),
               "9443": ("localhost", "phase15a-trust/ca.pem"),
               "9445": (urlsplit(json.loads(ORIGIN.read_text())["candidateUrl"]).hostname, "phase15b-trust/ca-lan.pem")}
    dates: dict[str, int | None] = {}
    for port, (host, pem) in targets.items():
        try:
            context = ssl.create_default_context(cafile=str(trust / pem))
            with socket.create_connection(("127.0.0.1", int(port)), 2) as conn:
                with context.wrap_socket(conn, server_hostname=host) as secure:
                    certificate = secure.getpeercert()
                    expiry = certificate.get("notAfter") if certificate else None
                    dates[port] = ssl.cert_time_to_seconds(expiry) if isinstance(expiry, str) else None
        except (ValueError, OSError):
            dates[port] = None
    return dates


def fresh(path, since):
    data = json.loads(path.read_text())
    if data["checked"] < int(since) or time.time() - data["checked"] > 120:
        raise RuntimeError("Snapshot hết hạn")
    return data


def overview(reuse=False):
    since = time.time()
    if not reuse:
        unit("totet-homelab-status")
    data = fresh(LIVE / "status.json", since - (120 if reuse else 0))
    try:
        unit("totet-control-metrics")
        data.update(fresh(LIVE / "detail.json", since))
    except (ValueError, OSError, RuntimeError) as error:
        data["metricsError"] = str(error)
    begin, idle = ticks()
    time.sleep(0.25)
    end, idle_end = ticks()
    data["cpu"] = round(100 * (1 - (idle_end - idle) / (end - begin)), 1) if end > begin else None
    mem = {s.split(":")[0]: int(s.split()[1]) for s in Path("/proc/meminfo").read_text().splitlines()}
    data["memory"] = [mem["MemTotal"] - mem["MemAvailable"], mem["MemTotal"]]
    disk = shutil.disk_usage("/")
    data["disk"] = [disk.used, disk.total]
    data["engine"] = subprocess.run(["systemctl", "is-active", "docker"], capture_output=True, text=True).stdout.strip()
    data["expiry"] = tls_dates()
    return data


def progress(message):
    print(message, file=sys.stderr, flush=True)


def main(action):
    if os.geteuid() == 0:
        raise RuntimeError("Use the Ubuntu operator account")
    if action == "keepalive":
        directory = Path.home() / ".local/state/totet-homelab"
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (directory / "gui-keepalive.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            while run("ss", "-Hltn", "( sport = :9446 or sport = :9448 or sport = :3001 or sport = :8767 or sport = :9443 or sport = :9445 )") or subprocess.call(
                    ["systemctl", "is-active", "--quiet", "totet-homelab-public.service"]) == 0:
                time.sleep(15)
        return
    if action == "logs":
        print(run("journalctl", "--no-pager", "-o", "short-iso", "-n", "60", "-u", "totet-homelab-core",
                  "-u", "totet-homelab-status", "-u", "totet-homelab-public", "-u", "totet-control-*"))
        return
    if action == "start":
        progress("Khởi động Docker, các stack local và ba native preview…")
        startup_error = None
        try:
            run("bash", str(LAUNCH), "local", timeout=460)
        except RuntimeError as exc:
            startup_error = str(exc)
            progress("Khởi động chưa hoàn tất. Đang đối chiếu từng dịch vụ…")
    elif action == "public":
        progress("Kiểm tra receipt và chạy security gate Cloudflare…")
        current = overview()
        if not current.get("url"):
            if current["public"] != "closed":
                raise RuntimeError("Phiên public chưa đạt kiểm tra: " + current["public"])
            started = int(time.time())
            unit("totet-homelab-public")
            for _ in range(48):
                time.sleep(3)
                current = overview()
                if current.get("url"):
                    break
                try:
                    run("systemctl", "is-active", "totet-homelab-public")
                except RuntimeError as error:
                    log = run("journalctl", "-b", "-u", "totet-homelab-public.service", "--since", f"@{started}",
                              "-n", "60", "--no-pager", "-o", "cat")
                    details = [line for line in log.splitlines() if line and not line.startswith(
                        (" ", "totet-homelab-public.service:", "Starting ", "Started ", "Stopping ", "Stopped "))]
                    reason = details[-1] if details else str(error)
                    if "429" in reason:
                        reason = "Cloudflare giới hạn yêu cầu đăng ký Quick Tunnel (HTTP 429). Hãy thử lại sau."
                    raise RuntimeError("Mở demo thất bại: " + reason) from error
            else:
                raise RuntimeError("Security gate chưa xác nhận URL trong cửa sổ kiểm tra.")
        print(json.dumps(current))
        return
    elif action == "stop":
        progress("Kiểm queue AI và đóng từng dịch vụ Home Lab…")
        for name in PROFILES:
            native(name, "check")
        unit("totet-control-stop")
        for name in reversed(PROFILES):
            native(name, "stop")
    elif action.startswith("restart-") and action[8:] in PROFILES:
        native(action[8:], "restart")
    elif action in ("close-demo", "backup-piano", "backup-dev", "restart-piano", "restart-portainer", "restart-kuma"):
        unit("totet-control-" + action, timeout=2120)
    elif action != "status":
        raise ValueError("Unknown operation")
    progress("Đang đo HTTPS, Kuma, tài nguyên và hạn chứng chỉ…")
    data = overview(reuse=action == "start" and not startup_error)
    if action == "start":
        failed = [key for key, item in data["services"].items() if key != "local" and item["state"] != "up"]
        if data["dashboard"] != "up":
            failed.append("kuma")
        if failed or startup_error:
            data["issue"] = ("Health chưa đạt: " + ", ".join(failed)) if failed else "Khởi động chưa hoàn tất"
            if startup_error:
                data["issue"] += "\n" + startup_error
    if action == "close-demo" and data["public"] != "closed":
        data["issue"] = "Chưa xác nhận đóng demo: " + data["public"]
    if action == "stop" and (data["dashboard"] == "up" or data["public"] != "closed" or
                             any(s["state"] == "up" for s in data["services"].values())):
        data["issue"] = "Còn dịch vụ trả lời sau lệnh tắt. Kiểm tra bảng dịch vụ."
    if action.startswith("restart-"):
        target = action[8:]
        if (data["dashboard"] if target == "kuma" else data["services"][target]["state"]) != "up":
            for _ in range(6):
                time.sleep(3)
                data = overview()
                if (data["dashboard"] if target == "kuma" else data["services"][target]["state"]) == "up":
                    break
            else:
                raise RuntimeError("Dịch vụ đã restart nhưng health chưa đạt: " + target)
    print(json.dumps(data))


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception as exc:
        sys.exit(str(exc))
