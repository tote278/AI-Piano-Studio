"""Opt-in Phase 09 acceptance. All applications and SQLite files are temporary."""

import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio import transcription as trans  # noqa: E402
from backend.studio.db import initialize  # noqa: E402
from backend.studio.storage import Store  # noqa: E402
from scripts import browser_test  # noqa: E402

TESTS = ROOT / "tests"
HEADERS = {"X-Studio-Library": "1"}


def long_wav():
    data = io.BytesIO()
    with wave.open(str(TESTS / "phase09-final.wav")) as src, wave.open(data, "wb") as out:
        out.setparams(src.getparams())
        chunk = src.readframes(src.getnframes())
        for _ in range(12):
            out.writeframes(chunk)
    return data.getvalue()


def write(name, value):
    (TESTS / ("phase09b-" + name + ".json")).write_text(json.dumps(value, indent=2), "utf8")


def until(read, condition, seconds=25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        val = read()
        if condition(val):
            return val
        time.sleep(0.015)
    raise AssertionError(str(val)[:1200])


class WorkerTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = Store(folder / "studio.sqlite3")
        initialize(self.store.path)
        self.store.setup()
        self.jobs = trans.Transcriptions(self.store)
        self.jobs.start()
        self.addCleanup(self.jobs.close)
        part = folder / "source.wav"
        part.write_bytes(long_wav())
        self.source = self.store.add(part, "long.wav")["id"]

    def launch(self):
        j = self.jobs.submit(trans.Start(source=self.source))
        until(lambda: self.jobs.row(j["id"]), lambda j: j["state"] == "running")
        return j["id"], self.jobs.children[j["id"]]

    def test_cancel_live_and_queued(self):
        key, child = self.launch()
        queued = self.jobs.submit(trans.Start(source=self.source, force=True))
        self.assertEqual(self.jobs.cancel(queued["id"])["state"], "cancelled")
        self.jobs.cancel(key)
        until(lambda: self.jobs.row(key), lambda j: j["state"] == "cancelled")
        self.assertIsNotNone(child.poll())
        self.assertFalse((self.jobs.root / key).exists())
        self.assertTrue(self.store.file(self.source).is_file())
        write(
            "cancel",
            {
                "pid": child.pid,
                "exit": child.returncode,
                "state": "cancelled",
                "queueCancelled": True,
                "sourceRetained": True,
            },
        )

    def test_cancel_during_postprocessing(self):
        # Acknowledge the real stage only after the real worker emitted it.
        job = self.jobs.submit(trans.Start(source=self.source))
        key = job["id"]
        until(lambda: self.jobs.row(key), lambda r: r["state"] == "postprocessing")
        child = self.jobs.children[key]
        self.jobs.cancel(key)
        until(lambda: self.jobs.row(key), lambda r: r["state"] == "cancelled")
        self.assertIsNotNone(child.poll())
        self.assertFalse((self.jobs.root / key).exists())

    def test_crash_and_timeout(self):
        key, child = self.launch()
        child.kill()
        error = until(lambda: self.jobs.row(key), lambda j: j["state"] == "failed")["error"]
        self.assertTrue(error)
        with patch.object(trans, "WORKER_TIMEOUT", 0.05):
            j = self.jobs.submit(trans.Start(source=self.source))
            failed = until(lambda: self.jobs.row(j["id"]), lambda j: j["state"] == "failed")
        self.assertEqual(failed["error"], "timeout")

    def test_validated_cache_corruption_and_deletion(self):
        p = self.store.temp / "clip.part"
        p.write_bytes((TESTS / "phase09-final.wav").read_bytes())
        source = self.store.add(p, "clip.wav")["id"]
        request = trans.Start(source=source)
        j = self.jobs.submit(request)
        key = j["id"]
        done = until(lambda: self.jobs.row(key), lambda j: j["state"] in trans.TERMINAL)
        self.assertEqual(done["state"], "completed", done)
        self.assertEqual(self.jobs.submit(request)["id"], key)
        saved = self.jobs.save(key)
        self.assertEqual(saved["id"], done["output"])
        self.assertEqual(saved["audioSource"], source)
        (self.jobs.root / key / "output.mid").write_bytes(b"corrupted")
        new = self.jobs.submit(request)
        self.assertNotEqual(new["id"], key)
        until(lambda: self.jobs.row(new["id"]), lambda j: j["state"] in trans.TERMINAL)
        self.store.delete(source)
        self.jobs.delete(key)
        self.assertTrue(self.store.file(saved["id"]).is_file())
        self.assertTrue(self.jobs.output(new["id"]).is_file())


class InterfaceTests(browser_test.BrowserTests):
    factory = "tests.ai_offline_app:create_app"

    def test_ai_workflow(self):
        p = self.page
        external = []
        p.route(
            "**/*",
            lambda r: r.continue_()
            if r.request.url.startswith(self.url + "/")
            else (external.append(r.request.url), r.abort()),
        )

        def button(name):
            return p.get_by_role("button", name=name, exact=True)

        button("Audio → MIDI").click()
        expect(p.get_by_role("heading",name="Chuyển âm thanh thành MIDI")).to_be_visible()
        p.locator(".ai-studio input[type=file]").set_input_files(TESTS / "phase09-final.wav")
        run = button("Phân tích âm thanh")
        expect(run).to_be_enabled()
        p.get_by_label("Bộ ngưỡng").select_option(label="Piano solo · Piano Clean")
        run.click()
        preview = button("B · Nghe MIDI AI")
        expect(preview).to_be_visible(timeout=20000)
        p.screenshot(path=TESTS / "phase09b-studio.png", full_page=True)
        jobs = p.request.get(self.url + "/api/ai/jobs").json()
        job = jobs[0]
        self.assertEqual(job["state"], "completed")
        locked = json.loads((TESTS / "phase09b-locked.json").read_bytes())["config"]
        self.assertEqual(job["settings"], {k: v for k, v in locked.items() if k != "harmonic"})
        self.assertEqual(
            job["output"], hashlib.sha256((TESTS / "phase09b-pianoClean.mid").read_bytes()).hexdigest()
        )
        preview.click()
        p.wait_for_function("window.__audioRms()>.0001")
        rms = p.evaluate("window.__audioRms()")
        button("A · Nghe bản gốc").click()
        p.wait_for_function("!document.querySelector('audio').paused")
        expect(preview).to_be_visible()
        preview.click()
        self.assertTrue(p.locator("audio").evaluate("e=>e.paused"))
        button("Lưu vào thư viện").click()
        expect(p.get_by_text("Đã lưu MIDI vào thư viện.", exact=True)).to_be_visible()
        asset = p.request.get(self.url + "/api/library/assets/" + job["output"]).body()
        self.assertEqual(hashlib.sha256(asset).hexdigest(), job["output"])
        run.click()
        expect(p.get_by_text("Đã dùng kết quả đã kiểm tra.", exact=True)).to_be_visible()
        p.get_by_label("Bộ ngưỡng").select_option("1")
        button("Chạy lại AI").click()
        expect(p.locator(".ai-history .lib-row")).to_have_count(2)
        expect(preview).to_be_visible(timeout=20000)
        p.reload()
        button("Audio → MIDI").click()
        expect(preview).to_be_visible()
        button("English").click()
        expect(button("Open in Studio")).to_be_visible()
        button("Fullscreen").click()
        expect(button("Exit fullscreen")).to_be_visible()
        button("Exit fullscreen").click()
        p.set_viewport_size({"width": 360, "height": 780})
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        p.set_viewport_size({"width": 1366, "height": 768})
        button("Tiếng Việt").click()
        p.get_by_label("Chế độ Studio").select_option("auto")
        button("Mở trong Studio").click()
        p.wait_for_function("window.__audioRms()>.0001")
        button("Audio → MIDI").click()
        expect(preview).to_be_visible()
        p.get_by_label("Chế độ Studio").select_option("falling")
        button("Mở trong Studio").click()
        expect(p.locator(".falling-canvas")).to_be_visible()
        p.get_by_text("Tùy chọn luyện", exact=True).click()
        p.get_by_label("Tiếng mẫu phần luyện").check()
        p.get_by_text("Tùy chọn luyện", exact=True).click()
        # The short score may have already ended while the reference setting was changed.
        button("Dừng").click()
        button("Phát nhạc").click()
        p.wait_for_function("window.__audioRms()>.0001")
        url = self.url + "/api"
        longsource = p.request.post(
            url + "/library/import?name=concurrent.wav", data=long_wav(), headers=HEADERS
        ).json()["id"]

        def launch():
            return p.request.post(
                url + "/ai/jobs", data={"source": longsource, "force": True}, headers=HEADERS
            ).json()["id"]

        longjob = launch()
        until(lambda: p.request.get(url + "/ai/jobs/" + longjob).json(), lambda j: j["state"] == "running")
        p.keyboard.down("a")
        intervals = p.evaluate("""async()=>{const times=[],rms=[],health=[];let last=performance.now();
           const monitor=(async()=>{for(let i=0;i<8;i++){const t=performance.now();if(!(await fetch('/api/health')).ok)throw Error('health');health.push(performance.now()-t);await new Promise(r=>setTimeout(r,35))}})();
           for(let i=0;i<35;i++){await new Promise(requestAnimationFrame);const now=performance.now();times.push(now-last);last=now;rms.push(window.__audioRms())}
           await monitor;return {frames:times,rms,health}}""")
        p.keyboard.up("a")
        self.assertGreater(max(intervals["rms"]), 0.0001)
        button("Audio → MIDI").click()
        p.locator(".ai-history .lib-row").filter(has_text="concurrent.wav").first.click()
        expect(button("Hủy")).to_be_visible()
        button("Hủy").click()
        expect(button("Thử lại")).to_be_visible(timeout=20000)
        button("Thử lại").click()
        expect(p.locator(".ai-history .lib-row").filter(has_text="concurrent.wav")).to_have_count(2)
        button("Thư viện").click()
        expect(p.get_by_role("heading", name="Thư viện nhạc")).to_be_visible()
        button("Audio → MIDI").click()
        p.locator(".ai-history .lib-row").filter(has_text="phase09-final.wav").last.click()
        button("Học ngay").click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state", "waiting", timeout=10000)
        game_job = launch()
        until(lambda: p.request.get(url + "/ai/jobs/" + game_job).json(), lambda j: j["state"] == "running")
        button("Bắt đầu Game").click()
        expect(p.get_by_test_id("practice-result")).to_be_visible(timeout=30000)
        session = p.request.get(url + "/sessions").json()[0]
        self.assertEqual(session["fingerprint"], job["output"])
        practice_job = launch()
        until(
            lambda: p.request.get(url + "/ai/jobs/" + practice_job).json(), lambda j: j["state"] == "running"
        )
        button("Bắt đầu Practice").click()
        expect(p.get_by_test_id("practice-result")).to_be_visible(timeout=30000)
        button("Audio → MIDI").click()
        p.locator("input[type=file]").set_input_files(
            {"name": "bad.wav", "mimeType": "audio/wav", "buffer": b"bad"}
        )
        expect(p.get_by_role("alert")).to_be_visible()
        p.locator("input[type=file]").set_input_files(TESTS / "phase09-final.mp3")
        expect(p.locator("audio")).to_have_attribute(
            "src",
            "/api/library/assets/" + hashlib.sha256((TESTS / "phase09-final.mp3").read_bytes()).hexdigest(),
        )
        run.click()
        expect(preview).to_be_visible(timeout=20000)
        self.assertFalse(external)
        write(
            "browser",
            {
                "release": self.browser.version,
                "external": external,
                "previewRms": rms,
                "output": job["output"],
                "gameFingerprint": session["fingerprint"],
                "mp3": True,
                "cache": True,
                "cancelRetry": True,
                "frameP95ms": sorted(intervals["frames"])[33],
                "healthP95ms": max(intervals["health"]),
                "silentWindows": sum(v < 1e-6 for v in intervals["rms"]),
                "samples": intervals,
            },
        )


class MissingTests(browser_test.BrowserTests):
    factory = "tests.ai_offline_app:create_app"

    @classmethod
    def setUpClass(cls):
        missing = tempfile.TemporaryDirectory()
        cls.addClassCleanup(missing.cleanup)
        with patch.dict(os.environ, {"PIANO_AI_HOME": missing.name}):
            super().setUpClass()

    def test_model_setup_is_explicit(self):
        self.page.get_by_role("button", name="Audio → MIDI").click()
        expect(self.page.get_by_role("button", name="Thiết lập AI", exact=False)).to_be_visible()
        expect(self.page.get_by_role("button", name="Phân tích âm thanh")).to_be_disabled()
        status = self.page.request.get(self.url + "/api/ai/status").json()
        self.assertFalse(status["ready"] or status["installing"])


if __name__ == "__main__":
    suite = unittest.TestSuite(
        [
            unittest.defaultTestLoader.loadTestsFromTestCase(WorkerTests),
            InterfaceTests("test_ai_workflow"),
            MissingTests("test_model_setup_is_explicit"),
        ]
    )
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
