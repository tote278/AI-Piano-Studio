"""Native account and isolation checks using disposable Linux data."""
import hashlib
import http.cookiejar
import io
import json
import os
import secrets
import select
import signal
import sys
import tempfile
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio.accounts import Accounts  # noqa: E402
from backend.studio.auth_ops import backup, migrate, restore  # noqa: E402
from tests.phase13_linux import Service, sample_wav, until  # noqa: E402

T = ROOT / "tests"


class Client:
    def __init__(self, service):
        self.service = service
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(self.jar)
        )
        self.user = None
        self.csrf = None

    def ask(self, path, method="GET", data=None, *, status=200, headers=None, token=True):
        if data is not None and not isinstance(data, bytes):
            data = json.dumps(data).encode()
        fields = {"Origin": self.service.url, "X-Studio-Library": "1"}
        if token and self.csrf:
            fields["X-Studio-CSRF"] = self.csrf
        fields.update(headers or {})
        req = urllib.request.Request(self.service.url + path, method=method, data=data, headers=fields)
        try:
            response = self.opener.open(req, timeout=25)
        except HTTPError as error:
            response = error
        with response:
            body = response.read()
            assert response.status == status, (path, method, status, response.status, body[:220])
            assert response.headers.get("Cache-Control") == "no-store"
            return body, response.headers

    def api(self, path, method="GET", data=None, **opts):
        raw, _ = self.ask("/api/" + path, method, data, **opts)
        return json.loads(raw) if raw else None

    def refresh(self):
        status = self.api("account/status", token=False)
        self.user, self.csrf = status["user"], status["csrf"]
        return status

    def login(self, username, password):
        start = time.monotonic()
        _, headers = self.ask("/api/account/login", "POST", {"username": username, "password": password})
        cookie = headers["Set-Cookie"]
        assert "HttpOnly" in cookie and "SameSite=strict" in cookie and "Path=/" in cookie
        assert "Secure" not in cookie and "Max-Age=28800" in cookie
        self.refresh()
        assert self.user["username"] == username
        return 1000 * (time.monotonic() - start)

    def upload(self, tag, data, **opts):
        return self.api("library/import?name=" + tag, "POST", data, **opts)

    def job(self, source, force=False, **opts):
        return self.api("ai/jobs", "POST", {"source": source, "force": force}, **opts)

    def state(self, key):
        return self.api("ai/jobs/" + key)

    def cookie(self):
        return next(c.value for c in self.jar if c.name == "piano_session")


