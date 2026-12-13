"""Standalone Basic Pitch CPU process. stdin is unused, stdout carries phase events."""

import argparse
import hashlib
import json
import math
import os
import struct
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = Path(os.getenv("PIANO_AI_HOME", str(ROOT))) / ".ai-runtime/nmp.onnx"
MANIFEST = json.loads((ROOT / "models/basic-pitch/manifest.json").read_bytes())
RATE = 22050
WINDOW = 43844
OVERLAP = 30 * 256
STRIDE = WINDOW - OVERLAP
LIMIT_SECONDS = 300


def emit(stage, **extra):
    print(json.dumps({"stage": stage, **extra}), flush=True)


def guard_parent():
    if sys.platform == "win32":
        import ctypes

        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.restype = ctypes.c_void_p
        handle = kernel.OpenProcess(0x100000, False, os.getppid())
        if not handle:
            raise RuntimeError("parent unavailable")

        def watch():
            kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0xFFFFFFFF)
            os._exit(31)

        threading.Thread(target=watch, daemon=True).start()


def decode(path):
    import numpy as np
    import soundfile as sf
    import soxr

    with sf.SoundFile(path) as file:
        sr, channels, n = file.samplerate, file.channels, len(file)
        if (
            file.format not in ("WAV", "WAVEX", "MP3", "MPEG")
            or not 0 < n <= sr * LIMIT_SECONDS
            or not 1 <= channels <= 8
            or not 8000 <= sr <= 192000
            or n * channels > 50_000_000
        ):
            raise ValueError("unsupported_audio_limits")
        data = file.read(dtype="float32", always_2d=True)
    if not np.isfinite(data).all():
        raise ValueError("nonfinite_audio")
    peak = float(np.max(np.abs(data)))
    rms = float(np.sqrt(np.mean(np.square(data, dtype=np.float64))))
    mono = np.mean(data, axis=1, dtype=np.float32)
    warnings = []
    if rms > 1e-5 and float(np.sqrt(np.mean(mono**2))) < rms * 0.1:
        warnings.append("phase_cancellation")
    if peak >= 0.9999:
        warnings.append("clipping")
    if sr != RATE:
        mono = soxr.resample(mono, sr, RATE, quality="HQ")
        expected = math.ceil(n * RATE / sr)
        mono = np.pad(mono[:expected], (0, max(0, expected - len(mono))))
    return mono, dict(duration=n / sr, sampleRate=sr, channels=channels, peak=peak, warnings=warnings)


def load_model(path):
    import onnxruntime as ort

    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != MANIFEST["sha256"]:
        raise ValueError("model_hash")
    ort.disable_telemetry_events()
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 2
    opt.inter_op_num_threads = 1
    opt.add_session_config_entry("session.intra_op.allow_spinning", "0")
    opt.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    return ort.InferenceSession(str(path), sess_options=opt, providers=["CPUExecutionProvider"])


