"""Inventory the four accepted ciphertext archives and export to an operator-selected Windows USB disk."""
import argparse
import hashlib
import json
import os
import pwd
import re
import shutil
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

TESTS = Path(__file__).resolve().parents[3] / "tests"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory():
    operator = pwd.getpwuid(int(os.environ.get("SUDO_UID", os.getuid()))).pw_dir
    record = json.loads((TESTS / "phase15c2-backup-verified.json").read_text())
    paths = {"portainer": (Path(operator) / ".local/share/ai-piano-studio-phase15c2/portainer-backup/archives"
                           / record["basename"], record["sha256"])}
    log = (TESTS / "phase15c4-enrolled-backup.log").read_text()
    checksum, path = re.search(r"(?m)^([0-9a-f]{64})  (/var/lib/piano-monitoring/backups/kuma-[0-9TZ]+\.tar\.gpg)$", log).groups()
    paths["kuma"] = Path(path), checksum
    records = json.loads((TESTS / "homelab-maintenance-20261202.json").read_text())["backups"]
    for service in ("piano", "dev"):
        item = records[service]
        archive = Path(item["archive"])
        receipt = Path(item["receipt"])
        if (receipt.read_text().strip() != "Restore volume " + item["volume"]
                or Path(str(archive) + ".sha256").read_text().split()[0] != item["sha256"]):
            raise ValueError(f"Receipt or checksum mismatch for {service}")
        paths[service] = archive, item["sha256"]
    for service, (archive, expected) in paths.items():
        if not archive.is_file() or archive.is_symlink() or digest(archive) != expected:
            raise ValueError(f"Archive verification failed for {service}")
    return paths


def usb_mount(letter):
    if not re.fullmatch(r"[A-Za-z]", letter):
        raise ValueError("Select a Windows USB drive letter")
    letter = letter.upper()
    query = (f"$ErrorActionPreference='Stop'; $disk=Get-Partition -DriveLetter {letter} | Get-Disk; "
             "if ($disk.BusType -ne 'USB' -or $disk.IsBoot -or $disk.IsSystem) {exit 2}; $disk.Number")
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", query], check=True, stdout=subprocess.DEVNULL)
    mount = Path("/mnt") / letter.lower()
    info = subprocess.check_output(["findmnt", "-J", "-M", str(mount), "-o", "SOURCE,FSTYPE"], text=True)
    item, = json.loads(info)["filesystems"]
    if item["source"].rstrip("\\/").upper() != letter + ":" or item["fstype"] not in {"9p", "drvfs"}:
        raise ValueError("WSL mount does not match the selected Windows disk")
    return mount


def export(paths, destination):
    folder = Path(tempfile.mkdtemp(prefix=".incomplete-home-lab-", dir=destination))
    manifest = {}
    for group, (source, expected) in paths.items():
        target = folder / source.name
        with source.open("rb") as original, target.open("xb") as output:
            shutil.copyfileobj(original, output)
            output.flush()
            os.fsync(output.fileno())
        if digest(target) != expected:
            raise ValueError(f"Destination checksum mismatch: {group}")
        manifest[group] = {"ciphertext": target.name, "bytes": target.stat().st_size, "sha256": expected}
    (folder / "SHA256SUMS").write_text("".join(f"{v['sha256']}  {v['ciphertext']}\n" for v in manifest.values()))
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=folder, check=True)
    result = destination / ("home-lab-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ"))
    folder.rename(result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usb-drive", metavar="LETTER", help="explicitly selected external disk")
    args = parser.parse_args()
    verified = inventory()
    for name, (archive, checksum) in verified.items():
        print(name, archive, checksum)
    if args.usb_drive:
        print(export(verified, usb_mount(args.usb_drive)))

