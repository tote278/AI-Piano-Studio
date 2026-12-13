import io
import json
import sqlite3
import tempfile
import unittest
import wave
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.studio import ai_runtime as runtime
from backend.studio.app import create_app
from backend.studio.db import initialize
from backend.studio.storage import Store
from backend.studio.transcription import Settings, Transcriptions, fingerprint


class TranscriptionTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / "studio.sqlite3"
        self.client = self.enterContext(
            TestClient(create_app(self.path), base_url="http://localhost", headers={"X-Studio-Library": "1"})
        )

    def sample(self):
        content = io.BytesIO()
        with wave.open(content, "wb") as f:
            f.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
            f.writeframes(bytes(4410))
        return self.client.post("/api/library/import?name=silence.wav", content=content.getvalue()).json()[
            "id"
        ]

    def test_settings_defaults_and_bounds(self):
        self.assertEqual(Settings().onset, 0.5)
        for args in [
            {"frame": 0},
            {"low": 500, "high": 50},
            {"onset": float("nan")},
            {"minimumMs": 1},
            {"high": 9000},
            {"path": "x"},
        ]:
            with self.assertRaises(ValueError):
                Settings(**args)

    def test_fingerprint(self):
        a = fingerprint("a" * 64, Settings())
        for key, s in [("b" * 64, Settings()), ("a" * 64, Settings.model_validate({"frame": 0.4}))]:
            self.assertNotEqual(a, fingerprint(key, s))
        with patch.dict(runtime.SPEC, {"postprocess": "test"}):
            self.assertNotEqual(a, fingerprint("a" * 64, Settings()))

    def test_recovery_settings_cache_and_serialization(self):
        base = Settings()
        source = "e" * 64
        for key, value in {
            "inferOnsets": False,
            "energyTolerance": 3,
            "melodia": False,
            "release": "activation",
        }.items():
            alternate = Settings.model_validate({key: value})
            self.assertEqual(alternate, Settings.model_validate_json(alternate.model_dump_json()))
            self.assertNotEqual(fingerprint(source, base), fingerprint(source, alternate))
        earlier = {"onset": 0.5, "frame": 0.3, "minimumMs": 127.7, "low": None, "high": None}
        self.assertEqual(Settings.model_validate(earlier), base)
        for bad in [{"energyTolerance": 0}, {"release": "unknown"}, {"melodia": 1}, {"inferOnsets": "false"}]:
            with self.assertRaises(ValueError):
                Settings.model_validate(bad)

    def test_manifest_and_missing_or_corrupt_model(self):
        key = self.sample()
        self.assertEqual(runtime.SPEC["provider"], "CPUExecutionProvider")
        self.assertEqual(len(runtime.SPEC["sha256"]), 64)
        temp = self.folder / "model.onnx"
        with patch.object(runtime, "MODEL", temp):
            for bad in [None, b"broken"]:
                if bad:
                    temp.write_bytes(bad)
                self.assertFalse(self.client.get("/api/ai/status").json()["ready"])
                self.assertEqual(self.client.post("/api/ai/jobs", json={"source": key}).status_code, 503)
        self.assertFalse(self.client.get("/api/ai/jobs").json())

    def test_origin_limits_and_local_asset_ids(self):
        for headers in [
            {"host": "example.org"},
            {"origin": "https://example.org"},
            {"sec-fetch-site": "cross-site"},
            {"x-studio-library": "0"},
        ]:
            self.assertEqual(self.client.post("/api/ai/setup", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/api/ai/jobs", content=b"x" * 8193).status_code, 413)
        for obj in [
            {"source": "D:/file.wav"},
            {"source": "0" * 64, "model": "remote"},
            {"source": "0" * 64, "settings": {"low": 2000, "high": 50}},
        ]:
            self.assertEqual(self.client.post("/api/ai/jobs", json=obj).status_code, 422)
        self.assertEqual(self.client.get("/api/ai/jobs/unknown/result").status_code, 404)

    def test_disk_full(self):
        key = self.sample()
        with (
            patch.object(runtime, "ready", return_value=True),
            patch("backend.studio.storage.shutil.disk_usage") as disk,
        ):
            disk.return_value.free = 0
            self.assertEqual(self.client.post("/api/ai/jobs", json={"source": key}).status_code, 507)
        self.assertEqual(self.client.get("/api/ai/jobs").json(), [])
        self.assertEqual(self.client.get("/api/library/assets/" + key).status_code, 200)

    def test_v3_preservation_and_transaction(self):
        source = self.sample()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TABLE ai_jobs")
            db.execute("PRAGMA user_version=3")
            db.execute("INSERT INTO preferences VALUES('lang','vi')")
            db.execute("INSERT INTO catalog_cache VALUES('x',1,'{}')")
            db.execute("CREATE INDEX ai_cache ON preferences(name)")
        with self.assertRaises(sqlite3.OperationalError):
            initialize(self.path)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 3)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='ai_jobs'").fetchone())
            db.execute("DROP INDEX ai_cache")
        initialize(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT value FROM preferences").fetchone()[0], "vi")
            self.assertEqual(db.execute("SELECT payload FROM catalog_cache").fetchone()[0], "{}")
        self.assertEqual(self.client.get("/api/library/songs/" + source).json()["id"], source)

    def test_restart_cleans_interrupted_generation(self):
        source = self.sample()
        key = "4" * 32
        path = self.folder / "transcriptions" / key
        path.mkdir()
        (path / "output.mid").write_bytes(b"incomplete")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT INTO ai_jobs(id,owner,source,title,fingerprint,config,model,created,state) VALUES(?,?,?,?,?,?,?,?,?)",
                (key, "6" * 32, source, "clip", "fp", "{}", json.dumps(runtime.SPEC), 1, "running"),
            )
        jobs = Transcriptions(Store(self.path))
        jobs.start()
        try:
            self.assertEqual(jobs.row(key)["error"], "server_restart")
            self.assertFalse(path.exists())
        finally:
            jobs.close()
