import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

from backend.studio.app import create_app


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.db = self.root / "data" / "studio.sqlite3"

    def test_restart_preserves_data(self) -> None:
        for run in range(2):
            with TestClient(create_app(self.db, self.root / "missing")) as client:
                self.assertEqual(client.get("/api/health").json(), {"status": "ok"})
                with closing(sqlite3.connect(self.db)) as conn, conn:
                    if run == 0:
                        conn.execute("INSERT INTO preferences VALUES ('language', 'vi')")
                    else:
                        self.assertEqual(conn.execute("SELECT value FROM preferences").fetchone(), ("vi",))

    def test_health_checks_real_database(self) -> None:
        with TestClient(create_app(self.db)) as client:
            self.db.unlink()
            self.assertEqual(client.get("/api/health").status_code, 503)
            self.assertFalse(self.db.exists())

    def test_static_entry_and_unknown_api(self) -> None:
        (self.root / "index.html").write_text("studio", encoding="utf-8")
        with TestClient(create_app(self.db, self.root)) as client:
            self.assertEqual(client.get("/").text, "studio")
            self.assertEqual(client.get("/api/missing").status_code, 404)
