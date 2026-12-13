"""Compare CPU tensors and note events to Spotify's pinned regression fixture."""

import sys
import json
import hashlib
from pathlib import Path
import numpy as np
from worker import MODEL_PATH, decode, load_model, infer, extract, ROOT


def verify(folder):
    hashes = {
        "vocadito_10.wav": "0978bde1c130ae26a9cfcd90012f12fdaf9877bbe45cf21c5237ba7ac9b8703b",
        "vocadito_10/model_output.npz": "45bf29f260cd37db50a198fb9897e6c6c1b21454f22424a3b527345422260a1b",
        "vocadito_10/note_events.npz": "1766c000d40c6f1bf6230200ba83a07ce41bef46a0aacfdd2fb8bb141946447a",
    }
    for name, h in hashes.items():
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == h
    mono, metadata = decode(folder / "vocadito_10.wav")
    reference = np.load(folder / "vocadito_10/model_output.npz", allow_pickle=True)["arr_0"].item()
    actual = infer(load_model(MODEL_PATH), mono, lambda *a, **k: None, True)
    errors = {}
    for name, tensor in zip(["note", "onset", "contour"], actual, strict=True):
        diff = abs(reference[name] - tensor)
        errors[name] = {"shape": list(tensor.shape), "max": float(diff.max()), "mean": float(diff.mean())}
    notes = extract(actual, dict(onset=0.5, frame=0.3, minimumMs=127.7, low=None, high=None))
    expected = sorted(
        [
            list(map(float, row[:4]))
            for row in np.load(folder / "vocadito_10/note_events.npz", allow_pickle=True)["arr_0"]
        ]
    )
    report = {
        "audio": metadata,
        "hashes": hashes,
        "tensors": errors,
        "referenceCount": len(expected),
        "actualCount": len(notes),
        "eventMaxDifference": np.max(abs(np.array(expected) - np.array(notes)), axis=0).tolist()
        if len(expected) == len(notes)
        else None,
    }
    print(json.dumps(report))
    (ROOT / "tests/phase09b-reference.json").write_text(json.dumps(report, indent=2))
    assert (
        len(expected) == len(notes)
        and max(report["eventMaxDifference"]) < 0.0001
        and all(e["max"] < 0.0001 for e in errors.values())
    )


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
