"""Measure cold workers without writing historical transcription evidence."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio import ai_runtime  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    tests = ROOT / "tests"
    settings = json.loads((tests / "phase09b-locked.json").read_text())["config"]
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with wave.open(str(tests / "phase09-final.wav")) as src:
            params = src.getparams()
            pcm = src.readframes(src.getnframes())
        for seconds in (30, 180, 300):
            source = root / "audio.wav"
            frame_size = params.sampwidth * params.nchannels
            total = seconds * params.framerate * frame_size
            with wave.open(str(source), "wb") as f:
                f.setparams(params)
                for _ in range(total // len(pcm)):
                    f.writeframesraw(pcm)
                f.writeframes(pcm[: total % len(pcm)])
            for i in range(3):
                dest = root / f"{seconds}-{i}"
                dest.mkdir()
                (dest / "settings.json").write_text(json.dumps(settings))
                start = time.perf_counter()
                subprocess.run(
                    [str(ai_runtime.PYTHON), "ai/worker.py", str(source), str(ai_runtime.MODEL), str(dest)],
                    cwd=ROOT,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=60,
                    env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
                    check=True,
                )
                wall = time.perf_counter() - start
                data = json.loads((dest / "result.json").read_text())
                keys = (
                    "modelSeconds",
                    "decodeSeconds",
                    "inferenceSeconds",
                    "postSeconds",
                    "peakBytes",
                    "cpuSeconds",
                )
                results.append(
                    {k: data[k] for k in keys}
                    | {"seconds": seconds, "run": i + 1, "wall": wall, "rtf": wall / seconds}
                )
    args.out.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
