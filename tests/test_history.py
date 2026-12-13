import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.studio.app import create_app
from backend.studio.db import initialize


def example():
    counts = dict.fromkeys(("total", "perfect", "good", "fair", "miss", "wrong", "combo", "maxCombo", "early", "late", "absMs"), 0)
    return dict(id=str(uuid4()), fingerprint="a"*64, name="Study.mid", started="2026-11-29T12:00:00Z",
                algorithm="timing-1", activity="game", config=dict(mode="falling", hand="both", track=-1,
                split=60, accompaniment=True, reference=False), preset="normal", speed=1, transpose=0,
                range=None, iteration=1, status="aborted", duration=3, elapsed=1, counts=counts, score=0,
                accuracy=None, rank=None, meanAbsMs=None, wait=None, bins=[], weak=[])


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"studio.sqlite3"

    def old(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE preferences(name TEXT PRIMARY KEY,value TEXT NOT NULL)")
            db.execute("INSERT INTO preferences VALUES('layout','my piano')")
            db.execute("PRAGMA user_version=1")

    def test_migrate_and_restart_v1(self):
        self.old()
        for _ in range(2):
            with TestClient(create_app(self.path)) as client:
                self.assertEqual(client.get("/api/sessions").json(), [])
            with closing(sqlite3.connect(self.path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (4,))
                self.assertEqual(db.execute("SELECT value FROM preferences").fetchone(), ("my piano",))

    def test_migration_rolls_back_on_index_conflict(self):
        self.old()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE INDEX practice_date ON preferences(value)")
        with self.assertRaises(sqlite3.OperationalError):
            initialize(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='practice_sessions'").fetchone())
            self.assertEqual(db.execute("SELECT value FROM preferences").fetchone(), ("my piano",))

    def test_crud_and_idempotence(self):
        with TestClient(create_app(self.path)) as client:
            data = example()
            uri = "/api/sessions"
            for _ in range(2):
                self.assertEqual(client.post(uri,json=data).json(), {"id":data["id"]})
            self.assertEqual(client.post(uri,json={**data,"name":"Conflict"}).status_code,409)
            self.assertEqual(len(client.get(uri).json()),1)
            self.assertEqual(client.get(uri,params={"fingerprint":"b"*64}).json(),[])
            self.assertEqual(client.get(uri,params={"offset":1,"limit":1}).json(),[])
            row = uri+"/"+data["id"]
            self.assertEqual(client.get(row).json()["name"],data["name"])
            self.assertEqual(client.delete(row).status_code,204)
            self.assertEqual(client.delete(row).status_code,404)
            self.assertEqual(client.get(row).status_code,404)

    def test_validation_and_unavailable_sqlite(self):
        with TestClient(create_app(self.path)) as client:
            uri = "/api/sessions"
            for patch in [{"speed":0},{"fingerprint":"x"},{"unexpected":True},{"rank":"S"},{"range":[2,1]},{"score":10}]:
                self.assertEqual(client.post(uri,json={**example(),**patch}).status_code,422)
            self.assertEqual(client.post(uri,content=b"x"*65537).status_code,413)
            self.assertEqual(client.get(uri,params={"limit":101}).status_code,422)
            self.path.unlink()
            self.assertEqual(client.get(uri).status_code,503)
            self.assertEqual(client.post(uri,json=example()).status_code,503)
            self.assertFalse(self.path.exists())
