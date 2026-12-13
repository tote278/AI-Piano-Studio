"""New scored performances, rendered with the existing production sampler harness."""

import json
import random
import struct
from pathlib import Path

import quality_fixture as sampler

from ai.worker import vlq

DATA = Path(__file__).parent / "phase09c-fixtures"


def performance(seed):
    rng = random.Random(seed)
    notes, events, pedals = [], [], []

    def note(at, length, pitch, velocity, tag):
        start, end = round(at * 960), round((at + length) * 960)
        notes.append([start / 960, end / 960, pitch, velocity, tag, end / 960])
        events.extend([(start, 144, pitch, velocity), (end, 128, pitch, 0)])

    root = rng.randrange(45, 55)
    t = 0.31
    ratios = [35, 52, 76, 98]
    rng.shuffle(ratios)
    for i, velocity in enumerate(ratios):
        p = root + rng.randrange(7)
        note(t, 0.58, p, 105, "octave")
        note(t + [0, 0.027, 0.075, 0][i], 0.37, p + 12, velocity, "weak" if velocity < 60 else "octave")
        t += 0.85
    for i in range(4):
        note(t + i * 0.235, 0.095 + i * 0.02, root + 7, 72 + 6 * i, "repeat")
    for i, off in enumerate([0, 7, 19, 24]):
        note(5.18, 0.68, root + off, 93 - 5 * i, "wide")
    for start, length in [(6.35, 0.47), (8.48, 1.85)]:
        end = start + length
        pedals.append([round(start * 960) / 960, round(end * 960) / 960])
        events.extend([(round(start * 960), 176, 64, 127), (round(end * 960), 176, 64, 0)])
        note(start + 0.055, 0.12, root, 78, "pedal")
        note(start + 0.26, 0.34, root + 7, 81, "pedal")
    note(9.55, 1.32, root + 3, 88, "boundary")
    for i, interval in enumerate(rng.sample([0, 2, 3, 5, 7], 5)):
        note(11 + i * 0.31, 0.48, root + 12 + interval, 89, "legato")
    note(11.08, 1.05, root - 7, 95, "accompaniment")
    for n in notes:
        for down, up in pedals:
            if down <= n[1] < up:
                n[5] = up
    DATA.mkdir(exist_ok=True)
    (DATA / f"{seed}.pedal.json").write_text(json.dumps(pedals))
    track = bytearray(bytes.fromhex("00ff510307a120"))
    last = 0
    for tick, status, p, v in sorted(events):
        track.extend(vlq(tick - last) + bytes([status, p, v]))
        last = tick
    track.extend(vlq(14 * 960 - last) + bytes.fromhex("ff2f00"))
    return sorted(notes), b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(
        ">I", len(track)
    ) + track


if __name__ == "__main__":
    if (DATA / "manifest.json").exists():
        raise SystemExit("Frozen files already exist")
    sampler.DATA = DATA
    sampler.SEEDS = {"holdout": range(57111, 57115)}
    sampler.make = performance
    sampler.main()
    p = DATA / "manifest.json"
    m = json.loads(p.read_text())
    m["renderer"] = m["generator"]
    m["generator"] = sampler.digest(Path(__file__))
    for item in m["splits"]["holdout"]:
        item["hashes"][".pedal.json"] = sampler.digest(DATA / f"{item['seed']}.pedal.json")
    p.write_text(json.dumps(m, indent=2))
