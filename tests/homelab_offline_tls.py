"""Exercise offline signing, dual trust and loopback handshakes without touching live keys or services."""
import os
import socket
import ssl
import sys
import tempfile
from pathlib import Path
from threading import Thread
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy/homelab/scripts"))
import tls_maintenance as tls  # noqa: E402


def handshake(cert, key, trust, host):
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(cert, key)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(5)

        def serve():
            raw, _ = listener.accept()
            with raw, server.wrap_socket(raw, server_side=True) as conn:
                conn.recv(1)

        thread = Thread(target=serve)
        thread.start()
        try:
            assert tls.fingerprint(tls.live(listener.getsockname()[1], host, trust)) == tls.fingerprint(cert.read_bytes())
        finally:
            thread.join(6)
            assert not thread.is_alive()


def main():
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with patch.object(tls, "STATE", root):
            # Disposable QA authority; deployed trust bundles are never modified.
            ca, secret = root / "qa.pem", root / "qa.key"
            tls.openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256", "-nodes",
                        "-keyout", secret, "-out", ca, "-days", "500", "-subj", "/CN=Disposable Loopback QA",
                        "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0", "-addext", "keyUsage=critical,keyCertSign")
            keys = set()
            for name, (_, host, _, trust) in tls.SERVICES.items():
                pair = tls.request_folder(name)
                stem = pair / tls.stem(name)
                cert, key = stem.with_suffix(".pem"), stem.with_suffix(".key")
                tls.openssl("x509", "-req", "-in", stem.with_suffix(".csr"), "-CA", ca, "-CAkey", secret,
                            "-set_serial", "0x" + os.urandom(16).hex(), "-days", "90", "-extfile", pair/"leaf.ext", "-out", cert)
                both = root / "overlap.pem"
                both.write_bytes(trust.read_bytes() + b"\n" + ca.read_bytes())
                pin = tls.fingerprint(cert.read_bytes())
                assert tls.verify_pair(name, pair, both, pin, renewal=True) == pin
                handshake(cert, key, both, host)
                for wrong_trust, wrong_pin in ((trust, pin), (both, "00"*32)):
                    try:
                        tls.verify_pair(name, pair, wrong_trust, wrong_pin, renewal=True)
                    except (ValueError, tls.subprocess.CalledProcessError):
                        pass
                    else:
                        raise AssertionError("Rejected candidate was accepted")
                keys.add(tls.openssl("pkey", "-pubout", "-in", key))
                print(name, "QA chain/SAN/fingerprint and TLS handshake PASS")
            assert len(keys) == len(tls.SERVICES)


if __name__ == "__main__":
    main()

