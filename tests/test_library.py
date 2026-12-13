import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.studio import downloads, provider
from backend.studio.app import create_app
from backend.studio.db import initialize
from backend.studio.storage import Store
from tests.library_fixture import ASSET, HTML, RDF

MIDI = bytes.fromhex("4d546864000000060000000101e04d54726b0000000d00903c648360803c0000ff2f00")


class LibraryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "studio.sqlite3"
        self.client = self.enterContext(
            TestClient(create_app(self.path), base_url="http://127.0.0.1", headers={"X-Studio-Library": "1"})
        )

    def test_import_deduplicate_play_and_delete(self):
        url = "/api/library/import?name=Etude.mid"
        r = self.client.post(url, content=MIDI)
        self.assertEqual(r.status_code, 200, r.text)
        song = r.json()
        self.assertEqual(song["notes"], 1)
        self.assertEqual(self.client.post(url, content=MIDI).json()["id"], song["id"])
        key = song["id"]
        self.assertEqual(self.client.get("/api/library/assets/" + key).content, MIDI)
        self.assertEqual(
            self.client.patch(
                "/api/library/songs/" + key, json={"favorite": True, "title": "Étude"}
            ).status_code,
            200,
        )
        self.assertEqual(self.client.post("/api/library/songs/" + key + "/play").status_code, 200)
        self.assertEqual(self.client.get("/api/library/songs?q=etude&view=recent").json()["total"], 1)
        self.assertEqual(self.client.delete("/api/library/songs/" + key).status_code, 204)
        self.assertEqual(self.client.get("/api/library/assets/" + key).status_code, 404)

    def test_hub_counts_with_empty_search(self):
        self.client.post("/api/library/import?name=Score.mid&creator=true&difficulty=advanced", content=MIDI).raise_for_status()
        for query, total in (("view=creator", 1), ("view=uploaded", 0), ("view=arranged", 0),
                             ("difficulty=advanced", 1), ("difficulty=beginner", 0)):
            with self.subTest(query=query):
                listing = self.client.get("/api/library/songs?" + query)
                listing.raise_for_status()
                self.assertEqual(listing.json()["total"], total)
                self.assertEqual(len(listing.json()["items"]), total)

    def test_schema_and_bad_input(self):
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("pragma user_version").fetchone(), (4,))
        self.assertEqual(
            self.client.post("/api/library/import?name=x.mid", content=MIDI[:-2]).status_code, 422
        )
        self.assertEqual(self.client.get("/api/library/songs").json()["total"], 0)

    def test_migrate_actual_v2_and_rollback(self):
        path = self.path.with_name("old.sqlite3")
        row_id = str(uuid4())
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE preferences(name TEXT PRIMARY KEY,value TEXT NOT NULL)")
            db.execute("INSERT INTO preferences VALUES('lang','vi')")
            db.execute(
                "CREATE TABLE practice_sessions(id TEXT PRIMARY KEY,started TEXT,fingerprint TEXT,payload TEXT)"
            )
            db.execute("INSERT INTO practice_sessions VALUES(?,?,?,?)", (row_id, "date", "hash", "original"))
            db.execute("CREATE TABLE catalog_cache(dummy TEXT)")
            db.execute("PRAGMA user_version=2")
        with self.assertRaises(sqlite3.OperationalError):
            initialize(path)
        with closing(sqlite3.connect(path)) as db, db:
            self.assertEqual(db.execute("pragma user_version").fetchone(), (2,))
            self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='library_songs'").fetchone())
            db.execute("DROP TABLE catalog_cache")
        initialize(path)
        initialize(path)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("pragma user_version").fetchone(), (4,))
            self.assertEqual(db.execute("SELECT value FROM preferences").fetchone(), ("vi",))
            self.assertEqual(
                db.execute("SELECT id,payload FROM practice_sessions").fetchone(), (row_id, "original")
            )

    def test_input_limits_origin_and_file_ownership(self):
        for name, body in [("folder/name.mid", MIDI), ("x.mp3", MIDI), ("x.wav", MIDI), ("x.mid", b"html")]:
            self.assertEqual(
                self.client.post("/api/library/import", params={"name": name}, content=body).status_code, 422
            )
        self.assertEqual(
            self.client.post(
                "/api/library/import?name=x.mid",
                content=b"X",
                headers={"Content-Length": str(9 * 1024 * 1024)},
            ).status_code,
            413,
        )
        for headers in [
            {"Origin": "https://outside.example"},
            {"Host": "outside.example"},
            {"X-Studio-Library": ""},
        ]:
            self.assertEqual(self.client.delete("/api/library/cache", headers=headers).status_code, 403)
        store = Store(self.path)
        keep = store.media / "personal.txt"
        keep.write_text("keep", "utf-8")
        orphan = store.media / ("1" * 64 + ".media")
        unknown = store.media / ("2" * 64 + ".media")
        unknown.write_bytes(b"belongs to user")
        with store.db() as db:
            db.execute("INSERT INTO managed_media VALUES(?)", (orphan.stem,))
        orphan.write_bytes(MIDI)
        store.setup()
        self.assertTrue(keep.exists())
        self.assertFalse(orphan.exists())
        self.assertTrue(unknown.exists())
        with patch("backend.studio.storage.os.replace", side_effect=OSError("disk")):
            self.assertEqual(
                self.client.post("/api/library/import?name=x.mid", content=MIDI).status_code, 507
            )
        self.assertEqual(self.client.get("/api/library/songs").json()["total"], 0)
        self.assertFalse(list(store.temp.iterdir()))

    def test_provider_cache_license_and_pages(self):
        m = provider.Mutopia()
        with patch.object(provider, "read_page", return_value=HTML.encode()) as read:
            data = self.client.get("/api/library/search?q=study&page=1").json()
            self.assertFalse(data["next"])
            self.assertEqual(data["items"][0]["asset"], ASSET)
            self.assertIn("startat=10", read.call_args.args[0])
            self.assertEqual(self.client.get("/api/library/search?q=study&page=1").json()["status"], "cached")
            self.assertEqual(read.call_count, 1)
        with patch.object(provider, "read_page", side_effect=provider.LibraryError("timeout", 504)):
            self.assertEqual(
                self.client.get("/api/library/search?q=study&page=1&refresh=true").json()["status"],
                "offline_cache",
            )
            self.assertEqual(self.client.get("/api/library/search?q=uncached").status_code, 504)
        with patch.object(provider, "read_page", return_value=RDF.replace(b"Public Domain", b"Unknown")):
            with self.assertRaises(provider.LibraryError):
                m.metadata(ASSET)
        self.client.post("/api/library/import?name=piece.mid", content=MIDI)
        self.client.delete("/api/library/cache")
        self.assertEqual(self.client.get("/api/library/providers").json()["cachePages"], 0)
        self.assertEqual(self.client.get("/api/library/songs").json()["total"], 1)

    def test_allowlist_dns_and_redirect_policy(self):
        for url in [
            "file:///music.mid",
            "https://example.com/piece.mid",
            "https://localhost/demo.mid",
            provider.BASE + "/index.html",
        ]:
            with self.assertRaises(provider.LibraryError):
                provider.asset_url(url)
        self.assertTrue(
            all(not provider.public(ip) for ip in ("127.0.0.1", "10.0.0.1", "169.254.0.1", "::1", "ff00::1"))
        )
        with (
            patch.object(provider.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]),
            patch.object(provider.socket, "create_connection") as connect,
        ):
            with self.assertRaises(provider.LibraryError), provider.remote(ASSET):
                self.fail("no connection permitted")
            connect.assert_not_called()
        for status in (403, 404, 429, 500, 302):
            from unittest.mock import MagicMock

            raw = MagicMock()
            tls = MagicMock()
            tls.__enter__.return_value = tls
            tls.getpeername.return_value = ("8.8.8.8", 443)
            ctx = MagicMock()
            ctx.wrap_socket.return_value = tls
            response = MagicMock(status=status)
            response.getheader.return_value = "https://127.0.0.1/"
            with (
                patch.object(provider.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("8.8.8.8", 443))]),
                patch.object(provider.socket, "create_connection", return_value=raw) as connect,
                patch.object(provider.ssl, "create_default_context", return_value=ctx),
                patch.object(provider.http.client, "HTTPSConnection") as https,
            ):
                https.return_value.getresponse.return_value = response
                with self.assertRaises(provider.LibraryError) as error, provider.remote(ASSET):
                    self.fail("invalid upstream status")
                self.assertEqual(connect.call_count, 1)
                self.assertEqual(
                    error.exception.code, "unsupported_url" if status == 302 else "provider_" + str(status)
                )

    def test_cancel_retry_duplicate_and_truncated_download(self):
        release = threading.Event()

        class Stream:
            def __init__(self, short=False):
                self.sent = False
                self.short = short

            def read1(self, _):
                release.wait(3)
                if self.sent:
                    return b""
                self.sent = True
                return MIDI[:-1] if self.short else MIDI

            def getheader(self, _):
                return str(len(MIDI))

        @contextmanager
        def stream(_):
            yield Stream()

        def terminal(key):
            for _ in range(150):
                state = self.client.get("/api/library/downloads/" + key).json()
                if state["state"] in ("failed", "completed", "cancelled"):
                    return state
                time.sleep(0.02)
            self.fail("download stalled")

        url = "/api/library/downloads"
        with patch.object(provider, "read_page", return_value=RDF), patch.object(downloads, "remote", stream):
            first = self.client.post(url, json={"url": ASSET}).json()["id"]
            self.assertEqual(self.client.post(url, json={"url": ASSET}).json()["id"], first)
            self.assertEqual(self.client.delete(url + "/" + first).json()["state"], "cancelled")
            release.set()
            second = self.client.post(url, json={"url": ASSET}).json()["id"]
            row = terminal(second)
            self.assertEqual(row["state"], "completed", row)
            self.assertEqual(row["total"], row["received"])

        @contextmanager
        def truncated(_):
            yield Stream(True)

        with (
            patch.object(provider, "read_page", return_value=RDF),
            patch.object(downloads, "remote", truncated),
        ):
            job = terminal(self.client.post(url, json={"url": ASSET}).json()["id"])
            self.assertEqual(job["error"], "incomplete")
        self.assertEqual(self.client.get("/api/library/songs").json()["total"], 1)

    def test_oversize_json_and_missing_media(self):
        self.assertEqual(self.client.post("/api/library/downloads", content=b" " * 8193).status_code, 413)
        row = self.client.post("/api/library/import?name=test.mid", content=MIDI).json()
        Store(self.path).file(row["id"]).unlink()
        self.assertFalse(self.client.get("/api/library/songs/" + row["id"]).json()["available"])
        self.assertEqual(self.client.get("/api/library/assets/" + row["id"]).status_code, 404)
        self.assertTrue(
            self.client.post("/api/library/import?name=again.mid", content=MIDI).json()["available"]
        )

    def test_cached_unicode_and_distinct_arrangements(self):
        store = Store(self.path)
        store.put_cache("page", {"items": [dict(id="2", title="Étude Đàn", asset=None)]})
        r = self.client.get("/api/library/search?q=ETUDE%20DAN&offline=true")
        self.assertEqual(r.json()["items"][0]["id"], "2")
        for data in (MIDI, MIDI.replace(bytes.fromhex("3c64"), bytes.fromhex("4064"))):
            self.assertEqual(
                self.client.post("/api/library/import?name=same.mid", content=data).status_code, 200
            )
        self.assertEqual(self.client.get("/api/library/songs?q=same").json()["total"], 2)
