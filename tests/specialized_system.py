"""End-to-end use of research MIDI through the production library and piano."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import browser_test  # noqa: E402

TESTS = ROOT / "tests"
PY = ROOT / ".ai-piano-env/Scripts/python.exe"
REFERENCE = ROOT / "ai/specialized_reference.py"


class Worker(unittest.TestCase):
    def test_checkpoint_errors(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            for folder in ["ai", "tests", ".ai-piano-runtime"]:
                (base / folder).mkdir()
            for p in [REFERENCE, ROOT / "ai/windows_limits.py"]:
                (base / "ai" / p.name).write_bytes(p.read_bytes())
            spec = json.loads((TESTS / "phase09c-source.json").read_text())
            (base / "tests/phase09c-source.json").write_text(json.dumps(spec))
            for exists in [False, True]:
                if exists:
                    (base / ".ai-piano-runtime" / spec["checkpoint"]["key"]).write_bytes(b"corrupt")
                r = subprocess.run(
                    [str(PY), str(base / "ai" / REFERENCE.name), "unused.wav", str(base / "out")],
                    capture_output=True,
                    timeout=20,
                )
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(b"checkpoint hash mismatch" if exists else b"FileNotFoundError", r.stdout)
                self.assertFalse((base / "out/output.mid").exists())

    def test_cpu_runtime_rejects_cuda(self):
        with tempfile.TemporaryDirectory() as td:
            r = subprocess.run(
                [str(PY), str(REFERENCE), str(TESTS / "phase09-final.wav"), td, "--device", "cuda"],
                capture_output=True,
                timeout=40,
            )
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(b"CUDA unavailable", r.stdout)


class Playback(browser_test.BrowserTests):
    factory = "tests.ai_offline_app:create_app"

    def test_research_midi(self):
        p = self.page
        def button(name):
            return p.get_by_role("button", name=name, exact=True)
        midi = TESTS / "phase09c-output/standard-C/output.mid"
        actual = hashlib.sha256(midi.read_bytes()).hexdigest()
        button("Thư viện").click()
        p.locator("input[type=file]").set_input_files(
            {"name": "piano-09c.mid", "mimeType": "audio/midi", "buffer": midi.read_bytes()}
        )
        expect(p.locator(".lib-detail h2")).to_have_text("piano-09c.mid")
        song = next(
            r
            for r in p.request.get(self.url + "/api/library/songs").json()["items"]
            if r["title"] == "piano-09c.mid"
        )
        self.assertEqual(song["id"], actual)
        p.get_by_label("Mở bằng chế độ").select_option("falling")
        button("Mở trong Studio").click()
        expect(p.locator(".falling-canvas")).to_be_visible()
        p.get_by_text("Tùy chọn luyện", exact=True).click()
        p.get_by_label("Tiếng mẫu phần luyện").check()
        p.get_by_text("Tùy chọn luyện", exact=True).click()
        p.wait_for_function("window.__audioRms()>.0001")
        before = p.evaluate("window.__audioRms()")
        # A real bounded CPU process runs alongside the sampler, then the user cancels.
        with tempfile.TemporaryDirectory() as td:
            child = subprocess.Popen(
                [sys._base_executable, str(REFERENCE), str(TESTS / "phase09-final.wav"), td],
                env={**os.environ, "__PYVENV_LAUNCHER__": str(PY)},
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            try:
                self.assertTrue(any('"stage": "decoded"' in line for line in child.stdout))
                p.keyboard.down("a")
                p.wait_for_function("window.__audioRms()>.0001")
                manual = p.evaluate("window.__audioRms()")
                p.keyboard.up("a")
                self.assertIsNone(child.poll())
            finally:
                child.kill()
                child.wait(timeout=10)
                child.stdout.close()
            self.assertFalse((Path(td) / "output.mid").exists())
        button("Thư viện").click()
        p.locator(".lib-row").filter(has_text="piano-09c.mid").first.click()
        p.get_by_label("Mở bằng chế độ").select_option("wait")
        button("Mở trong Studio").click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state", "waiting")
        button("Bắt đầu Game").click()
        expect(p.get_by_test_id("practice-result")).to_be_visible(timeout=45000)
        saved = p.request.get(self.url + "/api/sessions").json()[0]
        self.assertEqual(actual, saved["fingerprint"])
        (TESTS / "phase09c-playback.json").write_text(
            json.dumps(
                dict(
                    midi=actual,
                    fallingRms=before,
                    concurrentManualRms=manual,
                    cancelledExit=child.returncode,
                    game=saved["fingerprint"],
                    errors=self.errors,
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
