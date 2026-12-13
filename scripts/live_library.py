"""Opt-in network acceptance. The normal release gate uses a deterministic HTTP upstream."""

import hashlib
import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from browser_test import ROOT, BrowserTests
from playwright.sync_api import expect


class LiveLibrary(BrowserTests):
    factory = "tests.live_provider_app:create_live_app"

    def test_live_provider(self) -> None:
        directory = Path(os.environ["PIANO_LIVE_TEST_DIR"])
        p = self.page
        p.route(
            "**/*",
            lambda route: route.continue_()
            if route.request.url.startswith(self.url + "/")
            else route.abort(),
        )
        p.get_by_role("button", name="Thư viện", exact=True).click()
        p.get_by_role("button", name="Khám phá", exact=True).click()
        begin = time.monotonic()
        p.get_by_label("Tìm bản nhạc").fill("Arabesque")
        p.locator(".lib-row").filter(has_text="Burgmüller").click(timeout=40000)
        search_ms = round((time.monotonic() - begin) * 1000)
        heap = p.evaluate("performance.memory?.usedJSHeapSize")
        p.locator(".music-library").screenshot(path=ROOT / "tests/phase08-online.png")
        start = time.monotonic()
        p.get_by_role("button", name="Tải MIDI", exact=True).click()
        expect(p.locator(".download-row")).to_contain_text("Đã tải", timeout=45000)
        download_ms = round((time.monotonic() - start) * 1000)
        p.locator(".music-library").screenshot(path=ROOT / "tests/phase08-downloads.png")
        p.get_by_role("button", name="Xem bài đã lưu").click()
        p.locator(".music-library").screenshot(path=ROOT / "tests/phase08-library.png")
        rows = p.request.get(self.url + "/api/library/songs").json()
        song = rows["items"][0]
        asset = p.request.get(self.url + "/api/library/assets/" + song["id"])
        self.assertEqual(asset.status, 200)
        self.assertEqual(hashlib.sha256(asset.body()).hexdigest(), song["id"])
        p.route(
            "**/__tests/midi.js",
            lambda route: route.fulfill(path=self.midi_harness, content_type="application/javascript"),
        )
        parse_ms = p.evaluate(
            """async id=>{
          const bytes=await (await fetch('/api/library/assets/'+id)).arrayBuffer()
          const {parseMidi}=await import('/__tests/midi.js')
          const start=performance.now()
          parseMidi(new Uint8Array(bytes))
          return performance.now()-start
        }""",
            song["id"],
        )
        begin = time.monotonic()
        p.get_by_role("button", name="Mở trong Studio").click()
        p.wait_for_function("window.__audioRms()>.0001", timeout=20000)
        open_ms = round((time.monotonic() - begin) * 1000)
        rms = p.evaluate("window.__audioRms()")
        p.get_by_role("button", name="Nốt rơi", exact=True).click()
        expect(p.locator(".falling-canvas")).to_be_visible()
        p.locator("main").screenshot(path=ROOT / "tests/phase08-playing.png")
        p.get_by_role("button", name="Dừng", exact=True).click()
        manifest = json.loads((ROOT / "dist/samples/salamander/manifest.json").read_bytes())
        sample = manifest["files"][0]
        audio_job = p.request.post(
            self.url + "/api/library/downloads",
            data={"url": sample["source"]},
            headers={"X-Studio-Library": "1"},
        ).json()
        for _ in range(100):
            audio_job = p.request.get(self.url + "/api/library/downloads/" + audio_job["id"]).json()
            if audio_job["state"] in ("completed", "failed"):
                break
            p.wait_for_timeout(250)
        self.assertEqual(audio_job["state"], "completed", audio_job)
        self.assertEqual(audio_job["song"], sample["sha256"])
        (directory / "offline").touch()
        p.reload()
        p.get_by_role("button", name="Thư viện", exact=True).click()
        p.locator(".lib-row").filter(has_text=song["title"]).click()
        p.get_by_role("button", name="Mở trong Studio").click()
        p.wait_for_function("window.__audioRms()>.0001", timeout=20000)
        offline_rms = p.evaluate("window.__audioRms()")
        failed = p.request.get(self.url + "/api/library/search?q=external-network-control&refresh=true")
        self.assertEqual(failed.status, 503)
        info = p.request.get(self.url + "/api/library/providers").json()
        report = dict(
            song=song,
            verifiedAudioUrl=audio_job,
            http=[json.loads(line) for line in (directory / "http.jsonl").read_text("utf-8").splitlines()],
            searchToDetailMs=search_ms,
            downloadAndValidateMs=download_ms,
            openToPcmMs=open_ms,
            parseMidiMs=parse_ms,
            heapBytes=heap,
            cache=info,
            rms=rms,
            offlineRms=offline_rms,
            externalControl=failed.status,
            contextsAfterReload=p.evaluate("window.__audioProbe.contexts.length"),
            browser=self.browser.version,
        )
        (ROOT / "tests/phase08-live.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), "utf-8"
        )
        print("Verified live and offline", song["title"], song["id"], rms, offline_rms)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        os.environ["PIANO_LIVE_TEST_DIR"] = directory
        suite = unittest.TestSuite([LiveLibrary("test_live_provider")])
        raise SystemExit(0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1)
