"""Exercise the production TLS probe against generated loopback certificates."""
import datetime as dt
import json
import ssl
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization as pem
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deploy/homelab/monitoring"))
from probe import local_http  # noqa: E402


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"status":"ok"}')

    def log_message(self, *args):
        pass


def issue(folder, name, days, signer=None):
    now = dt.datetime.now(dt.timezone.utc)
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(signer[0].subject if signer else subject)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now-dt.timedelta(days=3)).not_valid_after(now+dt.timedelta(days=days))
            .add_extension(x509.BasicConstraints(ca=not signer, path_length=None), critical=True)
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
            .sign(signer[1] if signer else key, hashes.SHA256()))
    cp, kp = folder / (name + ".pem"), folder / (name + ".key")
    cp.write_bytes(cert.public_bytes(pem.Encoding.PEM))
    kp.write_bytes(key.private_bytes(pem.Encoding.PEM, pem.PrivateFormat.PKCS8, pem.NoEncryption()))
    return cert, key, cp, kp


def main():
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        ca = issue(folder, "test-ca", 40)
        other = issue(folder, "other-ca", 40)
        for label, days, trust, sni, expected in (
            ("valid", 30, ca, "localhost", None), ("wrongCA", 30, other, "localhost", 20),
            ("wrongSAN", 30, ca, "other.example", 62), ("expired", -1, ca, "localhost", 10),
        ):
            _, _, cp, kp = issue(folder, "localhost", days, ca)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cp, kp)
            with ThreadingHTTPServer(("127.0.0.1", 0), Health) as http:
                http.socket = ctx.wrap_socket(http.socket, server_side=True)
                thread = threading.Thread(target=http.serve_forever)
                thread.start()
                try:
                    data, remaining = local_http(http.server_port, "/api/health", trust[2], sni)
                    assert expected is None and data["status"] == "ok" and remaining >= 28
                    result[label] = "verified"
                except ssl.SSLCertVerificationError as exc:
                    assert exc.verify_code == expected, (label, exc.verify_code)
                    result[label] = exc.verify_message
                finally:
                    http.shutdown()
                    thread.join()
    (ROOT / "tests/phase15c4-tls.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
