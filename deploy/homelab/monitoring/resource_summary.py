"""Read-only WSL Docker stack totals, worker counts and archive timestamps."""
import datetime
import json
import os
import pwd
import re
import subprocess
from pathlib import Path


def docker(*args):
    return subprocess.check_output(["docker", "--context", "default", *args], text=True)


def memory(value):
    number, unit = re.fullmatch(r"([.0-9]+)([A-Za-z]+)", value.strip()).groups()
    units = {"B": 1, "KiB": 1024, "MiB": 1024**2, "GiB": 1024**3, "TiB": 1024**4,
             "kB": 1000, "KB": 1000, "MB": 1000**2, "GB": 1000**3}
    return float(number) * units[unit] / (1024**2)


def main():
    projects = {}
    for line in docker("ps", "--format", '{{.Names}}|{{.Label "com.docker.compose.project"}}').splitlines():
        name, project = line.split("|", 1)
        projects[name] = project or name
    totals = {}
    for line in docker("stats", "--no-stream", "--format", "{{json .}}").splitlines():
        row = json.loads(line)
        stack = projects.get(row["Name"], row["Name"])
        cpu, ram = totals.get(stack, (0, 0))
        totals[stack] = (cpu + float(row["CPUPerc"].rstrip("%")), ram + memory(row["MemUsage"].split("/")[0]))
    for project, (cpu, ram) in sorted(totals.items()):
        print(f"{project}: CPU {cpu:.2f}% | {ram:.1f} MiB")
    for studio in ("piano-homelab-app-studio-1", "piano-studio-dev-studio-dev-1"):
        if studio in projects:
            commands = docker("top", studio, "-eo", "pid,args")
            print(f"{studio}: active AI workers = {sum('/ai/linux_worker.py ' in line for line in commands.splitlines())}")
    operator = Path(pwd.getpwnam(os.environ.get("SUDO_USER") or "root").pw_dir)
    homes = operator / ".local/share"
    for path, pattern in (
        (Path("/var/lib/piano-monitoring/backups"), "*.tar.gpg"),
        (Path("/var/lib/piano-home-backups/piano"), "*.zip.gpg"),
        (Path("/var/lib/piano-home-backups/dev"), "*.zip.gpg"),
        (homes / "ai-piano-studio-phase15c2/portainer-backup/archives", "*.tar.gz"),
    ):
        newest = max((f.stat().st_mtime for f in path.glob(pattern) if f.is_file()), default=None)
        stamp = datetime.datetime.fromtimestamp(newest, datetime.timezone.utc).isoformat() if newest else "no archive"
        print(f"{path}: {stamp}")


if __name__ == "__main__":
    main()
