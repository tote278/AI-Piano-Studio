"""Inventory live Home Lab TLS and stage renewal under the existing private CAs."""
import argparse
import fcntl
import hashlib
import http.client
import json
import os
import re
import socket
import ssl
import stat
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[3]
BASE = Path.home() / ".local/share"
HOME_LAB = BASE / "ai-piano-studio-phase15c1"
TRUST = ROOT / ".release-build"
PREVIEW = urlsplit(json.loads((ROOT / "tests/phase15b-lan-tls.json").read_text())["candidateUrl"])
SERVICES = {
    "portainer": (9446, "localhost", HOME_LAB / "management-tls", TRUST / "phase15c1-trust/management.pem"),
    "piano": (9448, "localhost", HOME_LAB / "piano-tls", TRUST / "phase15c1-trust/piano.pem"),
    "staging": (9443, "localhost", BASE / "ai-piano-studio-phase15a/tls", TRUST / "phase15a-trust/ca.pem"),
    "preview": (9445, PREVIEW.hostname, BASE / "ai-piano-studio-phase15b/tls-lan", TRUST / "phase15b-trust/ca-lan.pem"),
}


def openssl(*args, data=None):
    return subprocess.run(["openssl", *map(str, args)], input=data, capture_output=True, check=True).stdout


def describe(pem):
    return openssl("x509", "-noout", "-dates", "-issuer", "-serial", "-fingerprint", "-sha256", "-ext",
                   "subjectAltName", data=pem).decode().strip()


def live(port, host, ca):
    context = ssl.create_default_context(cafile=str(ca))
    with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
        with context.wrap_socket(raw, server_hostname=host) as conn:
            return ssl.DER_cert_to_PEM_cert(conn.getpeercert(binary_form=True)).encode("ascii")


def private(path, directory=False):
    info = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise RuntimeError(f"Invalid ownership, type or permissions: {path}")


def stage(name, folder, old, host, ca_end, destination):
    private(folder, directory=True)
    private(folder / "ca.key")
    days = min(90, (ca_end - datetime.now(UTC) - timedelta(days=2)).days)
    if days <= 14:
        raise RuntimeError("Existing CA cannot support a new leaf beyond the alert threshold")
    leaf = "private" if name == "preview" else "localhost"
    identity = f"IP:{host}" if name == "preview" else f"DNS:{host}"
    subject = "/CN=AI Piano Studio Private" if name == "preview" else "/CN=localhost"
    target = destination / name
    target.mkdir(mode=0o700)
    key, cert = target / f"{leaf}.key", target / f"{leaf}.pem"
    extensions = target / "leaf.ext"
    extensions.write_text(f"subjectAltName={identity}\nbasicConstraints=critical,CA:FALSE\n"
                          "keyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n")
    openssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", key)
    csr = openssl("req", "-new", "-key", key, "-subj", subject)
    # Use a random positive serial without altering the active CA directory.
    serial = "0x" + os.urandom(18).hex()
    openssl("x509", "-req", "-sha256", "-days", days, "-set_serial", serial,
            "-CA", folder / "ca.pem", "-CAkey", folder / "ca.key", "-extfile", extensions, "-out", cert, data=csr)
    verify = "-verify_ip" if name == "preview" else "-verify_hostname"
    openssl("verify", "-purpose", "sslserver", "-CAfile", folder / "ca.pem", verify, host, cert)
    if openssl("x509", "-pubkey", "-noout", "-in", cert) != openssl("pkey", "-pubout", "-in", key):
        raise RuntimeError("Staged certificate and key do not match")
    for path in (target, key, cert):
        private(path, directory=path == target)
    (target / "current-leaf.sha256").write_text(hashlib.sha256(old).hexdigest() + "\n")
    return {"directory": str(target), "days": days, "certificate": describe(cert.read_bytes()),
            "fileMode": "0600", "directoryMode": "0700", "chainAndKeyVerified": True}


STATE = BASE / "piano-homelab-tls-maintenance"


def fingerprint(pem):
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem.decode("ascii"))).hexdigest()


def date_field(pem, option):
    value = openssl("x509", "-noout", option, data=pem).decode().strip().split("=", 1)[1]
    return datetime.fromtimestamp(ssl.cert_time_to_seconds(value), UTC)


def issuer_for(leaf, trust):
    # Test each anchor separately during overlap, including roots with identical subject names.
    for anchor in re.findall(rb"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", trust.read_bytes(), re.S):
        with tempfile.NamedTemporaryFile() as one:
            one.write(anchor + b"\n")
            one.flush()
            try:
                openssl("verify", "-no-CApath", "-no-CAstore", "-CAfile", one.name, data=leaf)
            except subprocess.CalledProcessError:
                continue
            return anchor
    raise ValueError("No matching issuer in the service trust bundle")


def stem(name):
    return "private" if name == "preview" else "localhost"


