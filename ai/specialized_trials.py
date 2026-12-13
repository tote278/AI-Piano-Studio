"""Run each reference with a process deadline and the unchanged Windows memory cap."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from specialized_score import clips, manifest, read
from worker import ROOT

TESTS = ROOT / "tests"
OUT = TESTS / "phase09c-output"


def run(audio, dest, device, warm):
    dest.mkdir(parents=True, exist_ok=True)
    py = ROOT / (".ai-piano-env" if device == "cpu" else ".ai-piano-cuda-env") / "Scripts/python.exe"
    argv = [
        str(py),
        str(ROOT / "ai" / ("specialized_cuda.py" if device == "cuda" else "specialized_reference.py")),
        str(audio),
        str(dest),
        "--device",
        device,
    ]
    if warm:
        argv.append("--warm")
    started = time.perf_counter()
    try:
        p = subprocess.run(
            [sys._base_executable, *argv[1:]],
            capture_output=True,
            timeout=900,
            env={**os.environ, "__PYVENV_LAUNCHER__": str(py)},
        )
        log = p.stdout + p.stderr
        rc = p.returncode
    except subprocess.TimeoutExpired as e:
        log = (e.stdout or b"") + (e.stderr or b"")
        rc = "timeout"
    (dest / "run.log").write_bytes(log)
    stages = []
    for line in log.splitlines():
        if line.startswith(b'{"stage"'):
            stages.append(json.loads(line))
    return dict(code=rc, wall=time.perf_counter() - started, stages=stages)


def persist(path, data):
    path.write_text(json.dumps(data, indent=2))


def main():
    import numpy as np
    import soundfile as sf

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["quality", "bench"])
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    a = parser.parse_args()
    assert read(TESTS / "phase09c-locked.json") == manifest()
    if a.action == "quality":
        report = {}
        for name, _group, wav, _, _, _ in clips():
            dest = OUT / f"{name}-C"
            if name == "standard" and (dest / "events.json").exists():
                continue
            report[name] = run(wav, dest, a.device, False)
            persist(TESTS / "phase09c-inference.json", report)
        return
    samples, rate = sf.read(TESTS / "phase09-final.wav", dtype="int16", always_2d=True)
    file = TESTS / f"phase09c-{a.device}-bench.json"
    report = []
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        for length in (10, 30, 60, 180, 300):
            source = temp / "bench.wav"
            sf.write(source, np.resize(samples, (length * rate, samples.shape[1])), rate, subtype="PCM_16")
            for trial in range(3):
                data = run(source, temp / "out", a.device, True)
                data.update(seconds=length, trial=trial + 1)
                if data["code"] != 0:
                    data["errorTail"] = (temp / "out/run.log").read_text(errors="replace")[-2200:]
                report.append(data)
                persist(file, report)
                if data["code"] != 0:
                    return


if __name__ == "__main__":
    main()
