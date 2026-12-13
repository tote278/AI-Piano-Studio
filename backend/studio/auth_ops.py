"""Offline maintenance for the v5 account registry and its owner data."""
import argparse
import getpass
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile
from contextlib import closing
from pathlib import Path

from .accounts import DB_NAME, OWNER_PATTERN, Accounts, account_environment
from .portable_data import DB, permitted, unpack_archive, validate_db
from .provider import LibraryError
from .tls_boundary import TLS_PROFILES, prepare_data
from .transcription import lease
from .tunnel_policy import TUNNEL_PROFILE

LIMIT = 64 * 1024**3
MANIFEST = "manifest.json"


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def allowed(path: str) -> bool:
    if path == DB_NAME:
        return True
    bits = path.split("/", 2)
    return bool(len(bits) == 3 and bits[0] == "owners" and OWNER_PATTERN.fullmatch(bits[1]) and permitted(bits[2]))


def validate(folder: Path, expected: dict[str, str]) -> None:
    path = folder / DB_NAME
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA user_version").fetchone() != (5,) or db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise LibraryError("backup_schema")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise LibraryError("backup_invalid")
        keys = {str(row[0]) for row in db.execute("SELECT id FROM users")}
        if any(not OWNER_PATTERN.fullmatch(key) for key in keys):
            raise LibraryError("backup_invalid")
    for prefix in {name.rsplit("/", 1)[0] for name in expected if name.endswith("/" + DB)}:
        _, owner = prefix.split("/")
        if owner not in keys:
            raise LibraryError("backup_invalid")
        files = {name[len(prefix)+1:]: value for name, value in expected.items() if name.startswith(prefix + "/")}
        validate_db(folder / prefix / DB, files)
    if any(name != DB_NAME and (
        name.split("/")[1] not in keys or f"owners/{name.split('/')[1]}/{DB}" not in expected
    ) for name in expected):
        raise LibraryError("backup_invalid")


def backup(accounts: Accounts, archive: Path) -> None:
    source = accounts.folder
    with tempfile.TemporaryDirectory(dir=source) as temp:
        work = Path(temp)
        with accounts.db() as src, closing(sqlite3.connect(work / DB_NAME)) as dest:
            src.backup(dest)
            # A restored archive always starts with fresh logins.
            with dest:
                dest.execute("DELETE FROM sessions")
                dest.execute("PRAGMA secure_delete=ON")
            dest.execute("VACUUM")
        names: dict[str, Path] = {DB_NAME: work / DB_NAME}
        for user in accounts.admin_users():
            owner = accounts.owner_dir(user["id"])
            if not (owner / DB).is_file():
                continue
            prefix = "owners/" + user["id"]
            mirrored = work / prefix
            mirrored.mkdir(parents=True)
            with closing(sqlite3.connect((owner / DB).as_uri()+"?mode=ro", uri=True)) as src, closing(
                sqlite3.connect(mirrored / DB)
            ) as dest:
                src.backup(dest)
            names[prefix + "/" + DB] = mirrored / DB
            for directory in ("library-media", "transcriptions"):
                for path in (owner / directory).rglob("*"):
                    label = prefix + "/" + path.relative_to(owner).as_posix()
                    if path.is_file() and not path.is_symlink() and allowed(label):
                        target = work / label
                        target.parent.mkdir(parents=True, exist_ok=True)
                        # Offline and on the same filesystem. Avoid a second copy of all media.
                        os.link(path, target)
                        names[label] = target
        if sum(f.stat().st_size for f in names.values()) > LIMIT:
            raise LibraryError("backup_size", 413)
        hashes = {label: sha(file) for label, file in names.items()}
        validate(work, hashes)
        with archive.open("xb") as output, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            for label, file in names.items():
                z.write(file, label)
            z.writestr(MANIFEST, json.dumps({"format": "studio-server", "schema": 5, "files": hashes}))


def restore(archive: Path, target: Path, *, profile: str = "server-auth") -> None:
    if target.exists():
        raise RuntimeError("Choose a new data directory. Keep the original for rollback.")
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        staged = Path(temporary) / "validated"
        staged.mkdir(mode=0o700)
        with zipfile.ZipFile(archive) as z:
            entries = z.infolist()
            size = sum(entry.file_size for entry in entries)
            names = {entry.filename for entry in entries}
            if len(names) != len(entries) or len(entries) > 200000 or size > LIMIT:
                raise LibraryError("backup_invalid")
            if size + 16 * 1024**2 > shutil.disk_usage(staged).free:
                raise LibraryError("disk_full", 507)
            if MANIFEST not in names or z.getinfo(MANIFEST).file_size > 24 * 1024**2:
                raise LibraryError("backup_invalid")
            doc = json.loads(z.read(MANIFEST))
            if not isinstance(doc, dict) or doc.get("format") != "studio-server" or doc.get("schema") != 5:
                raise LibraryError("backup_schema")
            expected = doc.get("files")
            if not isinstance(expected, dict) or set(expected) | {MANIFEST} != names or DB_NAME not in expected:
                raise LibraryError("backup_invalid")
            for name, checksum in expected.items():
                if not allowed(name):
                    raise LibraryError("backup_invalid")
                file = staged / name
                file.parent.mkdir(parents=True, exist_ok=True)
                with z.open(name) as data, file.open("xb") as output:
                    shutil.copyfileobj(data, output, length=1024**2)
                if sha(file) != checksum:
                    raise LibraryError("backup_checksum")
        validate(staged, expected)
        with closing(sqlite3.connect(staged / DB_NAME)) as db, db:
            db.execute("DELETE FROM sessions")
            db.commit()
        # rename() on Linux can replace an empty directory. Reserve our chosen path without overwriting.
        marker = TLS_PROFILES.get(profile)
        if marker:
            (staged / marker).touch()
        target.mkdir(mode=0o700)
        staged.replace(target)


