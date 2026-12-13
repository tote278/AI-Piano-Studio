"""Select untouched performances that are test-only in both MAESTRO editions."""

import csv
import hashlib
import io
import json
import tempfile
import urllib.request
import wave
import zipfile
from pathlib import Path
from acoustic_check import BASE, RemoteZip

ROOT = Path(__file__).resolve().parents[1]


def rows(url):
    with urllib.request.urlopen(url, timeout=45) as response:
        return list(csv.DictReader(io.StringIO(response.read().decode())))


def main():
    out = Path(tempfile.gettempdir()) / "piano-phase09c-maestro"
    out.mkdir(exist_ok=True)
    v2 = rows(BASE.replace("v3.0.0", "v2.0.0") + ".csv")
    v3 = rows(BASE + ".csv")
    old = json.loads((ROOT / "tests/phase09b-acoustic.json").read_text())
    splits = {r["midi_filename"]: r["split"] for r in v2}
    chosen = [
        r
        for r in v3
        if r["split"] == "test"
        and splits.get(r["midi_filename"]) == "test"
        and r["audio_filename"] not in old
    ]
    assert len(chosen) >= 3
    report = []
    for i, r in enumerate(chosen[:3]):
        folder = out / str(i)
        folder.mkdir(exist_ok=True)
        with zipfile.ZipFile(RemoteZip()) as archive:
            midi = archive.read("maestro-v3.0.0/" + r["midi_filename"])
            with archive.open("maestro-v3.0.0/" + r["audio_filename"]) as f, wave.open(f) as src:
                frames = src.readframes(15 * src.getframerate())
                with wave.open(str(folder / "excerpt.wav"), "wb") as dst:
                    dst.setparams(src.getparams())
                    dst.writeframes(frames)
        (folder / "source.mid").write_bytes(midi)
        report.append(
            dict(
                metadata=r,
                splitV2=splits[r["midi_filename"]],
                start=0,
                seconds=15,
                location=str(folder),
                midiSha256=hashlib.sha256(midi).hexdigest(),
                wavSha256=hashlib.sha256((folder / "excerpt.wav").read_bytes()).hexdigest(),
                license="CC BY-NC-SA 4.0",
            )
        )
    (ROOT / "tests/phase09c-acoustic-manifest.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
