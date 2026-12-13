"""Benchmark the fixed Salamander scores with fresh CPU worker processes."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching
from worker import MODEL_PATH, ROOT

DEFAULT = dict(onset=0.5, frame=0.3, minimumMs=127.7, low=None, high=None)
TESTS = ROOT / "tests"


def evaluate(truth, notes):
    def match(offset):
        edges = np.array(
            [
                [
                    a[2] == b[2]
                    and abs(a[0] - b[0]) <= 0.05
                    and (not offset or abs(a[1] - b[1]) <= max(0.05, 0.2 * (a[1] - a[0])))
                    for b in notes
                ]
                for a in truth
            ],
            dtype=bool,
        )
        pairs = (
            maximum_bipartite_matching(csr_matrix(edges), perm_type="column") if notes else [-1] * len(truth)
        )
        matched = [(truth[i], notes[j]) for i, j in enumerate(pairs) if j >= 0]
        n = len(matched)
        return {
            "tp": n,
            "fp": len(notes) - n,
            "fn": len(truth) - n,
            "precision": n / len(notes) if notes else 0,
            "recall": n / len(truth),
            "f1": 2 * n / (len(truth) + len(notes)),
            "onsetMaeMs": float(np.mean([abs(a[0] - b[0]) * 1000 for a, b in matched])) if n else None,
            "durationMaeMs": float(np.mean([abs((a[1] - a[0]) - (b[1] - b[0])) * 1000 for a, b in matched]))
            if n
            else None,
        }

    return {
        "onset": match(False),
        "offset": match(True),
        "detectedHistogram": dict(Counter(n[2] for n in notes)),
        "truthPitches": dict(Counter(n[2] for n in truth)),
    }


def main():
    candidate = json.loads((TESTS / "phase09b-locked.json").read_bytes())["config"]
    truth = json.loads((TESTS / "phase09-final.json").read_bytes())["events"]
    tuning = json.loads((TESTS / "phase09-tuning.json").read_bytes())["events"]
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        report = {}

        def convert(name, path, ref=None, settings=None):
            out = folder / name
            out.mkdir()
            (out / "settings.json").write_text(json.dumps(settings or candidate))
            start = time.perf_counter()
            proc = subprocess.run(
                [
                    sys._base_executable,
                    str(ROOT / "ai/worker.py"),
                    str(path),
                    str(MODEL_PATH),
                    str(out),
                ],
                capture_output=True,
                env={
                    **os.environ,
                    "__PYVENV_LAUNCHER__": sys.executable,
                    "OMP_NUM_THREADS": "1",
                    "OPENBLAS_NUM_THREADS": "1",
                },
                timeout=900,
            )
            if proc.returncode:
                raise RuntimeError(proc.stdout[-2000:], proc.stderr[-1000:])
            elapsed = time.perf_counter() - start
            data = json.loads((out / "result.json").read_bytes())
            notes = data.pop("events")
            report[name] = {
                **data,
                "wallSeconds": elapsed,
                "rtf": elapsed / data["duration"],
                "cpuCores": data["cpuSeconds"] / elapsed,
                "midiBytes": (out / "output.mid").stat().st_size if notes else 0,
                "settings": settings or candidate,
                **(evaluate(ref, notes) if ref else {}),
            }
            if name == "final" and notes:
                shutil.copyfile(out / "output.mid", TESTS / "phase09b-worker.mid")
            (TESTS / "phase09b-variants.json").write_text(json.dumps(report, indent=2))
            print(name, len(notes), report[name].get("onset", {}).get("f1"), round(elapsed, 2), flush=True)
            return report[name]

        for name, settings in [
            ("balanced", DEFAULT),
            ("strict", {**DEFAULT, "onset": 0.65, "frame": 0.45, "minimumMs": 160}),
            ("sensitive", {**DEFAULT, "onset": 0.35, "frame": 0.2, "minimumMs": 85}),
        ]:
            convert(name, TESTS / "phase09-tuning.wav", tuning, settings)
        wav = TESTS / "phase09-final.wav"
        convert("final", wav, truth)
        audio, sr = sf.read(wav, dtype="float32")
        mp3 = folder / "final.mp3"
        sf.write(mp3, audio, sr, format="MP3")
        convert("mp3", mp3, truth)
        rng = np.random.default_rng(20261130)
        t = np.arange(len(audio)) / sr
        for name, data in [
            ("noise", audio + rng.normal(0, 0.003, audio.shape)),
            ("mixed", audio + 0.035 * np.sin(2 * np.pi * 196 * t[:, None]) * (np.sin(t[:, None] * 4) ** 2)),
            ("silence", np.zeros(sr * 2)),
            ("antiphase", np.column_stack([audio[:, 0], -audio[:, 0]])),
        ]:
            path = folder / (name + ".wav")
            sf.write(path, data, sr)
            convert(name, path, truth if name in ("noise", "mixed") else None)
        for seconds in (10, 30, 60, 180):
            path = folder / ("bench" + str(seconds) + ".wav")
            sf.write(path, np.resize(audio[:, 0], sr * seconds), sr)
            convert("bench" + str(seconds), path)
        assert report["final"]["onset"]["f1"] >= 0.90 and report["silence"]["count"] == 0
        assert "phase_cancellation" in report["antiphase"]["warnings"]


if __name__ == "__main__":
    main()
