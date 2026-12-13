"""Check the real loopback bridge and a TLS-backed WebSocket fixture."""
import base64
import hashlib
import http.client
import json
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTHORITY = sys.argv[1] + ":10446" if __name__ == "__main__" else ""
ORIGIN = f"https://{AUTHORITY}"
PATH = ROOT / "deploy/homelab/management/Caddyfile.tailnet"
BASE = Path.home() / ".local/share"
CADDY = BASE / "ai-piano-studio-phase15a/tools/caddy"
HOME_LAB = BASE / "ai-piano-studio-phase15c1"


def ask(port, path, host=AUTHORITY, **headers):
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        client.request("GET", path, headers={"Host": host, **headers})
        response = client.getresponse()
        return response.status, response.read()
    finally:
        client.close()


@contextmanager
def proxy(config, ca, port, folder):
    env = {**os.environ, "PIANO_MGMT_AUTHORITY": AUTHORITY, "PIANO_MGMT_CA": str(ca),
           "XDG_DATA_HOME":str(folder/"caddy-data"), "XDG_CONFIG_HOME":str(folder/"caddy-config")}
    with tempfile.TemporaryFile() as log:
        p = subprocess.Popen([str(CADDY), "run", "--config", str(config), "--adapter", "caddyfile"],
                             env=env, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(35):
                if p.poll() is not None:
                    break
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=.2):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise AssertionError("Bridge did not start.")
            if p.poll() is not None:
                log.seek(0)
                raise RuntimeError(log.read().decode())
            yield
        finally:
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=8)


class Probe(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Upgrade", "").lower() == "websocket":
            salt = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
            digest = hashlib.sha1((self.headers["Sec-WebSocket-Key"] + salt).encode()).digest()
            self.send_response(101)
            self.send_header("Connection", "Upgrade")
            self.send_header("Upgrade", "websocket")
            self.send_header("Sec-WebSocket-Accept", base64.b64encode(digest).decode())
            self.end_headers()
            return
        data = json.dumps({"host":self.headers.get("Host"),"origin":self.headers.get("Origin"),
                           "forwarded":self.headers.get("Forwarded"),"xff":self.headers.get("X-Forwarded-For"),
                           "xfh":self.headers.get("X-Forwarded-Host"),"xfp":self.headers.get("X-Forwarded-Proto"),
                           "user":self.headers.get("Tailscale-User-Login")}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="piano-tailnet-test-") as location:
        t = Path(location)
        ca = HOME_LAB / "management-tls/ca.pem"
        with proxy(PATH, ca, 9456, t):
            status, content = ask(9456, "/api/status", Origin=ORIGIN)
            assert status == 200 and json.loads(content)["Version"] == "2.45.4"
            assert ask(9456, "/api/endpoints", Origin=ORIGIN)[0] == 401
            assert ask(9456, "/api/status", host="example.invalid")[0] == 421
            assert ask(9456, "/api/status", Origin="https://example.invalid")[0] == 403
            bind = subprocess.check_output(["ss", "-H", "-ltn", "sport = :9456"], text=True)
            assert len(bind.splitlines()) == 1 and "127.0.0.1:9456" in bind
        with proxy(PATH, HOME_LAB / "piano-tls/ca.pem", 9456, t):
            assert ask(9456,"/api/status")[0] == 502
        mismatch = t/"Caddyfile.san-mismatch"
        mismatch.write_text(PATH.read_text().replace("tls_server_name localhost", "tls_server_name other.invalid"))
        with proxy(mismatch, ca, 9456, t):
            assert ask(9456, "/api/status")[0] == 502
        bundle = t/"mock"
        subprocess.run(["bash","scripts/tls_bundle.sh",str(bundle)], cwd=ROOT, check=True, capture_output=True)
        with HTTPServer(("127.0.0.1", 0), Probe) as backend:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(bundle/"localhost.pem",bundle/"localhost.key")
            backend.socket = tls.wrap_socket(backend.socket, server_side=True)
            handle = threading.Thread(target=backend.serve_forever, daemon=True)
            handle.start()
            stage = t/"Caddyfile"
            stage.write_text(PATH.read_text().replace("127.0.0.1:9446",f"127.0.0.1:{backend.server_port}"))
            try:
                with proxy(stage, bundle/"ca.pem", 9456, t):
                    status, detail = ask(9456, "/", Origin=ORIGIN, **{
                        "X-Forwarded-For":"192.0.2.10", "X-Forwarded-Proto":"http",
                        "X-Forwarded-Host":"example.invalid","Tailscale-User-Login":"spoof",
                        "Forwarded":"host=example.invalid;proto=http"})
                    assert status == 200
                    assert json.loads(detail) == {"host":AUTHORITY,"origin":ORIGIN,
                        "forwarded":None,"xff":None,"xfh":AUTHORITY,"xfp":"https","user":None}
                    assert ask(9456, "/socket", Origin=ORIGIN, Upgrade="websocket", Connection="Upgrade",
                               **{"Sec-WebSocket-Version":"13","Sec-WebSocket-Key":"dGhlIHNhbXBsZSBub25jZQ=="})[0] == 101
            finally:
                backend.shutdown()
                handle.join()
    proof = {"portainerLocalTls":True,"portainerUnauthenticated401":True,"bind":"127.0.0.1:9456",
             "candidateHost":AUTHORITY,"wrongHost421":True,"wrongOrigin403":True,"untrustedUpstream502":True,"wrongUpstreamSAN502":True,
             "forwardedAndIdentityHeadersChecked":True,"fixtureWebsocket101":True,"tailnetServeActivated":False}
    (ROOT/"tests/phase15c2-bridge.json").write_text(json.dumps(proof,indent=2))


if __name__ == "__main__":
    main()