def infer(session, mono, progress=emit, contour=False):
    import numpy as np

    length = len(mono)
    audio = np.pad(mono, (OVERLAP // 2, 0))
    names = ["StatefulPartitionedCall:1", "StatefulPartitionedCall:2"]
    if contour:
        names.append("StatefulPartitionedCall:0")
    parts = [[] for _ in names]
    total = math.ceil(len(audio) / STRIDE)
    for i, pos in enumerate(range(0, len(audio), STRIDE)):
        chunk = audio[pos : pos + WINDOW]
        x = np.pad(chunk, (0, WINDOW - len(chunk))).reshape(1, WINDOW, 1)
        tensors = session.run(names, {"serving_default_input_2:0": x})
        for dest, tensor in zip(parts, tensors, strict=True):
            dest.append(tensor[0, 15:-15, :])
        progress("running", done=i + 1, total=total)
    trim = int(length / STRIDE * (172 - 30))
    return [np.concatenate(p, axis=0)[:trim] for p in parts]


def extract(outputs, settings, mono=None, stats=None, trace=None):
    import numpy as np
    from note_creation import model_frames_to_time, output_to_notes_polyphonic

    frames, onsets = outputs[:2]
    if len(frames) < 3:
        return []
    events = output_to_notes_polyphonic(
        frames,
        onsets,
        settings["onset"],
        settings["frame"],
        int(np.round(settings["minimumMs"] / 1000 * RATE / 256)),
        settings.get("inferOnsets", True),
        settings["high"],
        settings["low"],
        settings.get("melodia", True),
        settings.get("energyTolerance", 11),
        trace,
    )
    times = model_frames_to_time(len(frames))
    notes = sorted([[float(times[a]), float(times[b]), int(p), float(amp)] for a, b, p, amp in events])
    from piano_post import postprocess
    return postprocess(notes, frames, onsets, times, mono, settings, stats)


def vlq(value):
    out = [value & 127]
    while value >> 7:
        value >>= 7
        out.append(128 | (value & 127))
    return bytes(reversed(out))


def midi_bytes(events, duration):
    timeline = []
    for start, end, pitch, amplitude in events:
        a = round(start * 960)
        b = max(a + 1, round(end * 960))
        timeline.extend([(a, 144, pitch, max(1, min(127, round(amplitude * 127)))), (b, 128, pitch, 0)])
    track = bytearray(b"\x00\xff\x51\x03\x07\xa1\x20")
    previous = 0
    for tick, status, p, v in sorted(timeline):
        track.extend(vlq(tick - previous) + bytes([status, p, v]))
        previous = tick
    track.extend(vlq(max(0, round(duration * 960) - previous)) + b"\xff\x2f\x00")
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(track)) + track


def peak_bytes():
    import ctypes
    import ctypes.wintypes as wt

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("faults", wt.DWORD)] + [
            (name, ctypes.c_size_t)
            for name in (
                "peak",
                "current",
                "quotaPeakPaged",
                "quotaPaged",
                "quotaPeakNonPaged",
                "quotaNonPaged",
                "pagefile",
                "peakPagefile",
            )
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError()
    return counters.peak


def offline(event, args):
    if event.startswith("socket."):
        raise PermissionError("offline worker")


def run(source, model, folder, settings):
    begin = time.monotonic()
    cpu = time.process_time()
    emit("preparing", pid=os.getpid())
    session = load_model(model)
    loaded = time.monotonic()
    emit("decoding")
    mono, info = decode(source)
    decoded = time.monotonic()
    emit("running")
    out = infer(session, mono)
    inferred = time.monotonic()
    emit("postprocessing")
    counts = {}
    notes = extract(out, settings, mono, counts)
    if len(notes) > 30000:
        raise ValueError("too_many_notes")
    if not notes:
        info["warnings"].append("no_notes")
    elif len(notes) / info["duration"] > 18:
        info["warnings"].append("dense_notes")
    elif len(notes) / info["duration"] < 0.25:
        info["warnings"].append("few_notes")
    post = time.monotonic()
    emit("generating")
    if notes:
        (folder / "output.mid").write_bytes(midi_bytes(notes, info["duration"]))
    elapsed = time.monotonic() - begin
    report = {
        **info,
        **counts,
        "events": notes,
        "count": len(notes),
        "pitches": [min(n[2] for n in notes), max(n[2] for n in notes)] if notes else [],
        "modelSeconds": loaded - begin,
        "decodeSeconds": decoded - loaded,
        "inferenceSeconds": inferred - decoded,
        "postSeconds": post - inferred,
        "workerSeconds": elapsed,
        "cpuSeconds": time.process_time() - cpu,
        "peakBytes": peak_bytes(),
        "input": session.get_inputs()[0].shape,
        "outputs": [v.shape for v in session.get_outputs()],
        "providers": session.get_providers(),
    }
    (folder / "result.json").write_text(json.dumps(report, allow_nan=False), "utf-8")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("model", type=Path)
    ap.add_argument("folder", type=Path)
    args = ap.parse_args()
    try:
        from windows_limits import apply

        apply()
        guard_parent()
        sys.addaudithook(offline)
        run(args.source, args.model, args.folder, json.loads((args.folder / "settings.json").read_bytes()))
    except Exception as e:
        emit("error", message=str(e)[:400])
        sys.exit(1)
