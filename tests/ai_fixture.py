"""Frozen scores; final and preset-development pieces have disjoint sequences."""

import base64
import json
import subprocess
import sys
import wave
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ai.worker import midi_bytes  # noqa: E402
from scripts.browser_test import BrowserTests  # noqa: E402


def scores():
    final = []

    def chord(start, length, pitches):
        final.extend([[start, start + length, p, 0.78] for p in pitches])

    for i, p in enumerate([36, 48, 60, 72, 84]):
        chord(0.35 + i * 0.64, 0.46, [p])
    for i, p in enumerate([62, 65, 69, 67, 64, 62, 60, 59]):
        chord(3.65 + i * 0.39, 0.32, [p])
    chord(7, 0.8, [48, 52, 55])
    chord(8.02, 0.84, [50, 53, 57])
    chord(9.16, 1.8, [55])
    chord(9.76, 0.62, [67])
    chord(10.53, 0.54, [71])
    for i in range(5):
        chord(11.4 + i * 0.30, 0.20, [64])
    chord(13.1, 1.2, [60, 64, 67])
    tuning = [
        [0.3 + i * 0.55, 0.67 + i * 0.55, p, 0.7] for i, p in enumerate([52, 59, 63, 66, 70, 73, 68, 61])
    ]
    return {"final": final, "tuning": tuning}


def render(page, midi):
    return page.evaluate(
        "async s=>(await import('/__tests/ai-render.js')).render(s)", base64.b64encode(midi).decode()
    )


def prepare(page, folder):
    module = folder / "render.js"
    subprocess.run(
        [
            "node",
            "--input-type=module",
            "-e",
            "import {buildSync} from 'esbuild'; buildSync({entryPoints:['tests/ai_audio_harness.ts'],bundle:true,format:'esm',outfile:"
            + json.dumps(str(module))
            + "});",
        ],
        cwd=ROOT,
        check=True,
    )
    page.route(
        "**/__tests/ai-render.js",
        lambda route: route.fulfill(path=module, content_type="application/javascript"),
    )
    for name, events in scores().items():
        mid = midi_bytes(events, max(n[1] for n in events) + 0.2)
        result = render(page, mid)
        frozen = ROOT / "tests" / ("phase09-" + name)
        base = folder / name
        base.with_suffix(".mid").write_bytes(mid)
        with wave.open(str(base.with_suffix(".wav")), "wb") as f:
            f.setparams((2, 2, 44100, 0, "NONE", "not compressed"))
            f.writeframes(base64.b64decode(result.pop("pcm")))
        base.with_suffix(".json").write_text(json.dumps({"events": events, **result}, indent=2))
        assert base.with_suffix(".mid").read_bytes()==frozen.with_suffix(".mid").read_bytes()
        with wave.open(str(base.with_suffix(".wav"))) as rendered, wave.open(str(frozen.with_suffix(".wav"))) as old:
            assert rendered.getparams()==old.getparams()
            x=array("h",rendered.readframes(rendered.getnframes()))
            y=array("h",old.readframes(old.getnframes()))
            maximum=max(abs(a-b) for a,b in zip(x,y,strict=True))
            print(name,"max PCM delta (int16)",maximum)
            assert maximum<=1
        assert json.loads(frozen.with_suffix(".json").read_bytes())["events"]==events
        assert result["rms"] > 0.001 and len(events) == result["notes"]

    # Separate technical challenge. Every isolated passage leaves time for the damper tail.
    groups = [
        ("singleC3", [(0, 0.55, 48, 0.78)]),
        ("octave", [(0, 0.58, 48, 0.76), (0, 0.58, 60, 0.76)]),
        ("staggered", [(0, 0.75, 48, 0.80), (0.14, 0.62, 60, 0.76)]),
        ("twelfth", [(0, 0.65, 48, 0.75), (0, 0.65, 67, 0.78)]),
        ("doubleOctave", [(0, 0.65, 48, 0.79), (0, 0.65, 72, 0.72)]),
        ("softUpper", [(0, 0.78, 48, 0.88), (0, 0.62, 60, 0.42)]),
        ("independentAttack", [(0, 1.25, 48, 0.85), (0.64, 1.12, 60, 0.65)]),
        ("repeated", [(0, 0.14, 64, 0.75), (0.27, 0.42, 64, 0.8), (0.54, 0.68, 64, 0.78)]),
    ]
    events = [
        [2.6 * i + a, 2.6 * i + b, p, v, tag] for i, (tag, ns) in enumerate(groups) for a, b, p, v in ns
    ]
    mid = midi_bytes([n[:4] for n in events], 21)
    data = render(page, mid)
    assert data["notes"] == len(events)
    base = ROOT / "tests/phase09b-challenges"
    base.with_suffix(".json").write_text(json.dumps(events))
    base.with_suffix(".mid").write_bytes(mid)
    with wave.open(str(base.with_suffix(".wav")), "wb") as f:
        f.setparams((2, 2, 44100, 0, "NONE", "not compressed"))
        f.writeframes(base64.b64decode(data["pcm"]))


if __name__ == "__main__":
    import tempfile

    try:
        BrowserTests.factory = "tests.ai_offline_app:create_app"
        BrowserTests.setUpClass()
        with tempfile.TemporaryDirectory() as folder:
            page = BrowserTests.browser.new_page()
            page.goto(BrowserTests.url)
            prepare(page, Path(folder))
    finally:
        BrowserTests.doClassCleanups()
