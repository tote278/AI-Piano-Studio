"""Interactive local Portainer audit and consistent configuration backup."""
import getpass
import hashlib
import http.client
import json
import os
import secrets
import ssl
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
STATE = Path.home() / ".local/share"
CA = STATE / "ai-piano-studio-phase15c1/management-tls/ca.pem"
REPORT = ROOT / "tests/phase15c2-portainer-audit.json"


class Portainer:
    def __init__(self) -> None:
        self.context = ssl.create_default_context(cafile=str(CA))
        self.jwt = ""

    def call(self, method: str, path: str, fields: dict[str, str] | None = None,
             expected: tuple[int, ...] = (200,)) -> bytes:
        connection = http.client.HTTPSConnection("localhost", 9446, context=self.context, timeout=60)
        headers = {"Origin": "https://localhost:9446"}
        if self.jwt:
            headers["Authorization"] = f"Bearer {self.jwt}"
        data = json.dumps(fields).encode() if fields is not None else None
        if data is not None:
            headers["Content-Type"] = "application/json"
        try:
            connection.request(method, path, body=data, headers=headers)
            response = connection.getresponse()
            contents = response.read()
            if response.status not in expected:
                raise RuntimeError(f"{method} {path} returned HTTP {response.status}")
            return contents
        finally:
            connection.close()


def save_backup(api: Portainer) -> dict[str, str | int]:
    base = STATE / "ai-piano-studio-phase15c2/portainer-backup"
    archives, keys = base / "archives", base / "keys"
    for directory in (base, archives, keys):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if directory.stat().st_mode & 0o077:
            raise RuntimeError("The backup directory and key storage must be private.")
    password = secrets.token_urlsafe(32)
    body = api.call("POST", "/api/backup", {"password":password})
    if len(body)<100 or body.startswith(b"\x1f\x8b"):
        raise RuntimeError("The response did not look like an encrypted Portainer archive.")
    name = "portainer-2.45.4-"+datetime.now(UTC).strftime("%Y%m%d-%H%M%SZ")
    with (keys/(name+".key")).open("x") as key:
        key.write(password+"\n")
    with (archives/(name+".tar.gz")).open("xb") as archive:
        archive.write(body)
    return {"basename":name+".tar.gz","bytes":len(body),"sha256":hashlib.sha256(body).hexdigest(),
            "method":"encrypted online Portainer API"}


def main() -> None:
    if not sys.stdin.isatty():
        raise SystemExit("Use a visible Ubuntu terminal for the interactive Portainer login.")
    os.umask(0o077)
    api = Portainer()
    username = input("Portainer username: ")
    password = getpass.getpass("Portainer password: ")
    api.jwt = str(json.loads(api.call("POST","/api/auth",{"username":username,"password":password}))["jwt"])
    del password
    environments: list[dict[str, Any]] = json.loads(api.call("GET","/api/endpoints"))
    local = next((item for item in environments if item.get("URL") == "unix:///var/run/docker.sock"),None)
    if local is None or local.get("Status") != 1:
        raise RuntimeError("Portainer local Docker environment is missing or down.")
    prefix = f"/api/endpoints/{local['Id']}/docker"
    containers = json.loads(api.call("GET",prefix+"/containers/json?all=true"))
    image_count = len(json.loads(api.call("GET",prefix+"/images/json")))
    network_count = len(json.loads(api.call("GET",prefix+"/networks")))
    volume_count = len(json.loads(api.call("GET",prefix+"/volumes"))["Volumes"])
    studio = next(row for row in containers if "/piano-homelab-app-studio-1" in row["Names"])
    path = prefix+"/containers/"+studio["Id"]
    stats = json.loads(api.call("GET",path+"/stats?stream=false"))
    logs = api.call("GET",path+"/logs?stdout=true&stderr=true&tail=20")
    report: dict[str, Any] = {"authenticated":True,"localEnvironmentUp":True,"containers":len(containers),
        "images":image_count,"networks":network_count,"volumes":volume_count,"stats":bool(stats.get("memory_stats")),
        "studioLogBytes":len(logs),"backup":save_backup(api)}
    REPORT.write_text(json.dumps(report,indent=2),"utf-8")
    fixture = next((row for row in containers if row["State"]=="exited" and
                    row.get("Labels",{}).get("com.docker.compose.project","").startswith("piano-homelab-qa-worker-")
                    and row.get("Labels",{}).get("com.docker.compose.service")=="studio"),None)
    if fixture:
        target = prefix+"/containers/"+fixture["Id"]
        try:
            for action in ("start","stop","restart"):
                api.call("POST",target+"/"+action,expected=(204,))
        finally:
            api.call("POST",target+"/stop",expected=(204,304))
        report["onlyQaLifecycle"] = True
        REPORT.write_text(json.dumps(report,indent=2),"utf-8")
    print("Portainer audit and encrypted backup evidence written.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, KeyError) as error:
        raise SystemExit(str(error)) from None