def request_folder(name):
    STATE.mkdir(mode=0o700, exist_ok=True)
    private(STATE, directory=True)
    target = Path(tempfile.mkdtemp(prefix=f"csr-{name}-", dir=STATE))
    host = SERVICES[name][1]
    san = ("IP:" if name == "preview" else "DNS:") + host
    prefix = target / stem(name)
    openssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256", "-out", prefix.with_suffix(".key"))
    openssl("req", "-new", "-key", prefix.with_suffix(".key"), "-subj", f"/CN={host}",
            "-addext", "subjectAltName=" + san, "-out", prefix.with_suffix(".csr"))
    (target / "leaf.ext").write_text(f"subjectAltName={san}\nbasicConstraints=critical,CA:FALSE\n"
                                     "extendedKeyUsage=serverAuth\nkeyUsage=critical,digitalSignature\n")
    openssl("req", "-verify", "-noout", "-in", prefix.with_suffix(".csr"))
    return target


def verify_pair(name, pair, ca, pin, *, renewal):
    private(pair, directory=True)
    cert, key = (pair / (stem(name) + ext) for ext in (".pem", ".key"))
    private(key)
    if cert.is_symlink() or not cert.is_file():
        raise ValueError("Missing certificate or invalid file type")
    host = SERVICES[name][1]
    pem = cert.read_bytes()
    if fingerprint(pem) != pin.lower().replace(":", ""):
        raise ValueError("Certificate SHA-256 does not match the approved fingerprint")
    openssl("verify", "-no-CApath", "-no-CAstore", "-CAfile", ca, "-purpose", "sslserver",
            "-verify_ip" if name == "preview" else "-verify_hostname", host, cert)
    sans = openssl("x509", "-in", cert, "-noout", "-ext", "subjectAltName").decode().splitlines()[1:]
    if [s.strip() for s in sans] != [("IP Address:" if name == "preview" else "DNS:") + host]:
        raise ValueError("Expected exactly the approved SAN")
    if openssl("x509", "-pubkey", "-noout", "-in", cert) != openssl("pkey", "-pubout", "-in", key):
        raise ValueError("Leaf/key mismatch")
    issuer = issuer_for(pem, ca)
    if renewal:
        end = date_field(pem, "-enddate")
        if (end - date_field(pem, "-startdate") > timedelta(days=90)
                or end <= datetime.now(UTC) + timedelta(days=14) or end > date_field(issuer, "-enddate")):
            raise ValueError("Candidate lifetime exceeds policy or falls within the warning window")
        for extension, required in (("basicConstraints", "CA:FALSE"), ("extendedKeyUsage", "TLS Web Server Authentication")):
            if required not in openssl("x509", "-in", cert, "-noout", "-ext", extension).decode():
                raise ValueError(f"Missing {required}")
    return fingerprint(pem)


def service_action(name, action):
    if name in {"portainer", "piano"}:
        files = ["deploy/homelab/management/compose.yaml"] if name == "portainer" else [
            "compose.yaml", "compose.https.yaml", "deploy/homelab/piano/compose.override.yaml"]
        envfile = HOME_LAB / ("management.env" if name == "portainer" else "piano.env")
        unit = "portainer" if name == "portainer" else "proxy"
        cmd = ["sudo", "docker", "--context", "default", "compose", "--env-file", envfile]
        for file in files:
            cmd.extend(["-f", ROOT / file])
        cmd.extend(["stop", unit] if action == "stop" else ["up", "-d", "--no-build", "--no-deps", "--force-recreate", unit])
        subprocess.run(cmd, check=True)
    else:
        env = os.environ.copy()
        if name == "preview":
            env.update(PIANO_TLS_ORIGIN=PREVIEW.geturl(), PIANO_PRIVATE_BIND="127.0.0.1", PIANO_PRIVATE_PORT="9445",
                       PIANO_TLS_BUNDLE=str(SERVICES[name][2]), PIANO_STUDIO_DATA=str(SERVICES[name][2].parent / "data"))
        script = "phase15b-work/scripts/private_server.sh" if name == "preview" else "phase15a-work/scripts/https_staging.sh"
        subprocess.run(["bash", TRUST / script, action], env=env, check=True)


def endpoint_check(name, pin):
    port, host, _, trust = SERVICES[name]
    authority = PREVIEW.netloc if name == "preview" else f"{host}:{port}"
    paths = (("/api/status", "/api/endpoints") if name == "portainer" else ("/api/health", "/api/library/songs"))
    for path, expected in zip(paths, (200, 401), strict=True):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
        try:
            conn.connect()
            conn.sock = ssl.create_default_context(cafile=str(trust)).wrap_socket(conn.sock, server_hostname=host)
            if hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest() != pin:
                raise ValueError("Unexpected live fingerprint")
            conn.request("GET", path, headers={"Host": authority})
            res = conn.getresponse()
            if res.status != expected:
                raise ValueError(f"{path} HTTP {res.status}")
            if expected == 200:
                body = json.loads(res.read(8192))
                if not (body.get("Version") if name == "portainer" else body.get("status") == "ok"):
                    raise ValueError("Unexpected health payload")
        finally:
            conn.close()


