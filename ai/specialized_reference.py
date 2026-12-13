"""Offline FP32 reference. Run only in the optional experimental environment."""

import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from windows_limits import apply

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
RUNTIME = ROOT / ".ai-piano-runtime"


def memory():
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t)
            for name in (
                "peakWorkingSet",
                "workingSet",
                "peakPaged",
                "paged",
                "peakNonPaged",
                "nonPaged",
                "commit",
                "peakCommit",
                "private",
            )
        ]

    c = Counters()
    c.cb = ctypes.sizeof(c)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(-1), ctypes.byref(c), c.cb):
        raise ctypes.WinError()
    return {k: getattr(c, k) for k in ["peakWorkingSet", "peakCommit", "private"]}


def block_external(event, args):
    if event == "socket.connect":
        raise PermissionError("offline reference")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    parser.add_argument("--warm", action="store_true")
    args = parser.parse_args()
    apply()
    start = time.perf_counter()
    cpu = time.process_time()

    def stage(name, **data):
        print(
            json.dumps(
                dict(
                    stage=name,
                    seconds=time.perf_counter() - start,
                    cpu=time.process_time() - cpu,
                    **memory(),
                    **data,
                )
            ),
            flush=True,
        )

    stage("limited")
    spec = json.loads((TESTS / "phase09c-source.json").read_bytes())
    cp = RUNTIME / spec["checkpoint"]["key"]
    with cp.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != spec["sha256"]:
            raise ValueError("checkpoint hash mismatch")
    stage("verified")
    os.environ.update(
        TORCH_FORCE_WEIGHTS_ONLY_LOAD="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2"
    )
    sys.addaudithook(block_external)
    import torch

    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    stage("torch", version=torch.__version__)
    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    sys.path.insert(
        0,
        str(
            RUNTIME / ("piano_transcription_inference-" + spec["qiuqiangkong/piano_transcription_inference"])
        ),
    )
    from piano_transcription_inference import PianoTranscription
    import librosa

    stage("dependencies")
    transcriber = PianoTranscription(checkpoint_path=str(cp), device=args.device)
    stage("loaded")
    import piano_transcription_inference.inference as upstream

    original = upstream.forward

    def traced(*a, **kw):
        result = original(*a, **kw)
        stage("forwarded", shapes={k: list(v.shape) for k, v in result.items()})
        return result

    upstream.forward = traced
    args.output.mkdir(parents=True, exist_ok=True)
    for i in range(2 if args.warm else 1):
        audio, _ = librosa.load(args.source, sr=16000, mono=True)
        stage("decoded", samples=len(audio))
        result = transcriber.transcribe(audio, str(args.output / "output.mid"))

        def scalar(v):
            return v.item() if hasattr(v, "item") else v

        events = {
            k: [{key: scalar(v) for key, v in e.items()} for e in result[k]]
            for k in ["est_note_events", "est_pedal_events"]
        }
        (args.output / "events.json").write_text(json.dumps(events, indent=2))
        stage(
            "done", notes=len(events["est_note_events"]), pedals=len(events["est_pedal_events"]), iteration=i
        )
        del result


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps(dict(stage="failed", error=repr(exc), **memory())), flush=True)
        raise
