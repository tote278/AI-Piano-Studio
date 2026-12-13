"""Production dist arrangement workflows on an isolated library and audio context."""

import hashlib
import json
import sys
import unittest
from pathlib import Path

from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.browser_test import BrowserTests  # noqa: E402

TESTS = ROOT / "tests"


class ArrangementBrowser(BrowserTests):
    factory = "tests.ai_offline_app:create_app"

    def offline(self):
        self.external = []
        self.page.route(
            "**/*",
            lambda r: r.continue_()
            if r.request.url.startswith(self.url + "/")
            else (self.external.append(r.request.url), r.abort()),
        )

    def test_arrange_edit_save_and_play(self):
        self.offline()
        p = self.page

        def button(label):
            return p.get_by_role("button", name=label, exact=True)

        src = (TESTS / "phase09-final.mid").read_bytes()
        source_id = hashlib.sha256(src).hexdigest()
        button("Phối nhạc").click()
        p.get_by_label("MIDI nguồn", exact=True).set_input_files(
            {"name": "Practice source.mid", "mimeType": "audio/midi", "buffer": src}
        )
        expect(p.get_by_test_id("arrangement-title")).to_have_text("Practice source.mid")
        count = p.get_by_test_id("arrangement-count")
        expect(count).to_contain_text("30 nốt")
        button("Tạo bản phối").click()
        expect(count).not_to_contain_text("30 nốt")
        expect(button("Hoàn tác")).to_be_enabled()
        button("Hoàn tác").click()
        expect(count).to_contain_text("30 nốt")
        button("Làm lại").click()
        expect(count).not_to_contain_text("30 nốt")
        p.get_by_label("Mức độ", exact=True).select_option("advanced")
        button("Tạo bản phối").click()
        expect(count).to_contain_text("30 nốt")
        button("Thêm nốt").click()
        expect(count).to_contain_text("31 nốt")
        p.get_by_label("Velocity", exact=True).fill("57")
        button("Sao chép").click()
        expect(button("Dán")).to_be_enabled()
        button("Hoàn tác").click()
        expect(count).to_contain_text("31 nốt")
        button("Hoàn tác").click()
        expect(count).to_contain_text("30 nốt")
        button("Làm lại").click()
        expect(count).to_contain_text("31 nốt")
        button("Áp dụng quantize").click()
        expect(count).to_contain_text("31 nốt")
        old_contexts = p.evaluate("window.__audioProbe.contexts.length")
        button("A · Nghe gốc").click()
        p.wait_for_function("window.__audioRms() > .0001")
        rms_a = p.evaluate("window.__audioRms()")
        button("Dừng").click()
        button("B · Nghe bản mới").click()
        p.wait_for_function("window.__audioRms() > .0001")
        rms_b = p.evaluate("window.__audioRms()")
        self.assertEqual(p.evaluate("window.__audioProbe.contexts.length"), 1)
        button("Dừng").click()
        p.get_by_label("Tên bản mới", exact=True).fill("Phase 10 E2E")
        with p.expect_download() as download:
            button("Xuất MIDI").click()
        derived_bytes = Path(download.value.path()).read_bytes()
        derived = hashlib.sha256(derived_bytes).hexdigest()
        self.assertNotEqual(source_id, derived)
        (TESTS / "phase10-example.mid").write_bytes(derived_bytes)
        button("Lưu vào thư viện").click()
        expect(p.get_by_text("Đã lưu bản MIDI mới.", exact=True)).to_be_visible()
        rows = p.request.get(self.url + "/api/library/songs").json()["items"]
        asset = next(row for row in rows if row["id"] == derived)
        self.assertEqual(asset["parentId"], source_id)
        self.assertEqual(asset["notes"], 31)
        self.assertEqual(p.request.get(self.url + "/api/library/assets/" + source_id).body(), src)
        self.assertEqual(p.request.get(self.url + "/api/library/assets/" + derived).body(), derived_bytes)
        p.screenshot(path=TESTS / "phase10-arrangement.png", full_page=True)
        button("English").click()
        expect(p.get_by_role("heading", name="Arrangement Studio")).to_be_visible()
        expect(button("Apply quantization")).to_be_visible()
        p.set_viewport_size({"width": 380, "height": 780})
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        p.set_viewport_size({"width": 1366, "height": 768})
        button("Tiếng Việt").click()
        button("Học ngay").click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state", "waiting")
        button("Bắt đầu Game").click()
        expect(p.get_by_test_id("practice-result")).to_be_visible(timeout=35000)
        latest = p.request.get(self.url + "/api/sessions").json()[0]
        self.assertEqual(latest["fingerprint"], derived)
        (TESTS / "phase10-browser.json").write_text(json.dumps({
            "source": source_id, "derived": derived, "notesBefore": 30, "notesAfter": 31,
            "rmsA": rms_a, "rmsB": rms_b, "contextsBefore": old_contexts,
            "game": latest["fingerprint"], "external": self.external,
        }, indent=2), "utf-8")
        self.assertEqual(self.external, [])

    def test_recording_and_roll(self):
        self.offline()
        p = self.page

        def button(label):
            return p.get_by_role("button", name=label, exact=True)

        button("Thu bản mới").click()
        p.keyboard.down("a")
        p.wait_for_function("window.__audioRms() > .0001")
        p.wait_for_timeout(150)
        p.keyboard.up("a")
        button("Kết thúc bản thu").click()
        button("Chỉnh bản thu").click()
        expect(p.get_by_test_id("arrangement-title")).to_have_text("piano-recording.mid")
        roll = p.get_by_test_id("arrangement-roll")
        note = p.get_by_test_id("arrangement-note").first
        expect(note).to_be_visible()
        box = note.bounding_box()
        self.assertIsNotNone(box)
        p.get_by_label("Lưới và snap").select_option("0")
        p.mouse.move(box["x"] + 2, box["y"] + box["height"] / 2)
        p.mouse.down()
        p.mouse.move(box["x"] + 26, box["y"] + box["height"] / 2 - 17, steps=8)
        p.mouse.up()
        expect(button("Hoàn tác")).to_be_enabled()
        self.assertNotEqual(note.bounding_box()["y"], box["y"])
        roll.press("Control+z")
        self.assertEqual(note.bounding_box()["y"], box["y"])
        roll.press("Control+Shift+z")
        expect(button("Hoàn tác")).to_be_enabled()
        note.click(position={"x": 2, "y": 4})
        button("Sao chép").click()
        right = roll.bounding_box()
        p.mouse.click(right["x"] + 310, right["y"] + 135)
        button("Dán").click()
        expect(p.get_by_test_id("arrangement-count")).to_contain_text("2 nốt")
        button("Phát đoạn chọn").click()
        p.wait_for_function("window.__audioRms() > .0001")
        button("Xóa nốt").click()
        expect(p.get_by_test_id("arrangement-count")).to_contain_text("1 nốt")
        p.get_by_label("Tên bản mới").fill("Edited take")
        button("Lưu vào thư viện").click()
        expect(p.get_by_text("Đã lưu bản MIDI mới.", exact=True)).to_be_visible()
        rows = p.request.get(self.url + "/api/library/songs").json()["items"]
        child = next(row for row in rows if row.get("parentProvider") == "Recording")
        self.assertTrue(any(row["id"] == child["parentId"] for row in rows))
        self.assertEqual(self.external, [])

    def test_transcription_editor(self):
        self.offline()
        p = self.page

        def button(label):
            return p.get_by_role("button", name=label, exact=True)

        button("Audio → MIDI").click()
        expect(p.get_by_text("Kết quả AI mang tính ước lượng", exact=False)).to_be_visible()
        p.locator("input[type=file]").set_input_files(TESTS / "phase09-final.wav")
        p.get_by_label("Bộ ngưỡng").select_option(label="Piano solo · Piano Clean")
        button("Phân tích âm thanh").click()
        expect(button("Chỉnh sửa MIDI")).to_be_enabled(timeout=30000)
        button("Chỉnh sửa MIDI").click()
        expect(p.get_by_label("BPM chỉnh sửa")).to_be_visible()
        expect(p.get_by_text("120 BPM có thể chỉ là tempo mã hóa", exact=False)).to_be_visible()
        button("Thêm nốt").click()
        # Undo the edit before preview to keep a compact audio test.
        button("Hoàn tác").click()
        p.get_by_label("Chế độ Studio").select_option("falling")
        button("Mở trong Studio").click()
        expect(p.locator(".falling-canvas")).to_be_visible()
        p.get_by_text("Tùy chọn luyện", exact=True).click()
        p.get_by_label("Tiếng mẫu phần luyện").check()
        p.get_by_text("Tùy chọn luyện", exact=True).click()
        p.wait_for_function("window.__audioRms()>.0001")
        rows = p.request.get(self.url + "/api/library/songs").json()["items"]
        parent = next(x for x in rows if x.get("provider") == "Basic Pitch")
        child = next(x for x in rows if x.get("parentId") == parent["id"])
        self.assertNotEqual(parent["id"], child["id"])
        self.assertEqual(self.external, [])
        (TESTS / "phase10-ai-editor.json").write_text(json.dumps({
            "parent":parent["id"], "child":child["id"], "rms":p.evaluate("window.__audioRms()"),
            "external":self.external, "preset":"Piano Clean",
        }, indent=2), "utf-8")


if __name__ == "__main__":
    unittest.main(verbosity=2)
