"""Diagnostics stays local and reports independent process and logical storage counters."""

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.studio.app import create_app
from backend.studio.storage import Store


class DiagnosticsTests(unittest.TestCase):
    def test_local_report_and_existing_catalog_cleanup(self):
        with tempfile.TemporaryDirectory(prefix="studio diagnostics ") as data:
            path = Path(data) / "studio.sqlite3"
            with TestClient(create_app(database=path), base_url="http://127.0.0.1") as client:
                store = Store(path)
                store.put_cache("filters", {"key": "test"})
                report = client.get("/api/system")
                self.assertEqual(report.status_code, 200)
                data = report.json()
                self.assertEqual(data["sqlite"], {"ok": True, "schema": 4})
                self.assertEqual(data["ai"]["device"], "CPUExecutionProvider")
                self.assertEqual(data["ai"]["queued"], 0)
                self.assertEqual(data["ai"]["workerWorkingSetBytes"], [])
                self.assertGreater(data["backend"]["workingSetBytes"], 0)
                self.assertGreater(data["storage"]["catalogBytes"], 0)
                self.assertNotIn(str(path), report.text)
                self.assertEqual(
                    client.delete("/api/library/cache", headers={"X-Studio-Library": "1"}).status_code, 204
                )
                self.assertEqual(
                    client.get("/api/system").json()["storage"], {"libraryBytes": 0, "catalogBytes": 0}
                )

    def test_rejects_host_origin_and_cross_site(self):
        with tempfile.TemporaryDirectory() as folder:
            with TestClient(
                create_app(database=Path(folder) / "test.db"), base_url="http://localhost"
            ) as client:
                for headers in (
                    {"Host": "outside.example"},
                    {"Origin": "http://outside.example"},
                    {"Sec-Fetch-Site": "cross-site"},
                ):
                    self.assertEqual(client.get("/api/system", headers=headers).status_code, 403)
