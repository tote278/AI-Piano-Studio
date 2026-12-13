import hashlib
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from backend.studio.app import create_app
from backend.studio.storage import Store
from tests.test_library import MIDI


class ArrangementLibraryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "studio.sqlite3"
        self.client = self.enterContext(
            TestClient(create_app(self.db), base_url="http://127.0.0.1", headers={"X-Studio-Library": "1"})
        )
        self.base = self.client.post("/api/library/import?name=original.mid", content=MIDI).json()
        self.edited = MIDI.replace(bytes.fromhex("3c"), bytes.fromhex("40"))

    def save(self, data, parent=None, name="draft.mid", level="beginner"):
        return self.client.post(
            "/api/library/arrangements/" + (parent or self.base["id"]),
            params={"name": name, "level": level},
            content=data,
        )

    def test_save_preserves_source_and_recording_provenance(self):
        self.client.post("/api/library/import?name=original.mid&recording=true", content=MIDI)
        r = self.save(self.edited)
        self.assertEqual(r.status_code, 200, r.text)
        item = r.json()
        self.assertEqual(item["id"], hashlib.sha256(self.edited).hexdigest())
        self.assertEqual(item["parentId"], self.base["id"])
        self.assertEqual(item["parentTitle"], "original.mid")
        self.assertEqual(item["parentProvider"], "Recording")
        self.assertEqual(item["level"], "beginner")
        self.assertEqual(item["originalNotes"], 1)
        self.assertFalse(item["recording"])
        self.assertEqual(self.client.get("/api/library/assets/" + self.base["id"]).content, MIDI)
        self.assertEqual(self.client.get("/api/library/assets/" + item["id"]).content, self.edited)
        self.assertEqual(self.client.delete("/api/library/songs/" + self.base["id"]).status_code, 204)
        self.assertEqual(
            self.client.get("/api/library/songs/" + item["id"]).json()["parentId"], self.base["id"]
        )

    def test_repeated_and_concurrent_save_do_not_relabel_an_existing_asset(self):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.save(self.edited), range(2)))
        self.assertTrue(all(r.status_code == 200 for r in results))
        self.assertEqual(results[0].json()["id"], results[1].json()["id"])
        self.assertEqual(self.save(self.edited, name="renamed.mid").json()["title"], "draft.mid")
        self.assertEqual(self.client.get("/api/library/songs").json()["total"], 2)
        third = MIDI.replace(bytes.fromhex("3c"), bytes.fromhex("42"))
        parent2 = self.client.post("/api/library/import?name=other.mid", content=third).json()["id"]
        self.assertEqual(self.save(self.edited, parent=parent2).status_code, 409)
        self.assertEqual(self.save(MIDI, parent=parent2).status_code, 409)
        self.assertNotIn("parentId", self.client.get("/api/library/songs/" + self.base["id"]).json())

    def test_validation_and_local_access(self):
        self.assertEqual(self.save(MIDI).status_code, 409)
        self.assertEqual(self.save(self.edited, parent="0" * 64).status_code, 404)
        self.assertEqual(self.save(b"bad midi").status_code, 422)
        self.assertEqual(self.save(self.edited, name="../x.mid").status_code, 422)
        self.assertEqual(self.save(self.edited, level="unrecognized").status_code, 422)
        blocked = self.client.post(
            "/api/library/arrangements/" + self.base["id"] + "?name=x.mid&level=advanced",
            content=self.edited,
            headers={"Origin": "https://example.org"},
        )
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(self.client.get("/api/library/songs").json()["total"], 1)
        store = Store(self.db)
        self.assertEqual(list(store.temp.glob("*.part")), [])
        with store.db() as db:
            self.assertEqual(db.execute("SELECT id FROM managed_media").fetchone()[0], self.base["id"])
            self.assertEqual(db.execute("SELECT count(*) FROM managed_media").fetchone()[0], 1)

    def test_attribution_and_ai_encoding_survive_deriving_again(self):
        store = Store(self.db)
        part = store.temp / "trusted.mid"
        part.write_bytes(MIDI)
        store.add(
            part,
            "original.mid",
            {
                "asset": "ai:example",
                "provider": "Basic Pitch",
                "audioSource": "a" * 64,
                "model": "basic-pitch",
                "settings": {"onset": 0.7},
                "credit": "Source attribution",
                "license": "CC BY 4.0",
            },
        )
        child = self.save(self.edited).json()
        next_bytes = MIDI.replace(bytes.fromhex("3c"), bytes.fromhex("45"))
        child2 = self.save(next_bytes, parent=child["id"], level="custom").json()
        self.assertEqual(child2["parentId"], child["id"])
        self.assertEqual(child2["rootId"], self.base["id"])
        self.assertEqual(child2["model"], "basic-pitch")
        self.assertEqual(child2["settings"], {"onset": 0.7})
        self.assertEqual(child2["audioSource"], "a" * 64)
        self.assertEqual(child2["credit"], "Source attribution")
        self.assertEqual(child2["license"], "CC BY 4.0")
