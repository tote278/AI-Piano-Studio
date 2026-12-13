"""Offline research protocol. Only 'assess' reads the frozen holdout; tuning only reads dev/val."""

import argparse
import hashlib
import json
import time
from pathlib import Path
from collections import Counter

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching
from evaluate import DEFAULT, evaluate
from note_creation import model_frames_to_time
from worker import ROOT, MODEL_PATH, decode, extract, infer, load_model, midi_bytes

TESTS = ROOT / "tests"
DATA = TESTS / "phase09b-fixtures"
ORIGINAL = {
    **DEFAULT,
    "inferOnsets": True,
    "melodia": True,
    "energyTolerance": 11,
    "harmonic": False,
    "release": "original",
}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(name, value):
    (TESTS / ("phase09b-" + name + ".json")).write_text(json.dumps(value, indent=2, allow_nan=False))


def pairs(truth, notes):
    if not notes:
        return [-1] * len(truth)
    edge = [[a[2] == b[2] and abs(a[0] - b[0]) <= 0.05 for b in notes] for a in truth]
    return maximum_bipartite_matching(csr_matrix(edge), perm_type="column").tolist()


class Clip:
    def __init__(self, session, name, truth, path=None, mono=None):
        self.name = name
        self.truth = truth
        self.mono = mono if mono is not None else decode(path)[0]
        self.out = infer(session, self.mono, lambda *a, **k: None)

    def score(self, config, details=False):
        stats = {}
        trace = [] if details else None
        start = time.perf_counter()
        notes = extract(self.out, config, self.mono, stats, trace)
        elapsed = time.perf_counter() - start
        truth = self.truth
        score = evaluate(truth, notes)
        mapping = pairs(truth, notes)
        matched = [(truth[i], notes[j]) for i, j in enumerate(mapping) if j >= 0]
        diffs = [1000 * (b[1] - a[1]) for a, b in matched]
        score.update(
            offsetMaeMs=float(np.mean(np.abs(diffs))) if diffs else None,
            offsetBiasMs=float(np.mean(diffs)) if diffs else None,
            seconds=elapsed,
            removed=stats.get("removedCount", 0),
        )
        if details:
            score["notes"] = notes
            score["mapping"] = mapping
            score["truth"] = truth

            def group(label, indices):
                selected = [truth[i] for i in indices]
                if not selected:
                    return
                hits = sum(mapping[i] >= 0 for i in indices)
                score["groups"][label] = {
                    "truth": len(indices),
                    "matched": hits,
                    "recall": hits / len(indices),
                    "offsetMaeMs": float(
                        np.mean(
                            [
                                1000 * abs(notes[mapping[i]][1] - truth[i][1])
                                for i in indices
                                if mapping[i] >= 0
                            ]
                        )
                    )
                    if hits
                    else None,
                }

            score["groups"] = {}
            tags = {n[4] for n in truth if len(n) > 4}
            for tag in sorted(tags):
                group(tag, [i for i, n in enumerate(truth) if n[4] == tag])
            for label, lo, hi in [("bass", 21, 53), ("middle", 54, 71), ("high", 72, 108)]:
                group(label, [i for i, n in enumerate(truth) if lo <= n[2] <= hi])
                subset = [n for n in truth if lo <= n[2] <= hi]
                if subset:
                    score["groups"][label]["onset"] = evaluate(
                        subset, [n for n in notes if lo <= n[2] <= hi]
                    )["onset"]
            if all(len(n) > 5 for n in truth):
                effective = [[n[0], n[5], *n[2:4]] for n in truth]
                score["pedalAware"] = evaluate(effective, notes)
            score["trace"] = trace
        return score


def get(session, split):
    clips = []
    for item in read(DATA / "manifest.json")["splits"][split]:
        base = DATA / str(item["seed"])
        for ext, h in item["hashes"].items():
            if digest(base.with_suffix(ext)) != h:
                raise ValueError("fixture hash mismatch")
        clips.append(
            Clip(session, str(item["seed"]), read(base.with_suffix(".json")), base.with_suffix(".wav"))
        )
    return clips


def aggregate(rows):
    out = {}
    for key in ["onset", "offset"]:
        tp, fp, fn = [sum(r[key][k] for r in rows) for k in ("tp", "fp", "fn")]
        out[key] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": tp / max(1, tp + fp),
            "recall": tp / max(1, tp + fn),
            "f1": 2 * tp / max(1, 2 * tp + fp + fn),
            "macroF1": float(np.mean([r[key]["f1"] for r in rows])),
        }
    n = max(1, out["onset"]["tp"])
    for key in ("onsetMaeMs", "durationMaeMs", "offsetMaeMs", "offsetBiasMs"):
        out[key] = sum((r["onset"].get(key, r.get(key)) or 0) * r["onset"]["tp"] for r in rows) / n
    out["seconds"] = sum(r["seconds"] for r in rows)
    out["removed"] = sum(r["removed"] for r in rows)
    return out


