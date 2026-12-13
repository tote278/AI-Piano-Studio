"""Regression for the private backup-health endpoint's input states."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy/homelab/monitoring"))
from backup_health import MAX_AGE, backup_result  # noqa: E402


def main():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "backup.json"
        assert backup_result(path)[0] == 503
        path.write_text(json.dumps({"status": "down", "message": "No verified encrypted backup"}))
        assert backup_result(path) == (503, "No verified encrypted backup")
        path.write_text(json.dumps({"status": "up", "message": "Verified backups within 7 days"}))
        assert backup_result(path)[0] == 200
        outdated = time.time() - MAX_AGE - 1
        os.utime(path, (outdated, outdated))
        assert backup_result(path)[0] == 503
        path.write_text(json.dumps({"status": "up", "message": "Invalid\r\nheader"}))
        assert backup_result(path)[0] == 503
        path.write_text("{")
        assert backup_result(path)[0] == 503


if __name__ == "__main__":
    main()
