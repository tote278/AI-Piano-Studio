"""Build the versioned Linux deployment ZIP from a fresh production frontend build."""

import argparse
import hashlib
import re
import stat
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.1.0-server-preview.3"
TOP = f"AI-Piano-Studio-{VERSION}-linux-amd64"
SOURCES = (
    ".dockerignore", ".env.example", "Dockerfile", "compose.yaml", "compose.proxy.yaml",
    "compose.https.yaml", "package.json", "package-lock.json", "vite.config.ts", "tsconfig.json",
    "deploy/Caddyfile", "deploy/Caddyfile.staging", "deploy/https.env.example",
    "ai/worker.py", "ai/linux_worker.py", "ai/note_creation.py", "ai/piano_post.py",
    "scripts/validate-midi.ts", "scripts/server_model.py", "scripts/bootstrap_linux.sh",
    "scripts/linux_server.sh", "scripts/https_staging.sh", "scripts/compose_server.sh",
    "scripts/auth_admin.sh", "scripts/backup_staging.sh", "scripts/tls_bundle.sh",
    "scripts/server_log.py", "scripts/caddy_staging.sh",
    "models/basic-pitch/LICENSE", "models/basic-pitch/manifest.json",
    "vendor/requirements-linux-cp312-amd64.lock", "vendor/requirements-auth-linux.lock",
    "THIRD_PARTY_NOTICES.txt", "README.md", "SERVER_SETUP.md", "SERVER_OPERATIONS.md", "ADMIN_GUIDE.md",
    "USER_MANAGEMENT.md", "SERVER_READINESS.md", "SECURITY_ARCHITECTURE.md", "DOCKER_DEPLOYMENT.md",
    "HTTPS_DEPLOYMENT.md", "CLOUD_DEPLOYMENT_GUIDE.md", "DEPLOYMENT_SECURITY_CHECKLIST.md",
    "DISASTER_RECOVERY.md", "PHASE15A_DEPLOYMENT_READINESS_HANDOFF.md",
)
PRIVATE_KEY = re.compile(rb"-----BEGIN (?:OPENSSH |RSA |EC |ENCRYPTED )?PRIVATE KEY-----")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing regular package input: {path}")
    data = path.read_bytes()
    if PRIVATE_KEY.search(data) or data.startswith(b"SQLite format 3\x00"):
        raise ValueError(f"Private data in package input: {path}")
    return data


def inputs(build: Path) -> dict[str, bytes]:
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "backend", "frontend"], cwd=ROOT,
    ).decode("utf-8").split("\0")
    backend = {name for name in tracked if name.startswith("backend/") and name.endswith(".py")}
    backend.add("backend/studio/tls_boundary.py")
    frontend = {name for name in tracked if name.startswith("frontend/")}
    allowed_frontend = {"", ".ts", ".tsx", ".css", ".html", ".mid", ".mp3", ".txt", ".json", ".svg"}
    for name in frontend:
        path = Path(name)
        if path.suffix not in allowed_frontend or (
            path.suffix in {".mp3", ".mid"} and
            not name.startswith(("frontend/public/samples/salamander/", "frontend/public/examples/"))
        ):
            raise ValueError(f"Unexpected frontend input: {name}")
    payload = {name: read(ROOT / name) for name in sorted(set(SOURCES) | backend | frontend)}
    public = {name.removeprefix("frontend/public/"): name for name in frontend if name.startswith("frontend/public/")}
    for path in sorted((build / "dist").rglob("*")):
        if path.is_dir():
            continue
        name = path.relative_to(build / "dist").as_posix()
        data = read(path)
        if name in public:
            if data != payload[public[name]]:
                raise ValueError(f"Public build asset differs from source: {name}")
        elif name != "index.html" and not re.fullmatch(r"assets/[A-Za-z0-9_.-]+\.(?:js|css)", name):
            raise ValueError(f"Unexpected build output: {name}")
        payload["dist/" + name] = data
    for name in ("dist/index.html", "dist/samples/salamander/manifest.json"):
        if name not in payload:
            raise ValueError("Build the production frontend before packaging.")
    validator = "backend/studio/generated/validate-midi.js"
    payload[validator] = read(build / validator)
    payload["VERSION"] = (VERSION + "\n").encode()
    return payload


def package(build: Path, archive: Path) -> None:
    payload = inputs(build)
    manifest = "".join(f"{sha(data)}  {name}\n" for name, data in sorted(payload.items()))
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zipped:
        for name, data in sorted({**payload, "checksums.sha256": manifest.encode()}.items()):
            entry = zipfile.ZipInfo(TOP + "/" + name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            mode = 0o755 if name.endswith(".sh") else 0o644
            entry.external_attr = (stat.S_IFREG | mode) << 16
            zipped.writestr(entry, data, zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(archive) as zipped:
        if zipped.testzip() is not None:
            raise ValueError("Deployment ZIP has an invalid CRC.")
        for name, data in payload.items():
            if sha(zipped.read(TOP + "/" + name)) != sha(data):
                raise ValueError(f"Deployment ZIP hash mismatch: {name}")
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    with archive.with_suffix(".zip.sha256").open("x", encoding="ascii", newline="\n") as sidecar:
        sidecar.write(f"{digest}  {archive.name}\n")
    print(f"{len(payload)} entries verified, SHA-256 {digest}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, default=ROOT / "release" / (TOP + ".zip"))
    args = parser.parse_args()
    package(args.build.resolve(), args.out.resolve())


if __name__ == "__main__":
    main()