def rank(entry):
    r = entry["aggregate"]
    rec = r["onset"]["recall"]
    return (
        rec >= 0.95,
        rec if rec < 0.95 else 1,
        r["onset"]["f1"] + 0.25 * r["offset"]["f1"] - 0.0002 * r["durationMaeMs"],
    )


def regression(session):
    truth = read(TESTS / "phase09-final.json")["events"]
    return Clip(session, "phase09", truth, TESTS / "phase09-final.wav")


def diagnostic(session):
    clip = regression(session)
    row = clip.score(ORIGINAL, True)
    frames, onsets = clip.out
    times = model_frames_to_time(len(frames))
    trace = {(a, p): (b, origin) for a, b, p, origin in row["trace"]}
    out = []
    for j, n in enumerate(row["notes"]):
        a, b, p, v = n
        i = int(np.searchsorted(times, a))
        end, origin = trace[i, p]
        near = sorted(clip.truth, key=lambda t: abs(t[0] - a))[:3]
        match = next((t for idx, t in enumerate(clip.truth) if row["mapping"][idx] == j), None)
        out.append(
            {
                "event": n,
                "duration": b - a,
                "origin": origin,
                "onsetActivation": float(onsets[i, p - 21]),
                "frameAtStart": float(frames[i, p - 21]),
                "frameAtEnd": float(frames[end, p - 21]),
                "frameActivation": frames[i : end + 1, p - 21].tolist(),
                "nearest": [{"truth": t, "dt": a - t[0], "interval": p - t[2]} for t in near],
                "match": match,
                "offsetErrorMs": (b - match[1]) * 1000 if match else None,
                "chunkDistanceMs": min(a % (36164 / 22050), (36164 / 22050) - a % (36164 / 22050)) * 1000,
            }
        )
    variants = {}
    for label, patch in [
        ("upstream", {}),
        ("noInferred", {"inferOnsets": False}),
        ("noMelodia", {"melodia": False}),
        ("frame55", {"frame": 0.55}),
        ("energy3", {"energyTolerance": 3}),
    ]:
        variants[label] = clip.score({**ORIGINAL, **patch}, True)
    pad = round(0.42 * 22050)
    delta = pad / 22050
    shifted = Clip(
        session,
        "padding",
        [[a + delta, b + delta, p, v] for a, b, p, v in clip.truth],
        mono=np.pad(clip.mono, (pad, 0)),
    )
    variants["shiftChunk"] = shifted.score(ORIGINAL, True)
    write(
        "diagnostic",
        {
            "events": out,
            "falseNegatives": [t for i, t in enumerate(clip.truth) if row["mapping"][i] < 0],
            "ablations": variants,
        },
    )