def migrate(accounts: Accounts, archive: Path, username: str) -> None:
    with accounts.db() as db:
        row = db.execute("SELECT id FROM users WHERE username=?", (username.lower(),)).fetchone()
        if row is None:
            raise LibraryError("missing", 404)
    target = accounts.owner_dir(row[0])
    if target.exists():
        raise RuntimeError("Choose an explicitly provisioned account that has never opened Studio data.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        staged = Path(temporary) / "validated"
        staged.mkdir(mode=0o700)
        doc = unpack_archive(archive, staged)
        prefs = json.loads(doc["preferences"]) if doc.get("preferences") else None
        staged.rename(target)
        if isinstance(prefs, dict):
            accounts.set_preferences(row[0], prefs)
    with accounts.db() as db:
        accounts.audit(db, "legacy_import", None, row[0])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("create-admin", "create-demo", "revoke-all-dev", "backup", "restore", "migrate-v4"))
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--owner")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == "restore":
            if not args.archive or not args.target:
                parser.error("restore requires --archive and --target (a new private directory)")
            print("Restore target:", args.target)
            if input("Type RESTORE to continue: ") != "RESTORE":
                raise RuntimeError("Restore cancelled.")
            restore(args.archive.resolve(), args.target.resolve(),
                    profile=os.environ.get("PIANO_PROFILE", "server-auth"))
            print("Restored. Start server-auth with PIANO_STUDIO_DATA set to the new path.")
            return
        path = os.environ.get("PIANO_STUDIO_DATA")
        profile = os.environ.get("PIANO_PROFILE")
        if profile not in {"server-auth", *TLS_PROFILES} or not path:
            parser.error("Set PIANO_PROFILE=server-auth and a separate PIANO_STUDIO_DATA.")
        folder = Path(path).resolve()
        if (folder / DB).exists():
            parser.error("Choose a directory separate from the legacy Studio data.")
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        with lease(folder / ".studio-live.lock") as exclusive:
            if not exclusive:
                raise RuntimeError("Stop this server-auth instance first. Its data lease is active.")
            prepare_data(folder, profile)
            accounts = Accounts(folder, **account_environment())
            accounts.initialize()
            if args.action in {"create-demo", "revoke-all-dev"} and profile != TUNNEL_PROFILE:
                raise RuntimeError("This operation requires the dev tunnel data profile.")
            if args.action == "revoke-all-dev":
                with accounts.db() as db:
                    db.execute("DELETE FROM sessions")
                print("Dev sessions revoked.")
            elif args.action in {"create-admin", "create-demo"}:
                if not sys.stdin.isatty():
                    raise RuntimeError("Create accounts in an interactive terminal.")
                username = input("Username: ")
                name = input("Display name: ")
                password = getpass.getpass("Password: ")
                if password != getpass.getpass("Repeat password: "):
                    raise RuntimeError("Passwords differ.")
                role = "admin" if args.action == "create-admin" else "user"
                user = accounts.create(username, name, password, role)
                print("Created account:", user["username"])
            elif args.action == "backup" and args.archive:
                backup(accounts, args.archive.resolve())
                checksum = sha(args.archive)
                stamp = folder / ".backup-status.tmp"
                stamp.write_text(json.dumps({"completedAt": int(time.time()), "bytes": args.archive.stat().st_size,
                                             "sha256": checksum}), "utf-8")
                stamp.replace(folder / ".backup-status.json")
                print("Backup SHA-256:", checksum)
            elif args.action == "migrate-v4" and args.archive and args.owner:
                print("Migration owner:", args.owner)
                if input("Type MIGRATE to continue: ") != "MIGRATE":
                    raise RuntimeError("Migration cancelled.")
                migrate(accounts, args.archive.resolve(), args.owner)
                print("Imported into the selected account.")
            else:
                parser.error("Provide --archive, and --owner for v4 migration.")
    except LibraryError as error:
        parser.exit(1, error.code + "\n")
    except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile, RuntimeError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
