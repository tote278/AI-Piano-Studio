"""Optional network research benchmark; bounded HTTP ranges, no corpus installation."""

import base64
import csv
import hashlib
import io
import json
import os
import subprocess
import tempfile
import urllib.request
import wave
import zipfile
from pathlib import Path
from evaluate import DEFAULT, evaluate
from worker import MODEL_PATH, ROOT, run

BASE = "https://storage.googleapis.com/magentadata/datasets/maestro/v3.0.0/maestro-v3.0.0"


class RemoteZip(io.RawIOBase):
    def __init__(self):
        self.pos = 0
        self.bytes = 0
        self.size = 0
        self.read(1)

    def seek(self, offset, whence=0):
        self.pos = [0, self.pos, self.size][whence] + offset
        return self.pos

    def tell(self):
        return self.pos

    def seekable(self):
        return True

    def read(self, size=-1):
        if size < 0:
            size = self.size - self.pos
        if self.size:
            size = min(size, self.size - self.pos)
        if not size:
            return b""
        if size > 5000000 or self.bytes + size > 12000000:
            raise ValueError("range budget")
        last = self.pos + size - 1
        req = urllib.request.Request(
            BASE + ".zip?segment=" + str(self.pos) + "-" + str(last),
            headers={"Range": f"bytes={self.pos}-{last}"},
        )
        with urllib.request.urlopen(req, timeout=20) as f:
            if f.status != 206 or not f.headers["Content-Range"].startswith(f"bytes {self.pos}-{last}/"):
                raise ValueError("range refused")
            self.size = int(f.headers["Content-Range"].split("/")[-1])
            data = f.read(size)
        self.pos += len(data)
        self.bytes += len(data)
        return data


def main():
    with urllib.request.urlopen(BASE + ".csv", timeout=20) as r:
        record = next(
            row for row in csv.DictReader(io.StringIO(r.read(1600000).decode())) if row["split"] == "test"
        )
    remote = RemoteZip()
    with tempfile.TemporaryDirectory() as td, zipfile.ZipFile(remote) as archive:
        tmp = Path(td)
        name = "maestro-v3.0.0/"
        midi = archive.read(name + record["midi_filename"])
        with archive.open(name + record["audio_filename"]) as packed, wave.open(packed) as src:
            sr = src.getframerate()
            chunk = src.readframes(15 * sr)
            audio = tmp / "clip.wav"
            with wave.open(str(audio), "wb") as out:
                out.setparams(src.getparams())
                out.writeframes(chunk)
        runner = tmp / "parser.cjs"
        js = "import {parseMidi} from './frontend/src/midi/parser';const song=parseMidi(Uint8Array.from(Buffer.from(require('fs').readFileSync(0,'utf8'),'base64')));console.log(JSON.stringify(song.notes.filter(n=>n.start<15).map(n=>[n.start,Math.min(n.keyEnd,15),n.pitch,n.velocity])))"
        subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                "import {buildSync} from 'esbuild';buildSync({stdin:{contents:"
                + json.dumps(js)
                + ",resolveDir:process.cwd()},bundle:true,platform:'node',outfile:"
                + json.dumps(str(runner))
                + "})",
            ],
            check=True,
            cwd=ROOT,
        )
        truth = json.loads(subprocess.check_output(["node", str(runner)], input=base64.b64encode(midi)))
        pred = run(audio, MODEL_PATH, tmp, DEFAULT)
        report = {
            "dataset": "MAESTRO v3.0.0",
            "record": record,
            "segment": [0, 15],
            "license": "CC BY-NC-SA 4.0",
            "rangeBytes": remote.bytes,
            "pcmHash": hashlib.sha256(chunk).hexdigest(),
            "midiHash": hashlib.sha256(midi).hexdigest(),
            "notes": pred["count"],
            "truth": len(truth),
            **evaluate(truth, pred["events"]),
        }
        (ROOT / "tests/phase09-acoustic.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
