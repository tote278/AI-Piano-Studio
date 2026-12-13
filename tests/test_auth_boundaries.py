"""Small policy checks shared by the native acceptance and Windows source gates."""
import tempfile
import unittest
from pathlib import Path

from starlette.requests import Request

from backend.studio.accounts import csrf, digest
from backend.studio.auth_app import AuthBoundary
from backend.studio.auth_ops import allowed
from backend.studio.provider import LibraryError
from backend.studio.storage import Store


class AuthPolicyTests(unittest.TestCase):
    def test_scoped_secrets_and_archive_paths(self):
        token = "x" * 43
        self.assertNotEqual(csrf(token), digest(token))
        self.assertEqual(len(csrf(token)), 64)
        owner = "a" * 32
        media = "b" * 64 + ".media"
        self.assertTrue(allowed(f"owners/{owner}/library-media/{media}"))
        for name in ("owners/../accounts.sqlite3", f"owners/{owner}/../../accounts.sqlite3",
                     f"owners/{owner}/library-media/other.txt"):
            self.assertFalse(allowed(name))

    def test_origin_and_mutation_header(self):
        base = "http://127.0.0.1:8767"
        headers = [(b"host", b"127.0.0.1:8767"), (b"origin", base.encode()),
                   (b"x-studio-library", b"1")]
        scope = {"type":"http", "scheme":"http", "path":"/api/account/login", "method":"POST",
                 "headers":headers, "server":("127.0.0.1",8767)}
        AuthBoundary.check_origin(Request(scope))
        for invalid in (headers[:2], headers[:1] + headers[2:],
                        headers + [(b"sec-fetch-site", b"cross-site")],
                        headers + [(b"origin", base.encode())]):
            with self.assertRaises(LibraryError):
                AuthBoundary.check_origin(Request({**scope, "headers":invalid}))

    def test_reservation_released_when_write_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "studio.sqlite3", lambda: 100)
            store.temp.mkdir()
            with self.assertRaisesRegex(RuntimeError, "test write"):
                with store.claim(75):
                    with self.assertRaisesRegex(LibraryError, "quota_storage"):
                        with store.claim(26):
                            self.fail("Reservation exceeded quota")
                    raise RuntimeError("test write")
            with store.claim(100):
                self.assertEqual(store.claimed, 100)
            self.assertEqual(store.claimed, 0)
