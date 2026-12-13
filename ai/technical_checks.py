"""Optional deterministic worker checks in the isolated inference environment."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
from worker import MODEL_PATH, ROOT, decode, extract, load_model, midi_bytes
from evaluate import DEFAULT


class TechnicalTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_decode_resource_limits_and_corruption(self):
        path = self.folder / "clip.wav"
        path.write_bytes(b"broken")
        with self.assertRaises(sf.LibsndfileError):
            decode(path)
        sf.write(path, np.zeros(301 * 8000), 8000)
        with self.assertRaisesRegex(ValueError, "limits"):
            decode(path)
        sf.write(path, np.zeros((800, 9)), 22050)
        with self.assertRaisesRegex(ValueError, "limits"):
            decode(path)

    def test_clipping_and_nonfinite(self):
        path = self.folder / "float.wav"
        sf.write(path, np.array([1.0, -0.1]), 22050, subtype="FLOAT")
        self.assertIn("clipping", decode(path)[1]["warnings"])
        sf.write(path, np.array([np.inf, np.nan]), 22050, subtype="FLOAT")
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            decode(path)

    def test_chunk_crossing_and_overlapping_notes(self):
        # In final score G3 spans consecutive windows and overlaps G4/B4.
        import struct

        truth = json.loads((ROOT / "tests/phase09-final.json").read_bytes())["events"]
        from worker import infer

        output = extract(
            infer(
                load_model(MODEL_PATH),
                decode(ROOT / "tests/phase09-final.wav")[0],
                lambda *a, **k: None,
            ),
            DEFAULT,
        )
        for ref in [n for n in truth if 9 <= n[0] <= 11]:
            self.assertEqual(sum(n[2] == ref[2] and abs(n[0] - ref[0]) <= 0.05 for n in output), 1)
        self.assertEqual(sum(n[2] == 55 and 9 < n[0] < 11 for n in output), 1)
        smf = midi_bytes(output, 14.9)
        self.assertEqual(struct.unpack(">HHH", smf[8:14]), (0, 1, 480))
        self.assertEqual(smf, (ROOT / "tests/phase09-inferred.mid").read_bytes())

    def test_invalid_weights_and_memory_cap(self):
        path = self.folder / "model"
        path.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "model_hash"):
            load_model(path)
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "from windows_limits import apply; apply(100*1024**2); bytearray(150*1024**2)",
            ],
            cwd=ROOT / "ai",
            capture_output=True,
            timeout=15,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(b"MemoryError", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
