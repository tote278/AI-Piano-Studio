"""Check decoded notes/CC64 against the actual SMF and generate comparison evidence."""

import json

from specialized_score import ROOT, TESTS, evaluate, pairs, parse, read


def events(folder):
    data = read(folder / "events.json")
    return sorted(
        [[n["onset_time"], n["offset_time"], n["midi_note"], n["velocity"]] for n in data["est_note_events"]]
    ), sorted(
        [
            [p[k], down]
            for p in data["est_pedal_events"]
            for k, down in [("onset_time", True), ("offset_time", False)]
        ]
    )


def cases():
    report = read(TESTS / "phase09c-scores.json")
    for group, entries in report["pieces"].items():
        for key, r in entries.items():
            yield group, key, r


def audit():
    er = {}
    for _group, key, _row in cases():
        folder = TESTS / "phase09c-output" / f"{key}-C"
        notes, edges = events(folder)
        midi = parse(folder / "output.mid")
        matched = pairs(notes, midi["notes"])
        assert all(i >= 0 for i in matched) and len(notes) == len(midi["notes"])
        error = max(abs(n[k] - midi["notes"][idx][k]) for n, idx in zip(notes, matched, strict=False) for k in (0, 1))
        velocity = max(abs(n[3] - midi["notes"][idx][3]) for n, idx in zip(notes, matched, strict=False))
        # Deduplicate redundant same-state CC events exactly as the production parser does.
        transitions = []
        state = False
        for t, down in edges:
            if down != state:
                transitions.append((t, down))
                state = down
        assert len(transitions) == len(midi["edges"])
        edgeErr = max([abs(x - a) for (x, s), (a, b) in zip(transitions, midi["edges"], strict=False) if s == b] or [0])
        assert all(s == b for (_, s), (_, b) in zip(transitions, midi["edges"], strict=False))
        assert error < 0.002 and edgeErr < 0.002 and velocity == 0 and not midi["warnings"]
        er[key] = {
            "notes": len(notes),
            "rawPedals": len(edges) // 2,
            "maxNoteDifferenceMs": 1000 * error,
            "maxCC64DifferenceMs": 1000 * edgeErr,
            "velocityDifference": velocity,
            "closed": not state,
        }
    source = next((ROOT / ".ai-piano-runtime").glob("piano_transcription_inference-*")) / "resources"
    ref = parse(source / "cut_liszt.mid")
    our = parse(TESTS / "phase09c-upstream/output.mid")
    score = evaluate(ref["notes"], our["notes"])
    score.pop("truthPitches", None)
    score.pop("detectedHistogram", None)
    er["liszt_reference"] = {
        "referenceCount": len(ref["notes"]),
        "actualCount": len(our["notes"]),
        "expectedEdges": len(ref["edges"]),
        "actualEdges": len(our["edges"]),
        "metrics": score,
    }
    (TESTS / "phase09c-midi-audit.json").write_text(json.dumps(er, indent=2))


if __name__ == "__main__":
    audit()
