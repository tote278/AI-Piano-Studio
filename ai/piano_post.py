"""Optional piano-specific postprocessing. The control path returns upstream events unchanged."""

import numpy as np

RATE = 22050
HOP = 256


def envelopes(signal, pitches):
    """Track partial amplitudes in a Hann STFT. Bound temporary FFT memory for long audio."""
    size = 2048
    padded = np.pad(signal, (size // 2, size // 2))
    windows = np.lib.stride_tricks.sliding_window_view(padded, size)[::HOP]
    taper = np.hanning(size).astype(np.float32)
    bins = {}
    for p in set(pitches):
        fundamental = 440 * 2 ** ((p - 69) / 12)
        bins[p] = [
            int(round(fundamental * k * size / RATE)) for k in (1, 2, 3) if fundamental * k < RATE * 0.48
        ]
    result = {p: np.empty((len(windows), len(indices)), dtype=np.float32) for p, indices in bins.items()}
    for i in range(0, len(windows), 192):
        block = np.abs(np.fft.rfft(windows[i : i + 192] * taper, axis=1))
        for p, indices in bins.items():
            result[p][i : i + len(block)] = block[:, indices]
    return result


def refine_duration(note, frame, times, method, envelope, next_attack):
    start, end, pitch, _ = note
    a, b = np.searchsorted(times, [start, end])
    if b - a < 6:
        return end
    activation = frame[a : b + 1, pitch - 21]
    peak = np.percentile(activation, 90)
    # Require a sustained drop beyond the initial attack.
    below = activation < peak * 0.79
    offsets = np.flatnonzero(below[:-2] & below[1:-1] & below[2:])
    after = offsets[offsets > max(3, np.argmax(activation[: max(4, len(activation) // 2)]))]
    frame_end = times[a + after[0]] if len(after) else end
    if method == "activation" or envelope is None:
        return float(frame_end)
    # Fit an exponential free-decay plus a linear damper envelope. Unknown attack
    # gain, free-decay slope, release instant and release length vary by note.
    left = max(start + 0.058, end - 3)
    right = min(end + 0.52, next_attack - 0.025, (len(envelope) - 1) * HOP / RATE)
    axis = np.arange(int(np.ceil(left * RATE / HOP)), int(right * RATE / HOP), 2)
    if len(axis) < 10:
        return float(frame_end)
    x = axis * HOP / RATE - start
    bands = envelope[axis].astype(float)
    levels = np.percentile(bands[: max(4, len(axis) // 6)], 75, axis=0)
    weights = levels / (levels.sum() + 1e-9)
    y = np.log(np.maximum((bands / np.maximum(levels, 1e-8) * weights).sum(axis=1), 0.025))
    # After another pitch masks the partial or the level hits the noise floor,
    # those observations carry little information about the key release.
    w = np.clip((y + 3.5) / 1.9, 0.03, 1)
    xc = x - np.average(x, weights=w)
    denom = np.sum(w * xc * xc) + 1e-9
    candidates = np.arange(max(0.045, left - start - 0.12), end - start + 0.001, 0.02322)
    if not len(candidates):
        return float(frame_end)
    best = (np.inf, frame_end)
    for length in (0.25, 0.5, 0.8, 1.05):
        shape = np.log(np.clip(1 - np.maximum(0, x[None, :] - candidates[:, None]) / length, 0.025, 1))
        target = y - shape
        slope = np.clip((target @ (w * xc)) / denom, -5, 0.5)
        fit = np.average(target, axis=1, weights=w)[:, None] + slope[:, None] * xc
        loss = np.average(np.minimum((target - fit) ** 2, 0.9), axis=1, weights=w)
        j = int(np.argmin(loss))
        if loss[j] < best[0]:
            best = (loss[j], start + candidates[j])
    estimate = best[1] if best[0] < 0.18 else frame_end
    return float(np.clip(estimate, start + 0.035, end))


def harmonic_filter(notes, onsets, times, removed):
    keep = []
    for n in notes:
        a, b, p, v = n
        i = int(np.searchsorted(times, a))
        attack = float(np.max(onsets[max(0, i - 2) : i + 3, p - 21]))
        reject = False
        for lower in reversed(keep):
            if a - lower[0] > 0.045:
                break
            if p - lower[2] not in (12, 19, 24) or v >= lower[3] * 0.58:
                continue
            upstream = float(np.max(onsets[max(0, i - 2) : i + 3, lower[2] - 21]))
            if attack < 0.48 and attack < upstream * 0.68:
                reject = True
                if removed is not None:
                    removed.append(
                        {
                            "event": n,
                            "lower": lower,
                            "reason": "weak_coincident_partial",
                            "attack": attack,
                            "lowerAttack": upstream,
                        }
                    )
                break
        if not reject:
            keep.append(n)
    return keep


def postprocess(notes, frames, onsets, times, mono, settings, stats=None):
    count = len(notes)
    if settings.get("harmonic", False):
        notes = harmonic_filter(notes, onsets, times, None if stats is None else stats.get("reasons"))
    if stats is not None:
        stats.update(candidateCount=count, removedCount=count - len(notes))
    method = settings.get("release", "original")
    if method == "original" or not notes:
        return notes
    if method == "decay" and mono is None:
        raise ValueError("audio required for decay refinement")
    env = envelopes(mono, [n[2] for n in notes]) if method == "decay" else {}
    next_by_pitch = {}
    refined = []
    for n in reversed(notes):
        a, b, p, v = n
        following = next_by_pitch.get(p, float("inf"))
        end = refine_duration(n, frames, times, method, env.get(p), following)
        refined.append([a, min(end, following), p, v])
        next_by_pitch[p] = a
    return refined[::-1]
