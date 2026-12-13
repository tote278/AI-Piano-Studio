"""Generate independent seeded piano studies, including real CC64 in the MIDI."""

import base64
import hashlib
import json
import random
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

from ai_fixture import ROOT, BrowserTests, render

from ai.worker import vlq

DATA = ROOT / "tests/phase09b-fixtures"
SEEDS = {
    "development": range(17101, 17105),
    "validation": range(28301, 28305),
    "holdout": range(39401, 39405),
}


def make(seed):
    rng = random.Random(seed)
    notes = []
    pedal = []
    timeline = []
    t = 0.35

    def note(at, dur, pitch, vel, tag, end=None):
        a, b = round(at * 960), round((at + dur) * 960)
        notes.append([a / 960, b / 960, pitch, vel, tag, round(end * 960) / 960 if end else b / 960])
        timeline.extend([(a, 144, pitch, vel), (b, 128, pitch, 0)])

    parts = [
        "single",
        "chord",
        "octave",
        "wide",
        "staggered",
        "repeat",
        "legato",
        "pedal",
        "boundary",
        "weak",
    ]
    rng.shuffle(parts)
    for tag in parts:
        root = rng.randint(45, 59)
        velocity = rng.randint(76, 108)
        if tag == "single":
            for p in [rng.randint(34, 43), rng.randint(61, 72), rng.randint(75, 86)]:
                note(t, rng.uniform(0.26, 0.54), p, velocity, tag)
                t += 0.72
        elif tag == "chord":
            for interval in ([0, 4, 7], [0, 3, 7], [0, 5, 9]):
                for step in interval:
                    note(t, 0.50, root + step, rng.randint(68, 104), tag)
                t += 0.86
                root += 2
        elif tag in ("octave", "wide", "weak", "staggered"):
            upper = {"octave": 12, "wide": rng.choice([19, 24]), "weak": 12, "staggered": 12}[tag]
            shift = rng.uniform(0.18, 0.30) if tag == "staggered" else 0
            note(t, 0.72, root, 100, tag)
            note(t + shift, 0.44, root + upper, 52 if tag == "weak" else velocity, tag)
            t += 1.13
        elif tag == "repeat":
            step = rng.uniform(0.23, 0.34)
            for i in range(4):
                note(t + i * step, 0.14 if i % 2 == 0 else 0.19, root, velocity, tag)
            t += 4 * step + 0.23
        elif tag == "legato":
            for i, step in enumerate(rng.sample([0, 2, 3, 5, 7, 9], 4)):
                note(t + i * 0.37, 0.48, root + step, velocity, tag)
            t += 1.93
        elif tag == "boundary":
            note(t, 1.90, root, velocity, tag)
            t += 2.25
        else:
            end = t + 1.42
            pedal.extend([(round((t - 0.02) * 960), 176, 64, 127), (round(end * 960), 176, 64, 0)])
            for i, step in enumerate([0, 4, 7]):
                note(t + i * 0.32, 0.21, root + step, velocity, tag, end)
            t += 1.9
        t += rng.uniform(0.09, 0.29)
    track = bytearray(bytes.fromhex("00ff510307a120"))
    last = 0
    for tick, status, p, v in sorted(timeline + pedal):
        track.extend(vlq(tick - last) + bytes([status, p, v]))
        last = tick
    track.extend(vlq(round((t + 0.45) * 960) - last) + bytes.fromhex("ff2f00"))
    return sorted(notes), b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(
        ">I", len(track)
    ) + track


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    DATA.mkdir(exist_ok=True)
    manifest = {}
    try:
        BrowserTests.factory = "tests.ai_offline_app:create_app"
        BrowserTests.setUpClass()
        with tempfile.TemporaryDirectory() as td:
            module = Path(td) / "render.js"
            subprocess.run(
                [
                    "node",
                    "--input-type=module",
                    "-e",
                    "import {buildSync} from 'esbuild';buildSync({entryPoints:['tests/ai_audio_harness.ts'],format:'esm',bundle:true,outfile:"
                    + json.dumps(str(module))
                    + "})",
                ],
                cwd=ROOT,
                check=True,
            )
            page = BrowserTests.browser.new_page()
            page.goto(BrowserTests.url)
            page.route(
                "**/__tests/ai-render.js",
                lambda r: r.fulfill(path=module, content_type="application/javascript"),
            )
            for split, seeds in SEEDS.items():
                manifest[split] = []
                for seed in seeds:
                    notes, mid = make(seed)
                    base = DATA / str(seed)
                    base.with_suffix(".mid").write_bytes(mid)
                    base.with_suffix(".json").write_text(json.dumps(notes))
                    result = render(page, mid)
                    assert result["notes"] == len(notes) and result["rms"] > 0.0001
                    with wave.open(str(base.with_suffix(".wav")), "wb") as out:
                        out.setparams((2, 2, 44100, 0, "NONE", "not compressed"))
                        out.writeframes(base64.b64decode(result["pcm"]))
                    manifest[split].append(
                        {
                            "seed": seed,
                            "count": len(notes),
                            "hashes": {s: digest(base.with_suffix(s)) for s in [".wav", ".mid", ".json"]},
                        }
                    )
    finally:
        BrowserTests.doClassCleanups()
    (DATA / "manifest.json").write_text(
        json.dumps({"generator": digest(Path(__file__)), "splits": manifest}, indent=2)
    )


if __name__ == "__main__":
    main()
