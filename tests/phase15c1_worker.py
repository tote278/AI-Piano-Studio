"""Exercise worker timeout and crash recovery in an isolated container project."""
import json
import os
import secrets
import socket
import tempfile
import time
from pathlib import Path

from phase15c1_container import ROOT, Client, config, context, fixture, run, tls_health, wait_job, web_at

from tests.phase13_linux import sample_wav

PORT = 9453
WALK = """from pathlib import Path
import os, signal
for proc in Path('/proc').iterdir():
    if not proc.name.isdecimal():
        continue
    try:
        args = (proc/'cmdline').read_bytes().split(bytes([0]))
        if b'/app/ai/linux_worker.py' in args:
            os.kill(int(proc.name), signal.SIGKILL)
            print('terminated QA worker')
            break
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        pass
else:
    raise SystemExit('QA worker has not started')
"""
RUNTIME = """import importlib.util, json, os, socket, sqlite3
import argon2, onnxruntime
assert os.getuid() == 10001
assert argon2.PasswordHasher().type.name == 'ID'
assert 'CPUExecutionProvider' in onnxruntime.get_available_providers()
assert importlib.util.find_spec('torch') is None
assert importlib.util.find_spec('nvidia') is None
with socket.socket() as net:
    assert net.connect_ex(('127.0.0.1',8765)) != 0
assert os.stat('/var/lib/piano-studio/.proxy').st_mode & 0o777 == 0o700
print(json.dumps({"uid":os.getuid(), "sqlite":sqlite3.sqlite_version, "onnx":onnxruntime.__version__,
                  "socketMode":"0700","backendTCP":False, "torchOrCuda":False}))
"""


def main():
    os.umask(0o077)
    state = Path.home() / ".local/share/ai-piano-studio-phase15c1"
    folder = Path(tempfile.mkdtemp(prefix="qa-worker-", dir=state))
    suffix = secrets.token_hex(4)
    project = f"piano-homelab-qa-worker-{suffix}"
    volume = f"{project}_data"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1",PORT))
    run(["bash","scripts/tls_bundle.sh",folder/"tls"])
    cert = folder / "tls"
    for file in ("localhost.pem","localhost.key","proxy.token"):
        run(["sudo","chown","10001:10001",cert/file])
    ca = cert / "ca.pem"
    compose = context(project,config(folder,cert,volume,PORT))
    limit = folder / "timeout.yaml"
    limit.write_text(json.dumps({"services":{"studio":{"command":["python","-c",
        "from backend.studio import transcription; transcription.WORKER_TIMEOUT=0.05; "
        "from backend.studio.server import main; main()","serve"]}}}))
    timeout_stack = (*compose, "-f", limit)
    password = secrets.token_urlsafe(24)
    report = {}
    try:
        fixture(compose,password)
        begin = time.perf_counter()
        run([*compose,"up","-d","--no-build","--wait"])
        web_at(PORT,ca)
        tls_health()
        report["coldSeconds"] = time.perf_counter() - begin
        report["sandbox"] = json.loads(run([*compose,"exec","-T","studio","python","-c",RUNTIME]))
        a = Client()
        a.api("account/login","POST",{"username":"mobile_alpha","password":password})
        instant = time.perf_counter()
        for _ in range(20):
            a.api("account/stats")
        report["accountStatsMeanMs"] = (time.perf_counter()-instant)*50
        long = a.api("library/import?name=worker-180.wav","POST",sample_wav(180))["id"]
        short = a.api("library/import?name=worker-30.wav","POST",sample_wav(30))["id"]
        first = a.api("ai/jobs","POST",{"source":long,"force":True})["id"]
        when = time.monotonic()
        queued = a.api("ai/jobs","POST",{"source":short,"force":True,
            "settings":{"onset":.7,"frame":.4,"minimumMs":200,"inferOnsets":False,
                        "energyTolerance":3,"release":"activation"}})["id"]
        assert a.api("ai/jobs/"+queued)["state"] == "queued"
        for _ in range(35):
            try:
                run([*compose,"exec","-T","studio","python","-c",WALK],timeout=6)
                break
            except RuntimeError as error:
                if "QA worker has not started" not in str(error):
                    raise
                time.sleep(.08)
        else:
            raise AssertionError("QA worker was not found")
        failed = wait_job(a,first,"failed")
        assert failed["error"] == "worker_exit", failed["error"]
        while a.api("ai/jobs/"+queued)["state"] == "queued":
            if time.monotonic()-when > 15:
                raise AssertionError("Queue did not resume after the worker crash")
            time.sleep(.04)
        report["queueObservedSecondsWithCrash"] = time.monotonic()-when
        success = wait_job(a,queued)
        assert success["settings"]["release"] == "activation" and success["output"]
        report["pianoCleanAndCrashRecovery"] = True
        run([*timeout_stack,"up","-d","--no-build","--wait","--force-recreate"])
        tls_health()
        id = a.api("ai/jobs","POST",{"source":short,"force":True})["id"]
        assert wait_job(a,id,"failed")["error"] == "timeout"
        report["timeoutAndReaping"] = True
    finally:
        run([*timeout_stack,"stop"],timeout=70)
        (ROOT/"tests/phase15c1-worker-evidence.json").write_text(json.dumps(report,indent=2),"utf-8")


if __name__ == "__main__":
    main()
