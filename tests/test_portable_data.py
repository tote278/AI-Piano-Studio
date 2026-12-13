"""Exercise real archives and the restore transaction with disposable storage."""

import hashlib
import io
import json
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from backend.studio.app import create_app
from backend.studio.db import initialize
from backend.studio.portable_data import DB, STAGED, apply_restore

ROOT = Path(__file__).resolve().parents[1]
DATA = (ROOT / "tests/phase09-final.mid").read_bytes()
HEADERS = {"X-Studio-Library": "1"}


class DataTests(unittest.TestCase):
    def test_backup_checksums_restore_and_prior_snapshot(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            origin, target = root / "origin", root / "target"
            with TestClient(create_app(origin / DB), base_url="http://127.0.0.1") as client:
                item = client.post("/api/library/import?name=Practice.mid", content=DATA, headers=HEADERS)
                self.assertEqual(item.status_code, 200)
                key = item.json()["id"]
                with closing(sqlite3.connect(origin / DB)) as conn, conn:
                    conn.execute(
                        "INSERT INTO practice_sessions VALUES(?,?,?,?)",
                        ("test", "2026-11-30", key, '{"id":"test"}'),
                    )
                result = client.post("/api/data/backup", json={"lang": "en"}, headers=HEADERS)
                self.assertEqual(
                    result.status_code, 200, result.text[:300] if result.status_code != 200 else ""
                )
                with zipfile.ZipFile(io.BytesIO(result.content)) as z:
                    manifest = json.loads(z.read("manifest.json"))
                    self.assertEqual(manifest["schema"], 4)
                    for path, checksum in manifest["files"].items():
                        self.assertEqual(hashlib.sha256(z.read(path)).hexdigest(), checksum)
            initialize(target / DB)
            with closing(sqlite3.connect(target / DB)) as conn, conn:
                conn.execute("INSERT INTO preferences VALUES('previous','keep')")
            with TestClient(create_app(target / DB), base_url="http://127.0.0.1") as client:
                staged = client.post("/api/data/restore", content=result.content, headers=HEADERS)
                self.assertEqual(staged.status_code, 202, staged.text)
                self.assertEqual(client.get("/api/data/status").json(), {"pending": True, "restored": None})
                self.assertEqual(client.get("/api/library/songs").json()["total"], 0)
                self.assertEqual(
                    client.post("/api/data/restore", content=result.content, headers=HEADERS).status_code, 409
                )
            previous = apply_restore(target)
            self.assertIsNotNone(previous)
            with closing(sqlite3.connect(previous / DB)) as conn:
                self.assertEqual(conn.execute("SELECT value FROM preferences").fetchone(), ("keep",))
            with TestClient(create_app(target / DB), base_url="http://127.0.0.1") as client:
                self.assertEqual(client.get("/api/library/assets/" + key).content, DATA)
                self.assertEqual(client.get("/api/data/status").json()["restored"]["value"], '{"lang":"en"}')
                with closing(sqlite3.connect(target / DB)) as restored:
                    self.assertEqual(restored.execute(
                        "SELECT id,fingerprint,payload FROM practice_sessions"
                    ).fetchone(), ("test", key, '{"id":"test"}'))
            self.assertFalse((target / STAGED).exists())

    def test_rejects_invalid_entries_checksum_and_schema(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            with TestClient(create_app(root / DB), base_url="http://127.0.0.1") as client:
                original = client.post("/api/data/backup", headers=HEADERS).content
                for reason, name in [
                    ("backup_invalid", "../escape"),
                    ("backup_checksum", DB),
                    ("backup_schema", "schema"),
                ]:
                    buffer = io.BytesIO()
                    with (
                        zipfile.ZipFile(io.BytesIO(original)) as source,
                        zipfile.ZipFile(buffer, "w") as target,
                    ):
                        manifest = json.loads(source.read("manifest.json"))
                        if name == "schema":
                            manifest["schema"] = 5
                        elif name != DB:
                            manifest["files"][name] = hashlib.sha256(b"x").hexdigest()
                            target.writestr(name, b"x")
                        payload = source.read(DB) + (b"x" if name == DB else b"")
                        target.writestr(DB, payload)
                        target.writestr("manifest.json", json.dumps(manifest))
                    rejected = client.post("/api/data/restore", content=buffer.getvalue(), headers=HEADERS)
                    self.assertEqual(rejected.status_code, 422)
                    self.assertEqual(rejected.json()["detail"], reason)
                    self.assertFalse((root / STAGED).exists())
                self.assertEqual(client.post("/api/data/backup").status_code, 403)
                self.assertEqual(
                    client.get("/api/data/status", headers={"Origin": "https://outside.example"}).status_code,
                    403,
                )


    def test_busy_ai_blocks_backup_and_restore_submission(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            with TestClient(create_app(root / DB), base_url="http://127.0.0.1") as client:
                backup = client.post("/api/data/backup", headers=HEADERS)
                self.assertEqual(backup.status_code, 200)
                with closing(sqlite3.connect(root / DB)) as conn, conn:
                    conn.execute(
                        """INSERT INTO ai_jobs(id,owner,source,title,fingerprint,config,model,created,state)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                        ("fixture", "busy", "a", "take", "b", "{}", "cpu", 0, "running"),
                    )
                results = [
                    client.post("/api/data/backup", headers=HEADERS),
                    client.post("/api/data/restore", content=backup.content, headers=HEADERS),
                ]
                for response in results:
                    self.assertEqual(response.status_code, 409)
                    self.assertEqual(response.json()["detail"], "backup_busy")
                self.assertFalse((root / STAGED).exists())