def search(session):
    dev = get(session, "development")
    val = get(session, "validation")
    records = []
    seen = {}

    def test(clips, group, c):
        key = (group, json.dumps(c, sort_keys=True))
        if key in seen:
            return seen[key]
        rows = [clip.score(c) for clip in clips]
        row = {
            "split": group,
            "config": c,
            "aggregate": aggregate(rows),
            "clips": dict(zip([clip.name for clip in clips], rows)),
        }
        records.append(row)
        seen[key] = row
        return row

    # Coarse full threshold plane with two recovery settings. Then vary duration,
    # inferred onsets and energy tolerance around the leading dev region.
    for onset in (0.4, 0.55, 0.7, 0.85):
        for frame in (0.25, 0.40, 0.55, 0.65):
            for melodia in (False, True):
                test(dev, "dev", {**ORIGINAL, "onset": onset, "frame": frame, "melodia": melodia})
    best = sorted(records, key=rank, reverse=True)[:3]
    for entry in best:
        for minimum in (60, 90, 150, 200):
            for tol in (3, 7, 11):
                for inferred in (False, True):
                    test(
                        dev,
                        "dev",
                        {
                            **entry["config"],
                            "minimumMs": minimum,
                            "energyTolerance": tol,
                            "inferOnsets": inferred,
                        },
                    )
    leaders = sorted(records, key=rank, reverse=True)[:4]
    for entry in leaders:
        for shift in (-0.05, 0.05):
            test(dev, "dev", {**entry["config"], "onset": round(entry["config"]["onset"] + shift, 2)})
    shortlist = sorted(records, key=rank, reverse=True)[:4]
    base_val = [test(val, "val", e["config"]) for e in shortlist]
    best_threshold = max(base_val, key=rank)["config"]
    tuned = test(val, "val", best_threshold)
    harmonic = test(val, "val", {**best_threshold, "harmonic": True})
    use_harmonic = (
        harmonic["aggregate"]["onset"]["f1"] > tuned["aggregate"]["onset"]["f1"]
        and harmonic["aggregate"]["onset"]["recall"] >= tuned["aggregate"]["onset"]["recall"] - 0.01
    )
    finalists = [
        test(val, "val", {**best_threshold, "harmonic": use_harmonic, "release": m})
        for m in ("original", "activation", "decay")
    ]
    config = max(finalists, key=rank)["config"]
    for group, clips in [("dev", dev), ("val", val)]:
        for c in (ORIGINAL, best_threshold, {**best_threshold, "harmonic": True}, config):
            test(clips, group, c)
    write("sweep", records)
    # Persist exact algorithms and thresholds before opening any holdout audio.
    write(
        "locked",
        {
            "config": config,
            "threshold": best_threshold,
            "manifest": digest(DATA / "manifest.json"),
            "protocol": digest(TESTS / "phase09b-protocol.md"),
            "code": {
                n: digest(ROOT / "ai" / n)
                for n in ["piano_post.py", "quality_recovery.py", "note_creation.py", "worker.py"]
            },
            "shortlist": [e["config"] for e in shortlist],
            "decision": {
                "harmonic": use_harmonic,
                "threshold": tuned["aggregate"],
                "suppression": harmonic["aggregate"],
                "durations": [e["aggregate"] for e in finalists],
            },
        },
    )
    print("locked", config, flush=True)


def assess(session):
    lock = read(TESTS / "phase09b-locked.json")
    assert all(digest(ROOT / "ai" / n) == h for n, h in lock["code"].items())
    assert (
        digest(DATA / "manifest.json") == lock["manifest"]
        and digest(TESTS / "phase09b-protocol.md") == lock["protocol"]
    )
    c = lock["config"]
    fixture = regression(session)
    output = {}
    for group, clips in [
        ("regression", [fixture]),
        ("development", get(session, "development")),
        ("validation", get(session, "validation")),
        ("holdout", get(session, "holdout")),
    ]:
        output[group] = {}
        for label, config in [
            ("original", ORIGINAL),
            ("threshold", lock["threshold"]),
            ("harmonic", {**lock["threshold"], "harmonic": True}),
            ("pianoClean", c),
        ]:
            rows = [cl.score(config, True) for cl in clips]
            output[group][label] = {
                "aggregate": aggregate(rows),
                "clips": dict(zip([cl.name for cl in clips], rows)),
            }
            if group == "regression" and label in ("original", "pianoClean"):
                (TESTS / ("phase09b-" + label + ".mid")).write_bytes(
                    midi_bytes(rows[0]["notes"], len(fixture.mono) / 22050)
                )
    write("scores", output)
    hold = output["holdout"]
    h = hold["pianoClean"]["aggregate"]
    f = output["regression"]["pianoClean"]["aggregate"]

    def tagged(label, tag):
        groups = [r["groups"][tag] for r in hold[label]["clips"].values()]
        return sum(g["matched"] for g in groups) / sum(g["truth"] for g in groups)

    checks = {
        "legacyOnset": f["onset"]["f1"] >= 0.90,
        "holdoutOnset": h["onset"]["f1"] >= 0.90,
        "holdoutRecall": h["onset"]["recall"] >= 0.95,
        "legacyDuration": f["durationMaeMs"] <= 222.649,
        "legacyOffset": f["offset"]["f1"] > output["regression"]["original"]["aggregate"]["offset"]["f1"],
        "holdoutOffset": h["offset"]["f1"] > hold["original"]["aggregate"]["offset"]["f1"],
    }
    for tag in ("octave", "repeat"):
        value = tagged("pianoClean", tag)
        checks[tag] = value >= 0.90 and value >= tagged("original", tag) - 0.05
    write("quality-gate", checks)
    print(checks, flush=True)
    return all(checks.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["diagnose", "search", "assess"])
    action = parser.parse_args().action
    session = load_model(MODEL_PATH)
    if action == "diagnose":
        diagnostic(session)
    if action == "search":
        search(session)
    if action == "assess":
        raise SystemExit(not assess(session))
