"""Audit individual candidates after selection. Uses ground truth only for scoring."""

import numpy as np
from quality_recovery import TESTS, ORIGINAL, regression, get, read, write
from worker import MODEL_PATH, load_model, extract
from piano_post import envelopes
from note_creation import model_frames_to_time


def main():
    model = load_model(MODEL_PATH)
    locked = read(TESTS / "phase09b-locked.json")
    clips = [regression(model)] + get(model, "holdout")
    report = {}
    for clip in clips:
        frames, onsets = clip.out
        times = model_frames_to_time(len(frames))
        groups = {}
        spectral = envelopes(clip.mono, range(21, 109))
        for label, config in [("upstream", ORIGINAL), ("pianoClean", locked["config"])]:
            r = clip.score(config, True)
            trace = {(a, p): origin for a, b, p, origin in r["trace"]}

            def activations(a, b, p):
                i, j = np.clip(np.searchsorted(times, [a, b]), 0, len(times) - 1)
                band = frames[i : j + 1, p - 21]
                lo, hi = np.clip(
                    np.rint(np.asarray([a, b + 0.3]) * 22050 / 256).astype(int), 0, len(spectral[p]) - 1
                )
                amplitude = spectral[p][lo : hi + 1].sum(axis=1)
                return {
                    "partialEnvelopeHop": 256,
                    "partialEnvelopeStartSample": int(lo * 256),
                    "partialEnvelope": amplitude.tolist(),
                    "onsetActivation": float(onsets[i, p - 21]),
                    "frameStart": float(band[0]),
                    "frameEnd": float(band[-1]),
                    "frameMean": float(np.mean(band)),
                    "framePeak": float(band.max()),
                    "frameTrajectory": band.tolist(),
                }

            notes = []
            matched = {j: i for i, j in enumerate(r["mapping"]) if j >= 0}
            for j, n in enumerate(r["notes"]):
                a, b, p, v = n
                near = sorted(clip.truth, key=lambda x: abs(x[0] - a))[:4]
                i = matched.get(j)
                gt = clip.truth[i] if i is not None else None
                notes.append(
                    {
                        "type": "TP" if gt else "FP",
                        "event": n,
                        "duration": b - a,
                        "amplitude": v,
                        "origin": trace[int(np.searchsorted(times, a)), p],
                        **activations(a, b, p),
                        "keyOffsetErrorMs": 1000 * (b - gt[1]) if gt else None,
                        "soundingOffsetErrorMs": 1000 * (b - gt[5]) if gt and len(gt) > 5 else None,
                        "nearest": [{"truth": x, "dt": a - x[0], "semitones": p - x[2]} for x in near],
                    }
                )
            missing = []
            for i, truth in enumerate(clip.truth):
                if r["mapping"][i] >= 0:
                    continue
                start, end, pitch = truth[:3]
                neighbors = sorted(
                    (other for j, other in enumerate(clip.truth) if j != i),
                    key=lambda other: abs(other[0] - start),
                )[:4]
                missing.append(
                    {
                        "type": "FN",
                        "truth": truth,
                        "duration": end - start,
                        "origin": None,
                        "amplitude": None,
                        **activations(start, end, pitch),
                        "nearest": [
                            {"truth": other, "dt": start - other[0], "semitones": pitch - other[2]}
                            for other in neighbors
                        ],
                    }
                )
            groups[label] = {"detected": notes, "missed": missing}
        stats = {"reasons": []}
        extract(clip.out, {**locked["threshold"], "harmonic": True}, clip.mono, stats)
        groups["prototypeRemovals"] = stats
        report[clip.name] = groups
    write("note-audit", report)


if __name__ == "__main__":
    main()
