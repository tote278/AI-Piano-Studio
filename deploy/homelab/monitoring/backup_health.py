"""Serve only the host probe's current backup result to Kuma."""
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FILENAME = "backup.json"
MAX_AGE = 150
SNAPSHOT = Path("/run/piano-health", FILENAME)


def backup_result(snapshot):
    try:
        if 0 <= time.time() - snapshot.stat().st_mtime <= MAX_AGE:
            result = json.loads(snapshot.read_text())
            status, message = result["status"], result["message"]
            if status in ("up", "down") and len(message) <= 180 and message.isascii() and message.isprintable():
                return (200 if status == "up" else 503), message
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return 503, "Backup health probe data missing or stale"


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(3)
        super().setup()

    def do_GET(self):
        status, message = 404, "Unknown health endpoint"
        if self.path == "/backup":
            status, message = backup_result(SNAPSHOT)
        body = json.dumps({"message": message}).encode()
        self.send_response(status, message)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
