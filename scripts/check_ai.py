"""Explicit Phase 09 acceptance. Requires the installed local model and built dist."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio import ai_runtime as runtime  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reference", type=Path, help="tests/resources in the pinned official Basic Pitch checkout"
    )
    args = parser.parse_args()
    if not runtime.ready():
        print("Run .venv/Scripts/python scripts/setup_ai.py first.")
        return 2
    env = {**os.environ, "PYTHONUTF8": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    local = Path(os.environ.get("TEMP", ".")) / "basic-pitch-phase09-ref/tests/resources"
    reference = args.reference or local
    tasks = [
        ("reference", [str(runtime.PYTHON), "ai/reference_check.py", str(reference)]),
        ("fixture", [sys.executable, "tests/ai_fixture.py"]),
        ("quality", [str(runtime.PYTHON), "ai/evaluate.py"]),
        ("frozen-quality", [str(runtime.PYTHON), "ai/quality_recovery.py", "assess"]),
        ("quality-cases", [str(runtime.PYTHON), "ai/recovery_cases.py"]),
        ("restart", [sys.executable, "tests/ai_restart.py"]),
        ("technical", [str(runtime.PYTHON), "ai/technical_checks.py"]),
        ("system", [sys.executable, "tests/ai_system.py"]),
        ("offline-launcher", [sys.executable, "scripts/smoke_launcher.py"]),
    ]
    results = {}
    with tempfile.TemporaryDirectory() as folder:
        # Covers Python in start.cmd (including pip --no-index), Uvicorn and workers.
        guard = Path(folder) / "sitecustomize.py"
        guard.write_text(
            "import sys\ndef offline(event,args):\n"
            "    if event=='socket.connect' and isinstance(args[1],tuple) and args[1][0] not in ('127.0.0.1','::1','localhost'):\n"
            "        raise PermissionError('external network disabled by acceptance')\nsys.addaudithook(offline)\n",
            "utf8",
        )
        env["PYTHONPATH"] = folder + os.pathsep + str(ROOT)
        for name, argv in tasks:
            log = ROOT / "tests" / ("phase09b-" + name + ".log")
            with log.open("wb") as out:
                code = subprocess.run(
                    argv, cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=1200
                ).returncode
            results[name] = code
            print(name, "PASS" if code == 0 else "FAIL", log, flush=True)
    (ROOT / "tests/phase09b-acceptance.json").write_text(json.dumps(results, indent=2), "utf8")
    return int(any(results.values()))


if __name__ == "__main__":
    sys.exit(main())
