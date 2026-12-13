"""Cold and warm comparisons under the production Windows process limit."""

import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
LENGTHS = (10, 30, 60, 180, 300)


def run_worker(source, name):
    from windows_limits import apply

    apply()
    from worker import MODEL_PATH, decode, load_model, infer, extract, peak_bytes, midi_bytes, offline
    from quality_recovery import ORIGINAL

    sys.addaudithook(offline)
    config = ORIGINAL if name == "A" else json.loads((TESTS / "phase09b-locked.json").read_text())["config"]
    start = time.perf_counter()
    session = load_model(MODEL_PATH)
    loaded = time.perf_counter()
    result = []
    for mode in ["cold", "warm"]:
        begin = time.perf_counter()
        cpu = time.process_time()
        wave, _ = decode(source)
        decoded = time.perf_counter()
        tensors = infer(session, wave, lambda *args, **kwargs: None)
        inferred = time.perf_counter()
        notes = extract(tensors, config, wave)
        midi_bytes(notes, len(wave) / 22050)
        end = time.perf_counter()
        result.append(
            dict(
                mode=mode,
                load=loaded - start if mode == "cold" else 0,
                decode=decoded - begin,
                inference=inferred - decoded,
                post=end - inferred,
                worker=end - (start if mode == "cold" else begin),
                cpu=time.process_time() - cpu,
                peak=peak_bytes(),
                notes=len(notes),
            )
        )
        del tensors, wave, notes
    print(json.dumps(result), flush=True)


def main():
    import numpy as np
    import soundfile as sf

    samples, rate = sf.read(TESTS / "phase09-final.wav", dtype="int16", always_2d=True)
    report = []
    with tempfile.TemporaryDirectory() as td:
        for length in LENGTHS:
            source = Path(td) / f"{length}.wav"
            sf.write(source, np.resize(samples, (length * rate, samples.shape[1])), rate, subtype="PCM_16")
            for run in range(3):
                for name in ["A", "B"]:
                    start = time.perf_counter()
                    proc = subprocess.run(
                        [sys.executable, __file__, str(source), name],
                        capture_output=True,
                        timeout=900,
                        env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"},
                    )
                    elapsed = time.perf_counter() - start
                    if proc.returncode:
                        raise RuntimeError(proc.stderr[-2000:])
                    rows = json.loads(proc.stdout.splitlines()[-1])
                    warm = rows[1]["worker"]
                    for r in rows:
                        wall = elapsed - warm if r["mode"] == "cold" else warm
                        report.append(
                            {
                                **r,
                                "wall": wall,
                                "rtf": wall / length,
                                "seconds": length,
                                "run": run + 1,
                                "model": name,
                            }
                        )
                    (TESTS / "phase09c-basic-bench.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        run_worker(Path(sys.argv[1]), sys.argv[2])
    else:
        main()