def main(out):
    os.umask(0o077)
    passwd = secrets.token_urlsafe(24)
    other_password = secrets.token_urlsafe(24)
    evidence = {}
    with tempfile.TemporaryDirectory(prefix="phase14-native-") as temp:
        folder = Path(temp)
        primary = folder / "original"
        accounts = Accounts(primary)
        accounts.initialize()
        admin_id = accounts.create("operator", "Operator", passwd, "admin")["id"]
        server = Service(primary)
        server.env.update(PIANO_PROFILE="server-auth", PIANO_AUTH_REGISTER="1", PIANO_AUTH_QUEUE="5")
        second_server = None
        try:
            evidence["startupMs"] = server.start()
            a, b, guest, admin = [Client(server) for _ in range(4)]
            evidence["phase14Url"] = server.url
            assert guest.refresh()["user"] is None
            for path in ("library/songs", "ai/jobs", "sessions"):
                guest.api(path, status=401)
            guest.api("admin/users", status=401)
            guest.api("data/backup", "POST", status=403)
            for name in ("alpha", "beta"):
                guest.api("account/register", "POST", {"username": name, "name": name.title(), "password": passwd}, status=201)
            evidence["loginMs"] = [a.login("alpha",passwd), b.login("beta",passwd), admin.login("operator",passwd)]
            assert admin.user["id"] == admin_id
            assert auth_db_checks(accounts, a, passwd)
            a.api("admin/users", status=403)
            a.api("admin/summary", status=403)
            a.api("admin/jobs", status=403)
            a.api("system", status=403)
            a.api("data/restore", "POST", b"", status=403)
            a.api("data/backup", "POST", status=403)
            a.api("account/preferences", "PATCH", {"values":{"lang":"en"}}, token=False, status=403)
            a.api("account/preferences", "PATCH", {"values":{"lang":"en"}}, headers={"Origin":"http://outside.invalid"}, status=403)
            a.api("account/status", headers={"Host":"outside.invalid"}, token=False, status=403)
            a.api("account/status", headers={"Sec-Fetch-Site":"cross-site"}, token=False, status=403)
            a.api("account/preferences", "PATCH", {"values":{"lang":"en"}}, status=204)
            assert a.refresh()["user"]["preferences"] == {"lang":"en"}
            assert b.refresh()["user"]["preferences"] is None
            evidence["guestCsrfAdmin"] = True

            midi = (T/"phase09-final.mid").read_bytes()
            midi_key = a.upload("Private.mid", midi)["id"]
            assert a.ask("/api/library/assets/"+midi_key, headers={"Range": "bytes=0-3"}, status=206)[0] == b"MThd"
            audio = (T/"phase09-final.mp3").read_bytes()
            audio_key = a.upload("Private.mp3",audio)["id"]
            assert b.api("library/songs")["total"] == 0
            for key in (midi_key,audio_key):
                b.api("library/songs/"+key,status=404)
                b.api("library/songs/"+key,"PATCH",{"title":"Blocked"},status=404)
                b.api("library/songs/"+key,"DELETE",status=404)
                b.ask("/api/library/assets/"+key,headers={"Range":"bytes=0-3"},status=404)
                admin.ask("/api/library/assets/"+key,status=404)
            derivative = (ROOT/"frontend/public/examples/melody.mid").read_bytes()
            a.api("library/arrangements/"+midi_key+"?name=Derived.mid&level=beginner","POST",derivative)
            b.api("library/arrangements/"+midi_key+"?name=Denied.mid&level=beginner","POST",derivative,status=404)
            shared_variant = (ROOT/"frontend/public/examples/chords.mid").read_bytes()
            def save_version(_):
                return a.api("library/arrangements/"+midi_key+"?name=New-version.mid&level=custom","POST",shared_variant)["id"]
            with ThreadPoolExecutor(2) as pool:
                saves = list(pool.map(save_version, (1,2)))
            assert saves[0] == saves[1] == hashlib.sha256(shared_variant).hexdigest()
            evidence["arrangementRace"] = True
            b.job(audio_key,status=404)
            j = a.job(audio_key)["id"]
            accepted = until(lambda: a.state(j),lambda job:job["state"]=="completed")
            evidence["soloAi"] = {name:accepted["summary"][name] for name in ("cpuSeconds","peakBytes","workerSeconds")}
            assert accepted["output"]
            for suffix in ("","/result","/midi"):
                b.ask("/api/ai/jobs/"+j+suffix,status=404)
            for suffix, verb in (("", "DELETE"), ("/result","DELETE"), ("/save","POST"), ("/retry","POST")):
                b.api("ai/jobs/"+j+suffix,verb,status=404)
            assert a.job(audio_key)["cached"]
            assert b.upload("Their-own.mp3",audio)["id"] == audio_key
            other = b.job(audio_key)
            assert other["id"] != j and not other.get("cached")
            until(lambda:b.state(other["id"]),lambda item:item["state"]=="completed")
            evidence["ownerPaths"] = True

            payload = sample_wav(5)
            usage = b.api("account/stats")["storageBytes"]
            b_path = "admin/users/"+b.user["id"]
            admin.api(b_path,"PATCH",{"quota":usage + len(payload) + len(payload)//3})
            def race(number):
                candidate = payload[:-1]+bytes([number])
                try:
                    b.upload(f"Race-{number}.wav",candidate)
                    return "saved"
                except AssertionError as exc:
                    assert "quota_storage" in str(exc), exc
                    return "quota"
            with ThreadPoolExecutor(2) as pool:
                assert sorted(pool.map(race, (1,2))) == ["quota","saved"]
            admin.api(b_path,"PATCH",{"quota":500*1024**2})
            evidence["quotaRace"] = True

            long_source = a.upload("Loop.wav",sample_wav(180))["id"]
            primary_job = a.job(long_source,True)["id"]
            until(lambda:a.state(primary_job),lambda row:row["state"]=="running")
            fd = os.pidfd_open(until(server.worker))
            try:
                signal.pidfd_send_signal(fd, signal.SIGSTOP)
                def submit(_):
                    try:
                        return a.job(long_source,True)["id"]
                    except AssertionError as error:
                        assert "queue_full" in str(error),error
                        return None
                with ThreadPoolExecutor(4) as pool:
                    waiting=[key for key in pool.map(submit,range(5)) if key]
                assert len(waiting)==3
                b_waiting = b.job(audio_key,True)["id"]
                b.job(audio_key,True,status=429)
                stat = admin.api("admin/summary")
                assert (stat["running"],stat["queued"]) == (1,4), stat
                for key in waiting:
                    a.api("ai/jobs/"+key,"DELETE")
                assert admin.api("admin/jobs/"+b.user["id"]+"/"+b_waiting,"DELETE")["state"]=="cancelled"
                a.api("ai/jobs/"+primary_job,"DELETE")
                poller=select.poll()
                poller.register(fd,select.POLLIN)
                assert poller.poll(8000)
            finally:
                try:
                    signal.pidfd_send_signal(fd,signal.SIGCONT)
                except ProcessLookupError:
                    pass
                os.close(fd)
            until(lambda:a.state(primary_job),lambda row:row["state"]=="cancelled")
            evidence["queueLimitsAndCancel"] = stat
            ns_start=time.perf_counter()
            for _ in range(20):
                b.api("account/stats")
            evidence["meanStatsMs"]=(time.perf_counter()-ns_start)*50

            export,_=a.ask("/api/account/export","POST")
            mine=folder/"owner.zip"
            mine.write_bytes(export)
            a.api("library/downloads","POST",{"url":"http://127.0.0.1/private.mid"},status=422)
            a.api("library/import?name=oversize.mid","POST",b"x",status=413,headers={"Content-Length":"220000000"})
            evidence["networkAndUploadPolicy"]=True
            with zipfile.ZipFile(io.BytesIO(export)) as z:
                assert "accounts.sqlite3" not in z.namelist() and z.testzip() is None
                assert z.read("library-media/"+midi_key+".media") == midi
                assert b.user["id"].encode() not in z.read("manifest.json")
            evidence["userExport"] = len(export)

            # Session rotation, expiry, password change, lock and revoke on controlled test accounts.
            old = a.cookie()
            a.login("alpha",passwd)
            assert a.cookie()!=old
            a.ask("/api/library/songs",headers={"Cookie":"piano_session="+old},token=False,status=401)
            with accounts.db() as db:
                db.execute("UPDATE sessions SET expires=? WHERE id=?", (int(time.time())-1,a.user["session_id"]))
            assert a.refresh()["user"] is None
            a.login("alpha",passwd)
            second_a=Client(server)
            second_a.login("alpha",passwd)
            a.api("account/password","POST",{"current":passwd,"replacement":other_password},status=204)
            assert second_a.refresh()["user"] is None
            assert not a.refresh()["user"]
            a.login("alpha",other_password)
            admin.api(b_path,"PATCH",{"locked":True})
            assert b.refresh()["user"] is None
            b.api("account/login","POST",{"username":"beta","password":passwd},status=401)
            admin.api(b_path,"PATCH",{"locked":False})
            b.login("beta",passwd)
            admin.api(b_path,"PATCH",{"revoke":True})
            assert b.refresh()["user"] is None
            evidence["sessionRotationExpiryRevoke"] = True

            server.stop()
            server.start()
            assert a.refresh()["user"]["username"]=="alpha"
            assert a.ask("/api/library/assets/"+midi_key)[0]==midi
            assert a.state(j)["output"]==accepted["output"]
            evidence["restartPersistence"] = True
            server.stop()

            archive=folder/"server.zip"
            backup(accounts,archive)
            restored=folder/"restored"
            tampered=folder/"tampered.zip"
            with zipfile.ZipFile(archive) as original, zipfile.ZipFile(tampered,"w") as changed:
                for label in original.namelist():
                    data=original.read(label)
                    changed.writestr(label,data+b"x" if label=="accounts.sqlite3" else data)
            try:
                restore(tampered,folder/"blocked")
            except Exception as error:
                assert str(error)=="backup_checksum",error
            else:
                raise AssertionError("Altered archive was accepted")
            assert not (folder/"blocked").exists()
            evidence["v5ChecksumReject"]=True
            restore(archive,restored)
            recovered=Accounts(restored)
            assert recovered.current(a.cookie()) is None
            with recovered.db() as db:
                assert db.execute("PRAGMA user_version").fetchone()[0]==5
                assert db.execute("SELECT count(*) FROM users").fetchone()[0]==3
            assert (recovered.owner_dir(a.user["id"])/"library-media"/(midi_key+".media")).read_bytes()==midi
            migration=recovered.create("migrated","Migrated",passwd)
            migrate(recovered,mine,migration["username"])
            assert (recovered.owner_dir(migration["id"])/"library-media"/(midi_key+".media")).read_bytes()==midi
            assert (accounts.owner_dir(a.user["id"])/"library-media"/(midi_key+".media")).read_bytes()==midi
            second_server=Service(restored)
            second_server.env["PIANO_PROFILE"]="server-auth"
            second_server.start()
            m=Client(second_server)
            assert m.refresh()["registration"] is False
            m.login("migrated",passwd)
            assert m.ask("/api/library/assets/"+midi_key)[0]==midi
            evidence["v4MigrationV5Restore"] = True
            for _ in range(6):
                m.api("account/login","POST",{"username":"login-test","password":other_password},status=401,
                      headers={"X-Forwarded-For":"192.0.2.44"})
            m.api("account/login","POST",{"username":"login-test","password":other_password},status=429,
                  headers={"X-Forwarded-For":"192.0.2.45"})
            evidence["rateLimit"] = True
        finally:
            server.stop()
            if second_server:
                second_server.stop()
    out.write_text(json.dumps(evidence,indent=2),"utf-8")


def auth_db_checks(accounts, client, passwd):
    with accounts.db() as db:
        record = db.execute("SELECT password_hash FROM users WHERE id=?",(client.user["id"],)).fetchone()[0]
        secret = db.execute("SELECT token_hash FROM sessions WHERE id=?",(client.user["session_id"],)).fetchone()[0]
        assert passwd not in record and record.startswith("$argon2id$v=19$m=65536,t=3,p=2$")
        assert secret==hashlib.sha256(client.cookie().encode()).hexdigest() and secret!=client.cookie()
        assert db.execute("PRAGMA foreign_key_check").fetchall()==[]
    return True


if __name__=="__main__":
    main(Path(sys.argv[1]))