def activate(name, pair, pin):
    active = HOME_LAB / "piano-leaf" if name == "piano" else SERVICES[name][2]
    uid = 10001 if name == "piano" else os.getuid()
    gid = 10001 if name == "piano" else os.getgid()
    service_action(name, "stop")
    for ext in (".key", ".pem"):
        file = stem(name) + ext
        temp = subprocess.check_output(["sudo", "mktemp", "-p", active, ".leaf-XXXXXXXX"], text=True).strip()
        subprocess.run(["sudo", "install", "-o", str(uid), "-g", str(gid), "-m", "0600", pair/file, temp], check=True)
        subprocess.run(["sudo", "mv", "-T", "--", temp, active/file], check=True)
    service_action(name, "start")
    for attempt in range(20):
        try:
            endpoint_check(name, pin)
            return
        except (OSError, ValueError, http.client.HTTPException):
            if attempt == 19:
                raise
            time.sleep(1)


def cutover(name, pair, pin, rollback):
    port, host, bundle, trust = SERVICES[name]
    # Both the service's own health client and the probe must accept the candidate in advance.
    for ca in (trust, bundle / "ca.pem"):
        approved = verify_pair(name, pair, ca, pin, renewal=not rollback)
    if not sys.stdin.isatty() or input(f"Idle maintenance window confirmed? Type {name} to proceed: ") != name:
        raise ValueError("Maintenance window not confirmed")
    STATE.mkdir(mode=0o700, exist_ok=True)
    private(STATE, True)
    with (STATE / f"{name}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if rollback:
            activate(name, pair, approved)
            return
        old = Path(tempfile.mkdtemp(prefix=f"rollback-{name}-", dir=STATE))
        active = HOME_LAB / "piano-leaf" if name == "piano" else bundle
        for ext in (".pem", ".key"):
            filename = stem(name) + ext
            subprocess.run(["sudo", "install", "-m", "0600", "-o", str(os.getuid()), "-g", str(os.getgid()),
                            active/filename, old/filename], check=True)
        old_pin = fingerprint(live(port, host, trust))
        for ca in (trust, bundle/"ca.pem"):
            verify_pair(name, old, ca, old_pin, renewal=False)
        print("Rollback directory", old, "SHA-256", old_pin, flush=True)
        try:
            activate(name, pair, approved)
        except BaseException:
            print("Restoring previous leaf", name, flush=True)
            activate(name, old, old_pin)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("inventory", "stage", "status", "plan", "csr", "verify", "deploy", "rollback"))
    parser.add_argument("--service", choices=SERVICES)
    parser.add_argument("--pair", type=Path, help="Linux private directory with service leaf and key")
    parser.add_argument("--ca", type=Path, help="approved public CA file for staging verification")
    parser.add_argument("--fingerprint", help="expected SHA-256 of the leaf")
    args = parser.parse_args()
    os.umask(0o077)
    if args.action in {"verify", "deploy", "rollback", "csr"} and not args.service:
        parser.error("--service required")
    if args.action == "csr":
        print(request_folder(args.service))
        return
    if args.action in {"deploy", "rollback", "verify"}:
        if not args.pair or not args.fingerprint:
            parser.error("--pair and --fingerprint required")
        if args.action == "verify":
            print(verify_pair(args.service, args.pair, args.ca or SERVICES[args.service][3], args.fingerprint, renewal=True))
        else:
            cutover(args.service, args.pair, args.fingerprint, args.action == "rollback")
        return
    destination = None
    if args.action == "stage":
        parent = BASE / "piano-homelab-tls-maintenance"
        parent.mkdir(mode=0o700, exist_ok=True)
        private(parent, directory=True)
        destination = Path(tempfile.mkdtemp(prefix="renew-", dir=parent))
    report = {}
    for name, (port, host, folder, trust) in SERVICES.items():
        if args.service and name != args.service:
            continue
        row = {"port": port, "expectedSAN": host}
        report[name] = row
        try:
            current = live(port, host, trust)
            row["live"] = describe(current)
            ca = folder / "ca.pem"
            issuer = issuer_for(current, trust)
            if fingerprint(issuer_for(current, ca)) != fingerprint(issuer):
                raise ValueError("Operator and probe trust disagree on the active issuer")
            row["ca"] = describe(issuer)
            ca_end = date_field(issuer, "-enddate")
            now = datetime.now(UTC)
            expires = date_field(current, "-enddate")
            row.update(leafDays=(expires-now).days, caDays=(ca_end-now).days)
            if args.action == "plan":
                row.update(prepareCSRBy=(expires-timedelta(days=30)).isoformat(), csrDue=expires-now <= timedelta(days=30),
                           deployment="Offline signature, QA, owner-approved idle window, one listener")
            if destination:
                row["staged"] = stage(name, folder, current, host, ca_end, destination)
        except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
            row["error"] = str(error)
    print(json.dumps(report, indent=2))
    raise SystemExit(any("error" in row for row in report.values()))


if __name__ == "__main__":
    main()
