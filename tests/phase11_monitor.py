"""Validate diagnostics UI and stop polling on close."""

import sys
import unittest
from pathlib import Path

from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.browser_test import BrowserTests  # noqa: E402
from tests.phase11_profile import fixture  # noqa: E402


class Monitor(BrowserTests):
    factory = "tests.ai_offline_app:create_app"

    def test_monitor_uses_live_local_data_and_stops_polling(self):
        p = self.page
        requests = []
        p.on(
            "request",
            lambda request: requests.append(request.url) if request.url.endswith("/api/system") else None,
        )
        p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=self.url)
        self.assertEqual(requests, [])
        p.get_by_role("button", name="Cài đặt", exact=True).click()
        p.get_by_role("button", name="Hệ thống", exact=True).click()
        expect(p.get_by_text("OK · v4", exact=True)).to_be_visible()
        expect(p.get_by_text("CPUExecutionProvider", exact=False)).to_be_visible()
        p.get_by_role("button", name="Sao chép báo cáo", exact=True).click()
        expect(p.get_by_text("Đã sao chép báo cáo.", exact=True)).to_be_visible()
        report = p.evaluate("navigator.clipboard.readText()")
        self.assertIn("SQLite · OK", report)
        self.assertNotIn("AppData", report)
        p.screenshot(path=ROOT / "tests/phase11-system.png")
        p.get_by_role("button", name="Đóng", exact=True).click()
        calls = len(requests)
        p.wait_for_timeout(5500)
        self.assertGreater(calls, 0)
        self.assertEqual(calls, len(requests))

    def test_large_editor_clipping_zoom_and_multi_note_edit(self):
        p = self.page

        def button(name):
            return p.get_by_role("button", name=name, exact=True)

        button("Phối nhạc").click()
        p.get_by_label("MIDI nguồn", exact=True).set_input_files(
            {
                "name": "large.mid",
                "mimeType": "audio/midi",
                "buffer": fixture(),
            }
        )
        roll = p.get_by_test_id("arrangement-roll")
        expect(roll).to_be_visible()
        expect(p.get_by_test_id("arrangement-count")).to_contain_text("6144 nốt")
        p.get_by_label("Thu phóng", exact=True).fill("140")
        roll.evaluate("(e)=>e.scrollLeft=18000")
        p.wait_for_function("document.querySelector('[data-testid=arrangement-roll]').scrollLeft > 1000")
        self.assertLess(p.get_by_test_id("arrangement-note").count(), 300)
        button("Toàn màn hình").click()
        p.wait_for_function("!!document.fullscreenElement")
        button("Thoát toàn màn hình").click()
        roll.press("Control+a")
        expect(p.get_by_test_id("arrangement-count")).to_contain_text("6144 đã chọn")
        roll.press("ArrowUp")
        expect(button("Hoàn tác")).to_be_enabled()
        button("Hoàn tác").click()
        button("Áp dụng quantize").click()
        with p.expect_download() as downloaded:
            button("Xuất MIDI").click()
        data = Path(downloaded.value.path()).read_bytes()
        response = p.request.post(
            self.url + "/api/library/import?name=export.mid", data=data, headers={"X-Studio-Library": "1"}
        )
        self.assertTrue(response.ok, response.text())
        self.assertEqual(response.json()["notes"], 6144)


if __name__ == "__main__":
    unittest.main(verbosity=2)
