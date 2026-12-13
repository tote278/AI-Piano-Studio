"""Exercise the Dev ASGI app over its normal Unix socket, on disposable data only."""
import hashlib
import http.client
import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.cookies import SimpleCookie
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path.cwd()))
from backend.studio.accounts import Accounts  # noqa: E402
from backend.studio.auth_app import create_auth_app  # noqa: E402
from backend.studio.auth_ops import backup, restore  # noqa: E402
from backend.studio.tls_boundary import TLSBoundary, prepare_data  # noqa: E402
from backend.studio.tunnel_policy import TUNNEL_COOKIE, TUNNEL_PROFILE  # noqa: E402

ORIGIN = "https://phase16-fixture.trycloudflare.com"


@contextmanager
def server(folder, uds, proof):
    boundary = TLSBoundary(ORIGIN, proof, uds, TUNNEL_PROFILE, folder, "127.0.0.1", 443)
    app = create_auth_app(folder, tls=boundary)
    service = uvicorn.Server(uvicorn.Config(app, uds=str(uds), log_level="error", proxy_headers=False))
    thread = threading.Thread(target=service.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 20
        while not service.started:
            if not thread.is_alive() or time.monotonic() >= deadline:
                raise RuntimeError("Fixture did not reach readiness")
            time.sleep(.05)
        yield
    finally:
        service.should_exit = True
        thread.join(20)
        assert not thread.is_alive()


class Browser:
    def __init__(self, uds, proof):
        self.uds, self.proof, self.cookie, self.csrf = uds, proof, "", ""

    def call(self, method, path, data=None, expected=200, headers=None):
        conn = http.client.HTTPConnection("localhost", timeout=15)
        conn.sock = socket.socket(socket.AF_UNIX)
        conn.sock.connect(str(self.uds))
        try:
            conn.request(method, "/api/" + path, body=data if isinstance(data, bytes) else json.dumps(data) if data is not None else None,
                         headers={"Host": ORIGIN[8:], "Origin": ORIGIN, "X-Piano-Proxy-Key": self.proof,
                                  "X-Studio-Library": "1", **({"X-Studio-CSRF": self.csrf} if self.csrf and method != "GET" else {}),
                                  "Content-Type": "application/json", "Cookie": self.cookie, **(headers or {})})
            response = conn.getresponse()
            raw = response.read()
            assert response.status == expected, (method, path, response.status, raw[:160])
            assert response.getheader("Cache-Control") == "no-store"
            cookie = response.getheader("Set-Cookie")
            if cookie:
                jar = SimpleCookie(cookie)
                assert jar[TUNNEL_COOKIE]["secure"] and jar[TUNNEL_COOKIE]["httponly"]
                self.cookie = TUNNEL_COOKIE + "=" + jar[TUNNEL_COOKIE].value
            return json.loads(raw) if raw and "json" in response.getheader("Content-Type", "") else raw
        finally:
            conn.close()

    def login(self, name, password):
        self.call("POST", "account/login", {"username": name, "password": password, "remember": True})
        status = self.call("GET", "account/status")
        self.csrf = status["csrf"]
        return status["user"]


def verify():
    os.environ["PIANO_AUTH_REGISTER"] = "1"
    os.environ["PIANO_MAX_ACCOUNTS"] = "3"
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        folder = base / "data"
        folder.mkdir(mode=0o700)
        prepare_data(folder, TUNNEL_PROFILE)
        uds, proof = base / "app.sock", secrets.token_hex(32)
        a, b = Browser(uds, proof), Browser(uds, proof)
        password = secrets.token_urlsafe(22)
        with server(folder, uds, proof):
            for client, name in ((a, "fixture_a"), (b, "fixture_b")):
                form = {"username": name, "password": password, "name": name}
                assert client.call("POST", "account/register", form, 201)["role"] == "user"
                user = client.login(name, password)
                assert user["created"] and user["last_login"]
            a.call("POST", "account/register", form, 409)
            for _ in range(3):
                a.call("POST", "account/register", form, 409)
            a.call("POST", "account/register", form, 429)
            with sqlite3.connect(folder / "accounts.sqlite3") as db:
                assert all(r[0].startswith("$argon2id$") for r in db.execute("SELECT password_hash FROM users"))
            assert a.call("GET", "account/stats")["songs"] == 0
            editions = a.call("GET", "library/editions")
            assert len(editions) >= 50
            edition = next(row for row in editions if row.get("arrangement") == "WoO 59")
            raw = a.call("GET", "library/editions/" + edition["id"])
            assert hashlib.sha256(raw).hexdigest() == edition["sha256"]
            assert Browser(uds, proof).call("GET", "library/editions/" + edition["id"], expected=401)
            if "--media" in sys.argv:
                audio = a.call("POST", "library/import?name=fixture.mp3", Path("/sample.mp3").read_bytes(),
                               headers={"Content-Type":"application/octet-stream"})
                job = a.call("POST", "ai/jobs", {"source":audio["id"],"settings":{}})
                for _ in range(300):
                    status = a.call("GET", "ai/jobs/" + job["id"])
                    if status["state"] in {"completed","failed","cancelled"}:
                        break
                    time.sleep(.2)
                assert status["state"] == "completed", status.get("error")
                assert a.call("GET", "ai/jobs/" + job["id"] + "/midi").startswith(b"MThd")
            song = a.call("POST", "library/editions/" + edition["id"])
            assert song["id"] == edition["sha256"] and song["credit"] and song["source"]
            for query in ("view=uploaded", "view=arranged", "view=creator", "difficulty=advanced"):
                expected = int("--media" in sys.argv and query == "view=uploaded")
                assert a.call("GET", "library/songs?" + query)["total"] == expected, query
            b.call("GET", "library/assets/" + song["id"], expected=404, headers={"Range": "bytes=0-15"})
            share = {"song": song["id"], "composer": song["composer"], "rights": True, "license": song["license"],
                     "genre": "Classical", "difficulty": "beginner"}
            key = a.call("POST", "community", share, 201)["id"]
            b.call("GET", f"community/{key}/midi", expected=404)
            subprocess.run([sys.executable, "-m", "backend.studio.community", "approve",
                            "--data", str(folder), "--id", key], check=True)
            assert b.call("GET", "community?difficulty=beginner")["items"][0]["id"] == key
            # Use a tiny fixed quota only on fake owner B, then restore its original allowance.
            registry = Accounts(folder)
            test_user = next(u for u in registry.admin_users() if u["username"] == "fixture_b")
            registry.admin_update(None, test_user["id"], locked=None, quota=1, revoke=False)
            b.call("POST", f"community/{key}/copy", expected=413)
            registry.admin_update(None, test_user["id"], locked=None, quota=test_user["quota"], revoke=False)
            assert hashlib.sha256(b.call("GET", f"community/{key}/midi")).hexdigest() == song["id"]
            b.call("POST", f"community/{key}/star", expected=204)
            b.call("POST", f"community/{key}/report", expected=204)
            assert b.call("POST", f"community/{key}/copy")["id"] == song["id"]
            b.call("DELETE", "community/" + key, expected=404)
            b.call("GET", "admin/users", expected=404)
        with server(folder, uds, proof):
            for username, code in (("capacity_3",201),("capacity_4",429)):
                reply = a.call("POST","account/register",{"username":username,"password":password,"name":username},code)
                if code == 429:
                    assert reply["detail"] == "account_capacity"
            assert b.login("fixture_b", password)["username"] == "fixture_b"
            assert b.call("GET", "account/stats")["songs"] == 1
        archive, restored = base / "fixture.zip", base / "restore"
        backup(Accounts(folder), archive)
        restore(archive, restored, profile=TUNNEL_PROFILE)
        with sqlite3.connect(restored / "accounts.sqlite3") as db:
            assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0
            assert db.execute("SELECT count(*) FROM community_scores").fetchone()[0] == 1
        with server(restored, uds, proof):
            a.login("fixture_a", password)
            b.login("fixture_b", password)
            a.call("DELETE", "community/" + key, expected=204)
            b.call("GET", f"community/{key}/midi", expected=404, headers={"Range": "bytes=0-3"})
            assert b.call("GET", "library/songs/" + song["id"])["id"] == song["id"]
            assert hashlib.sha256(b.call("GET", "library/assets/" + song["id"])).hexdigest() == edition["sha256"]
    print("PASS: register, conflict, throttle, Argon2id, persistent sessions/users, isolated library, Mutopia, "
          "approval, copy, withdraw, cache and Range authorization, backup/restore.")


if __name__ == "__main__":
    verify()
