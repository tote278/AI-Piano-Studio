"""Compare actual provider MIDI with key-release and pedal-aware references."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from collections import Counter
from statistics import mean
from quality_recovery import ORIGINAL, ROOT, TESTS, Clip, aggregate, evaluate, pairs, read
from worker import MODEL_PATH, load_model, midi_bytes


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def parse(path, seconds=None):
    argv = ["node", "tests/specialized_midi.mjs", str(path)]
    if seconds is not None:
        argv.append(str(seconds))
    return json.loads(subprocess.check_output(argv, cwd=ROOT))


def manifest():
    return {
        str(p.relative_to(ROOT)): digest(p)
        for p in [
            TESTS / "phase09c-protocol.md",
            TESTS / "phase09c-fixtures/manifest.json",
            TESTS / "phase09c-acoustic-manifest.json",
            TESTS / "phase09b-locked.json",
            ROOT / "ai/specialized_reference.py",
            TESTS / "phase09c-source.json",
            ROOT / "ai/specialized_score.py",
            TESTS / "specialized_midi.mjs",
        ]
    }


def clips():
    yield (
        "standard",
        "legacy",
        TESTS / "phase09-final.wav",
        TESTS / "phase09-final.mid",
        read(TESTS / "phase09-final.json")["events"],
        None,
    )
    yield (
        "challenge",
        "challenge",
        TESTS / "phase09b-challenges.wav",
        TESTS / "phase09b-challenges.mid",
        read(TESTS / "phase09b-challenges.json"),
        None,
    )
    for prefix, split, group in [("09b", "holdout", "old"), ("09c", "holdout", "new")]:
        folder = TESTS / f"phase{prefix}-fixtures"
        for x in read(folder / "manifest.json")["splits"][split]:
            base = folder / str(x["seed"])
            for ext, h in x["hashes"].items():
                assert digest(base.with_suffix(ext)) == h
            yield (
                str(x["seed"]),
                group,
                base.with_suffix(".wav"),
                base.with_suffix(".mid"),
                read(base.with_suffix(".json")),
                None,
            )
    for i, x in enumerate(read(TESTS / "phase09c-acoustic-manifest.json")):
        folder = Path(x["location"])
        wav = folder / "excerpt.wav"
        mid = folder / "source.mid"
        assert digest(wav) == x["wavSha256"] and digest(mid) == x["midiSha256"]
        yield f"acoustic{i}", "acoustic", wav, mid, None, 15


def score(truth, expected, actual):
    notes = actual["notes"]
    m = evaluate(truth, notes)
    indices = pairs(truth, notes)
    hits = [(t, notes[j]) for t, j in zip(truth, indices) if j >= 0]
    errs = [1000 * (p[1] - t[1]) for t, p in hits]
    m.update(
        mapping=indices,
        truth=truth,
        notes=notes,
        offsetMaeMs=mean(map(abs, errs)) if errs else None,
        offsetBiasMs=mean(errs) if errs else None,
        seconds=0,
        removed=0,
        velocityMae=mean(abs(t[3] - p[3]) for t, p in hits) if hits else None,
        groups={},
    )
    for tag in {t[4] for t in truth}:
        ids = [i for i, t in enumerate(truth) if t[4] == tag]
        m["groups"][tag] = [sum(indices[i] >= 0 for i in ids), len(ids)]
    m["sounding"] = evaluate([[t[0], t[5], *t[2:4]] for t in truth], [[p[0], p[5], *p[2:4]] for p in notes])
    m["pedal"] = {}
    for down in [True, False]:
        a = [[t, t + 0.1, 64, 1] for t, d in expected["edges"] if d == down]
        b = [[t, t + 0.1, 64, 1] for t, d in actual["edges"] if d == down]
        if a:
            m["pedal"]["down" if down else "up"] = evaluate(a, b)["onset"]
        else:
            m["pedal"]["down" if down else "up"] = {"tp": 0, "fp": len(b), "fn": 0}
    m["parserWarnings"] = actual["warnings"]
    return m


def main():
    lock = TESTS / "phase09c-locked.json"
    if "--lock" in sys.argv:
        assert not lock.exists()
        lock.write_text(json.dumps(manifest(), indent=2))
        return
    assert read(lock) == manifest(), "changed after freeze"
    session = load_model(MODEL_PATH)
    config = read(TESTS / "phase09b-locked.json")["config"]
    folder = TESTS / "phase09c-output"
    folder.mkdir(exist_ok=True)
    results = {}
    for name, group, wav, mid, tags, duration in clips():
        expected = parse(mid, duration)
        truth = expected["notes"]
        if tags:
            free = list(tags)
            for t in truth:
                # MIDI quantization can alter the order of simultaneous attacks.
                n = min((n for n in free if n[2] == t[2]), key=lambda n: abs(n[0] - t[0]))
                assert abs(n[0] - t[0]) < 0.002
                free.remove(n)
                t[4] = n[4] if len(n) > 4 else "key"
                # Phase 09 evaluator uses frozen authored seconds for the legacy fixture.
                t[0:2] = n[:2]
                if len(n) > 5:
                    t[5] = n[5]
                elif abs(t[5] - t[1]) < 0.002:
                    t[5] = t[1]
        clip = Clip(session, name, truth, wav)
        row = {}
        for provider, cfg in [("A", ORIGINAL), ("B", config), ("C", None)]:
            output = folder / f"{name}-{provider}.mid" if cfg is not None else folder / f"{name}-C" / "output.mid"
            if cfg is not None:
                notes = clip.score(cfg, True)["notes"]
                if notes:
                    output.write_bytes(midi_bytes(notes, len(clip.mono) / 22050))
            if output.exists():
                row[provider] = score(truth, expected, parse(output))
        results.setdefault(group, {})[name] = row
    aggregates = {}
    for group, items in results.items():
        aggregates[group] = {}
        for provider in "ABC":
            if not all(provider in row for row in items.values()):
                continue
            ms = [row[provider] for row in items.values()]
            ag = aggregate(ms)
            ag["velocityMae"] = sum(
                x["velocityMae"] * x["onset"]["tp"] for x in ms if x["velocityMae"] is not None
            ) / max(1, ag["onset"]["tp"])
            for key in ["down", "up"]:
                counts = Counter()
                for x in ms:
                    counts.update({k: x["pedal"][key][k] for k in ["tp", "fp", "fn"]})
                tp, fp, fn = [counts[k] for k in ["tp", "fp", "fn"]]
                ag[key] = {
                    **counts,
                    "precision": tp / (tp + fp) if tp + fp else None,
                    "recall": tp / (tp + fn) if tp + fn else None,
                    "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
                }
            ag["soundingOffsetF1"] = sum(2 * x["sounding"]["offset"]["tp"] for x in ms) / sum(
                2 * x["sounding"]["offset"]["tp"]
                + x["sounding"]["offset"]["fp"]
                + x["sounding"]["offset"]["fn"]
                for x in ms
            )
            aggregates[group][provider] = ag
    (TESTS / "phase09c-scores.json").write_text(
        json.dumps({"aggregate": aggregates, "pieces": results}, indent=2, allow_nan=False)
    )


if __name__ == "__main__":
    main()
