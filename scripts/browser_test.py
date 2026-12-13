"""End-to-end checks against the actual release build, on an ephemeral loopback port."""

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from playwright.sync_api import Browser, Page, Playwright, Route, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class BrowserTests(unittest.TestCase):
    factory="tests.library_fixture:create_fixture_app"
    server: subprocess.Popen[bytes]
    driver: Playwright
    browser: Browser
    url: str
    harness: Path
    midi_harness: Path

    @classmethod
    def setUpClass(cls) -> None:
        if not (ROOT / "dist/index.html").is_file():
            raise RuntimeError("Build the frontend before testing.")
        data = tempfile.TemporaryDirectory()
        cls.addClassCleanup(data.cleanup)
        cls.harness = Path(data.name) / "audio-harness.js"
        subprocess.run([
            "node", "--input-type=module", "-e",
            "import {buildSync} from 'esbuild'; buildSync({entryPoints:['tests/audio_harness.ts'],"
            "bundle:true,format:'esm',outfile:" + json.dumps(str(cls.harness)) + "});",
        ], cwd=ROOT, check=True)
        cls.midi_harness = Path(data.name) / "midi-audio-harness.js"
        subprocess.run(["node", "--input-type=module", "-e",
            "import {buildSync} from 'esbuild'; buildSync({entryPoints:['tests/midi_audio_harness.ts'],bundle:true,format:'esm',outfile:"
            + json.dumps(str(cls.midi_harness)) + "});"], cwd=ROOT, check=True)
        # Uvicorn chooses a free port. Read its startup message before opening Chromium.
        cls.server = subprocess.Popen(
            [
                getattr(sys,"_base_executable",sys.executable) if os.name=="nt" else sys.executable,
                "-m",
                "uvicorn",
                cls.factory,
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                "0",
                "--no-access-log",
            ],
            cwd=ROOT,
            env={**os.environ, **({"__PYVENV_LAUNCHER__":sys.executable} if os.name=="nt" else {}), "PIANO_STUDIO_DATA": data.name},
            stderr=subprocess.PIPE,
        )
        cls.addClassCleanup(cls.stop_server)
        assert cls.server.stderr
        for line in cls.server.stderr:
            if b"Uvicorn running on " in line:
                cls.url = line.decode().split("Uvicorn running on ")[1].split()[0]
                break
        else:
            raise RuntimeError("Uvicorn did not start.")
        def drain_server() -> None:
            assert cls.server.stderr
            with (Path(data.name) / "uvicorn.log").open("wb") as log:
                for line in cls.server.stderr:
                    log.write(line)
                    log.flush()

        threading.Thread(target=drain_server, name="browser-test-server-log", daemon=True).start()
        with urllib.request.urlopen(cls.url + "/api/health", timeout=5) as response:
            if response.status != 200:
                raise RuntimeError("Service is unavailable.")
        cls.driver = sync_playwright().start()
        cls.addClassCleanup(cls.driver.stop)
        chromium = os.environ.get("PIANO_CHROMIUM")
        if not chromium and os.name == "nt" and not Path(cls.driver.chromium.executable_path).is_file():
            edge = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
            if edge.is_file():
                chromium = str(edge)
        cls.browser = cls.driver.chromium.launch(executable_path=chromium)
        print("Browser:", cls.browser.version, "Executable:", chromium or "Playwright Chromium", flush=True)
        cls.addClassCleanup(cls.browser.close)

    @classmethod
    def stop_server(cls) -> None:
        cls.server.terminate()
        try:
            cls.server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            cls.server.kill()
            cls.server.wait()
        if cls.server.stderr:
            cls.server.stderr.close()

    def setUp(self) -> None:
        ctx = self.browser.new_context(viewport={"width": 1366, "height": 768})
        self.addCleanup(ctx.close)
        self.page: Page = ctx.new_page()
        self.page.add_init_script(path=ROOT / "tests/audio_probe.js")
        self.errors: list[str] = []
        self.page.on("pageerror", lambda err: self.errors.append(str(err)))
        self.page.goto(self.url)
        expect(self.page.get_by_role("heading", name="Phòng đàn")).to_be_visible()
        version = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]
        expect(self.page.locator("footer b")).to_have_text(version)

    def tearDown(self) -> None:
        self.assertEqual(self.errors, [])

    def test_open_keyboard_and_physical_preview(self) -> None:
        p = self.page
        expect(p.get_by_role("status").filter(has_text="Đã kết nối")).to_be_visible()
        expect(p.locator("button[data-midi]")).to_have_count(88)
        p.keyboard.down("s")
        expect(p.get_by_test_id("selected")).to_have_text("D4")
        expect(p.locator(".key.held")).to_have_count(1)
        p.keyboard.up("s")
        expect(p.locator(".key.held")).to_have_count(0)
        p.get_by_role("button", name="C8", exact=True).first.click()
        expect(p.get_by_test_id("selected")).to_have_text("C8")
        p.locator('[data-midi="108"]').click()
        p.keyboard.press("Home")
        expect(p.get_by_test_id("selected")).to_have_text("A0")
        p.keyboard.press("ArrowRight")
        expect(p.get_by_test_id("selected")).to_have_text("A♯0")

    def test_key_release_with_modifiers_and_focus_loss(self) -> None:
        p = self.page
        p.keyboard.down("a")
        p.keyboard.down("s")
        expect(p.locator(".key.held")).to_have_count(2)
        p.keyboard.down("Shift")
        p.keyboard.up("s")
        expect(p.locator(".key.held")).to_have_count(1)
        p.keyboard.up("Shift")
        p.evaluate("window.dispatchEvent(new Event('blur'))")
        expect(p.locator(".key.held")).to_have_count(0)
        p.keyboard.up("a")

    def test_settings_survive_reload(self) -> None:
        p = self.page
        p.get_by_role("button", name="English").click()
        p.get_by_role("button", name="Zoom in").click()
        p.get_by_role("switch", name="Note names").uncheck()
        p.get_by_role("button", name="Settings").click()
        p.get_by_role("switch", name="Measure FPS").check()
        p.keyboard.press("Escape")
        p.reload()
        expect(p.get_by_role("heading", name="Piano room")).to_be_visible()
        expect(p.locator(".zoom output")).to_have_text("125%")
        expect(p.locator(".key span")).to_have_count(0)
        expect(p.get_by_test_id("fps")).to_contain_text("FPS")
        p.get_by_role("button", name="Settings").click()
        p.get_by_role("button", name="Restore defaults").click()
        expect(p.get_by_role("dialog", name="Cài đặt")).to_be_visible()
        p.keyboard.press("Escape")
        expect(p.locator(".key span")).to_have_count(88)

    def test_library_switches_and_background_download(self) -> None:
        p=self.page
        start_midi=self.track_file(bytes.fromhex("00903c64cb00803c0000ff2f00"))
        p.get_by_role("button",name="Thư viện",exact=True).click()
        expect(p.get_by_role("heading",name="Thư viện nhạc")).to_be_visible()
        p.locator(".music-library input[type=file]").set_input_files({"name":"held.mid","mimeType":"audio/midi","buffer":start_midi})
        expect(p.locator(".lib-detail h2")).to_have_text("held.mid")
        for turn in range(4):
            if turn:
                p.locator(".lib-row").filter(has_text="held.mid").click()
            p.get_by_role("button",name="Mở trong Studio").click()
            p.wait_for_function("window.__audioRms()>.001")
            p.get_by_role("button",name="Thư viện",exact=True).click()
        p.get_by_role("button",name="Tải xuống",exact=True).click()
        p.get_by_role("textbox").fill("https://www.mutopiaproject.org/ftp/Test/study/study.mid")
        p.get_by_role("button",name="Tải từ liên kết").click()
        expect(p.locator(".download-row").first).to_contain_text("Đã tải")
        p.wait_for_function("window.__audioRms()>.00001")
        self.assertEqual(p.evaluate("window.__audioProbe.contexts.length"),1)
        p.get_by_role("button",name="Về phòng đàn").click()
        expect(p.get_by_test_id("midi-name")).to_have_text("held.mid")
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","playing")

    def test_library_search_debounce_replacement_and_pagination(self) -> None:
        p=self.page
        urls:list[str]=[]
        p.on("request",lambda r:urls.append(r.url))
        p.get_by_role("button",name="Thư viện",exact=True).click()
        p.get_by_role("button",name="Khám phá",exact=True).click()
        field=p.get_by_label("Tìm bản nhạc")
        field.fill("s")
        field.fill("st")
        field.fill("study")
        expect(p.locator(".lib-row").first).to_contain_text("Library Test Study")
        self.assertFalse(any("q=st&" in u or "q=s&" in u for u in urls))
        p.get_by_role("button",name="Trang sau").click()
        expect(p.locator(".lib-row").first).to_contain_text("Second test arrangement")
        field.fill("unavailable")
        expect(p.get_by_text("Mutopia không có kết quả phù hợp.")).to_be_visible()
        expect(p.locator(".lib-row")).to_have_count(0)

    def test_library_discover_download_learn_and_history(self) -> None:
        p=self.page
        button=p.get_by_role
        button("button",name="Thư viện",exact=True).click()
        button("button",name="Khám phá",exact=True).click()
        p.get_by_label("Tìm bản nhạc").fill("nothing")
        expect(p.get_by_text("Mutopia không có kết quả phù hợp.")).to_be_visible()
        p.get_by_label("Tìm bản nhạc").fill("study")
        p.locator(".lib-row").first.click()
        button("button",name="Tải MIDI",exact=True).click()
        expect(p.locator(".download-row")).to_contain_text("Đã tải")
        button("button",name="Xem bài đã lưu").click()
        identity=next(r["id"] for r in p.request.get(self.url+"/api/library/songs").json()["items"] if r["title"]=="Library Test Study")
        button("button",name="Yêu thích",exact=True).click()
        expect(button("button",name="Yêu thích",exact=True)).to_have_attribute("aria-pressed","true")
        p.get_by_label("Mở bằng chế độ").select_option("wait")
        button("button",name="Mở trong Studio").click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","waiting")
        p.keyboard.press("a")
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","ended")
        button("button",name="Bắt đầu Game",exact=True).click()
        expect(p.get_by_test_id("practice-result")).to_contain_text("Hoàn thành")
        p.reload()
        button("button",name="Thư viện",exact=True).click()
        p.get_by_label("Nhóm bài").select_option("favorite")
        p.locator(".lib-row").first.click()
        button("button",name="Mở trong Studio").click()
        p.wait_for_function("window.__audioRms()>.0001")
        expect(p.get_by_test_id("midi-name")).to_have_text("Library Test Study")
        button("button",name="Thư viện",exact=True).click()
        p.locator(".lib-row").filter(has_text="Library Test Study").click()
        p.once("dialog",lambda dialog:dialog.accept())
        button("button",name="Xóa bài",exact=True).click()
        expect(p.locator(".lib-row").filter(has_text="Library Test Study")).to_have_count(0)
        self.assertTrue(any(r["fingerprint"]==identity and r["name"]=="Library Test Study" for r in p.request.get(self.url+"/api/sessions").json()))

    def test_library_audio_saved_take_and_local_import(self) -> None:
        import io
        import wave

        p=self.page
        p.get_by_role("button",name="Thu bản mới",exact=True).click()
        p.keyboard.down("a")
        p.wait_for_function("window.__audioRms()>.0001")
        p.keyboard.up("a")
        p.get_by_role("button",name="Kết thúc bản thu").click()
        p.get_by_role("button",name="Lưu bản thu vào thư viện").click()
        expect(p.get_by_role("button",name="Đã lưu bản thu")).to_be_visible()
        p.get_by_role("button",name="Thư viện",exact=True).click()
        p.get_by_label("Nhóm bài").select_option("recording")
        expect(p.locator(".lib-row")).to_have_count(1)
        buf=io.BytesIO()
        with wave.open(buf,"wb") as wav:
            wav.setparams((1,2,8000,0,"NONE","not compressed"))
            wav.writeframes(bytes.fromhex("f00ff0f0")*8000)
        for name,content in [("local.wav",buf.getvalue()),("local.mp3",(ROOT/"dist/samples/salamander/A0.mp3").read_bytes())]:
            p.locator("input[type=file]").set_input_files({"name":name,"mimeType":"application/octet-stream","buffer":content})
            expect(p.locator(".lib-detail h2")).to_have_text(name)
            p.get_by_role("button",name="Nghe thử audio").click()
            p.wait_for_function("document.querySelector('audio')?.currentTime>.05")
            expect(p.get_by_role("button",name="Mở trong Studio")).to_have_count(0)
            if os.getenv("PIANO_PHASE08_EVIDENCE") and name.endswith(".mp3"):
                p.locator(".music-library").screenshot(path=ROOT/"tests/phase08-audio.png")
        p.locator("input[type=file]").set_input_files({"name":"broken.mid","mimeType":"audio/midi","buffer":b"broken"})
        expect(p.get_by_role("alert")).to_contain_text("MIDI")
        expect(p.locator(".lib-detail h2")).to_have_text("local.mp3")
        data=self.track_file(bytes.fromhex("00904064836080400000ff2f00"))
        p.locator("input[type=file]").set_input_files({"name":"roundtrip.mid","mimeType":"audio/midi","buffer":data})
        expect(p.locator(".lib-detail h2")).to_have_text("roundtrip.mid")
        p.get_by_role("button",name="Mở trong Studio").click()
        expect(p.get_by_test_id("midi-name")).to_have_text("roundtrip.mid")

    def test_navigation_transport_fullscreen_and_modal(self) -> None:
        p = self.page
        expect(p.get_by_role("button", name="Phát nhạc")).to_be_disabled()
        p.get_by_role("button", name="Thư viện").click()
        expect(p.get_by_role("heading",name="Thư viện nhạc")).to_be_visible()
        p.get_by_role("button", name="Về phòng đàn").click()
        p.get_by_role("button", name="Toàn màn hình", exact=True).click()
        expect(p.get_by_role("button", name="Thoát toàn màn hình")).to_be_visible()
        p.get_by_role("button", name="Thoát toàn màn hình").click()
        p.get_by_role("button", name="Hướng dẫn bàn phím").click()
        p.keyboard.press("d")
        p.keyboard.press("Escape")
        expect(p.get_by_test_id("selected")).to_have_text("C4")
        expect(p.get_by_role("button", name="Hướng dẫn bàn phím")).to_be_focused()

    def test_narrow_screen_and_scroll(self) -> None:
        p = self.page
        p.set_viewport_size({"width": 360, "height": 780})
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        p.get_by_role("button", name="A0", exact=True).first.click()
        self.assertEqual(p.locator(".keys-scroll").evaluate("e => e.scrollLeft"), 0)
        p.get_by_role("button", name="Cuộn phải").click()
        self.assertGreater(p.locator(".keys-scroll").evaluate("e => e.scrollLeft"), 0)
        p.get_by_role("button", name="C8", exact=True).first.click()
        expect(p.locator('[data-midi="108"]')).to_be_in_viewport()

    def test_api_failure_and_visualization_without_server_status(self) -> None:
        p = self.page
        p.route("**/api/health", lambda route: route.fulfill(status=503, body=""))
        p.reload()
        expect(p.get_by_text("Mất kết nối")).to_be_visible()
        p.keyboard.press("g")
        expect(p.get_by_test_id("selected")).to_have_text("G4")

    def test_release_uses_only_local_assets(self) -> None:
        p = self.page
        urls: list[str] = []
        p.on("request", lambda r: urls.append(r.url))
        p.reload()
        p.wait_for_load_state("networkidle")
        self.assertTrue(any("/assets/" in url for url in urls))
        self.assertTrue(all(url.startswith(self.url + "/") for url in urls))
        screenshot = os.getenv("PIANO_TEST_SCREENSHOT")
        if screenshot:
            p.screenshot(path=screenshot, full_page=True)

    def enable_audio(self) -> None:
        self.page.get_by_role("button", name="Bật / nạp âm thanh").click()
        expect(self.page.get_by_test_id("audio-status")).to_have_text("Sẵn sàng")

    def test_audio_chord_sustain_and_live_volume(self) -> None:
        p = self.page
        self.enable_audio()
        for key in ("a", "d", "g"):
            p.keyboard.down(key)
        p.wait_for_function("window.__audioRms() > 0.0001")
        expect(p.locator(".key.held")).to_have_count(3)
        p.keyboard.down("Space")
        p.keyboard.up("a")
        p.keyboard.up("g")
        expect(p.get_by_test_id("sustain")).to_have_attribute("data-active", "true")
        expect(p.locator(".key.sounding")).to_have_count(3)
        p.keyboard.up("Space")
        expect(p.locator(".key.sounding")).to_have_count(1)
        expect(p.locator('[data-midi="64"]')).to_have_class(re.compile("held"))
        p.wait_for_function("window.__audioRms() > 0.00001")
        # Real focus/navigation on the slider must change gain, not panic the held voice.
        p.get_by_role("slider", name="Âm lượng", exact=True).focus()
        p.keyboard.press("Home")
        p.wait_for_function("window.__audioRms() < 0.000001")
        expect(p.locator(".key.held")).to_have_count(1)
        p.keyboard.up("d")
        expect(p.locator(".key.sounding")).to_have_count(0)

    def test_pointer_keyboard_shared_note_cancel_and_outside_release(self) -> None:
        p = self.page
        self.enable_audio()
        key = p.locator('[data-midi="60"]')
        key.hover()
        p.mouse.down()
        p.keyboard.down("a")
        p.wait_for_function("window.__audioProbe.starts === 2")
        p.keyboard.up("a")
        expect(key).to_have_class(re.compile("held"))
        p.mouse.move(1, 1)
        p.mouse.up()
        expect(p.locator(".key.held")).to_have_count(0)
        expect(p.locator(".key.sounding")).to_have_count(0)
        key.hover()
        p.mouse.down()
        expect(p.locator(".key.held")).to_have_count(1)
        p.evaluate("window.dispatchEvent(new PointerEvent('pointercancel', {pointerId:1}))")
        expect(p.locator(".key.held")).to_have_count(0)
        p.mouse.up()

    def test_audio_reset_on_octave_blur_visibility_modal_and_navigation(self) -> None:
        p = self.page
        self.enable_audio()
        for action in ("octave", "blur", "hidden", "modal", "library"):
            p.keyboard.down("a")
            p.keyboard.down("Space")
            expect(p.locator(".key.held")).to_have_count(1)
            if action == "octave":
                p.get_by_role("button", name="C5", exact=True).first.click()
            elif action == "blur":
                p.evaluate("window.dispatchEvent(new Event('blur'))")
            elif action == "hidden":
                p.evaluate("""Object.defineProperty(document, 'hidden', {configurable:true, value:true});
                    document.dispatchEvent(new Event('visibilitychange'))""")
            elif action == "modal":
                p.get_by_role("button", name="Cài đặt").click()
            else:
                p.get_by_role("button", name="Thư viện").click()
            expect(p.locator(".key.held")).to_have_count(0)
            p.keyboard.up("a")
            p.keyboard.up("Space")
            if action == "modal":
                p.keyboard.press("Escape")
            if action == "hidden":
                p.evaluate("delete document.hidden")
            if action == "library":
                p.get_by_role("button", name="Về phòng đàn").click()
            expect(p.get_by_test_id("sustain")).to_have_attribute("data-active", "false")
            expect(p.locator(".key.sounding")).to_have_count(0)

    def test_mapping_duplicate_persistence_editing_and_repeat(self) -> None:
        p = self.page
        self.enable_audio()
        p.keyboard.down("a")
        p.keyboard.down("a")  # Playwright marks the second down as a repeat.
        p.wait_for_function("window.__audioProbe.starts === 1")
        p.keyboard.up("a")
        p.get_by_role("slider", name="Âm lượng", exact=True).fill("35")
        p.get_by_role("slider", name="Lực nhấn mô phỏng").fill("55")
        p.get_by_role("button", name="Cài đặt").click()
        field = p.get_by_role("textbox", name="Gán phím 1", exact=True)
        field.press("w")
        expect(p.get_by_text("Phím này đã được gán. Hãy chọn phím khác.")).to_be_visible()
        expect(field).to_have_value("A")
        field.press("z")
        expect(field).to_have_value("Z")
        field.press("Space")
        expect(p.locator(".key.held")).to_have_count(0)
        expect(p.get_by_test_id("sustain")).to_have_attribute("data-active", "false")
        p.keyboard.press("Escape")
        p.get_by_role("button", name="English").click()
        p.reload()
        expect(p.get_by_role("slider", name="Volume", exact=True)).to_have_value("35")
        expect(p.get_by_role("slider", name="Simulated velocity")).to_have_value("55")
        p.keyboard.down("z")
        expect(p.locator('[data-midi="60"]')).to_have_class(re.compile("held"))
        p.keyboard.up("z")
        p.get_by_role("button", name="Settings").click()
        expect(p.get_by_role("textbox", name="Binding 1", exact=True)).to_have_value("Z")
        p.get_by_role("button", name="Reset mapping").click()
        expect(p.get_by_role("textbox", name="Binding 1", exact=True)).to_have_value("A")

    def test_released_pending_sample_never_plays_late_and_retry(self) -> None:
        p = self.page
        pending: list[Route] = []
        p.route("**/samples/salamander/C4.mp3", lambda route: pending.append(route))
        with p.expect_request("**/samples/salamander/C4.mp3"):
            p.keyboard.down("a")
        expect(p.get_by_test_id("audio-status")).to_have_text("Đang nạp sample…")
        p.keyboard.down("Space")
        p.keyboard.up("a")
        p.wait_for_timeout(100)
        self.assertEqual(len(pending), 1)
        pending[0].continue_()
        expect(p.get_by_test_id("audio-status")).to_have_text("Sẵn sàng")
        p.wait_for_timeout(100)
        self.assertEqual(p.evaluate("window.__audioProbe.starts"), 0)
        p.keyboard.up("Space")
        p.unroute("**/samples/salamander/C4.mp3")
        p.route("**/samples/salamander/Ds4.mp3", lambda route: route.fulfill(status=503))
        p.keyboard.down("e")
        expect(p.get_by_test_id("audio-status")).to_contain_text("Không nạp được")
        p.keyboard.up("e")
        p.unroute("**/samples/salamander/Ds4.mp3")
        p.get_by_role("button", name="Thử lại âm thanh").click()
        expect(p.get_by_test_id("audio-status")).to_have_text("Sẵn sàng")
        p.keyboard.down("e")
        p.wait_for_function("window.__audioRms() > 0.00001")
        p.keyboard.up("e")

    def test_offline_localhost_audio_and_edge_notes(self) -> None:
        p = self.page
        external: list[str] = []

        def local_only(route: Route) -> None:
            if route.request.url.startswith(self.url + "/"):
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()

        p.route("**/*", local_only)
        requests: list[str] = []
        p.on("request", lambda request: requests.append(request.url))
        p.reload()
        self.assertEqual(p.evaluate("window.__audioProbe.contexts.length"), 0)
        self.assertFalse(any("/samples/" in url for url in requests))
        for octave, midi in (("A0", 21), ("C4", 60), ("C8", 108)):
            p.get_by_role("button", name=octave, exact=True).first.click()
            p.locator(f'[data-midi="{midi}"]').hover()
            p.mouse.down()
            p.wait_for_function("window.__audioRms() > 0.00001")
            p.mouse.up()
            expect(p.locator(".key.sounding")).to_have_count(0)
        p.get_by_role("button", name="C4", exact=True).first.click()
        self.enable_audio()
        for key in ("a", "d", "g"):
            p.keyboard.down(key)
        p.wait_for_function("window.__audioRms() > 0.0001")
        expect(p.locator(".key.held")).to_have_count(3)
        p.keyboard.down("Space")
        p.get_by_role("button", name="Dừng mọi nốt").click()
        expect(p.locator(".key.held")).to_have_count(0)
        expect(p.locator(".key.sounding")).to_have_count(0)
        expect(p.get_by_test_id("sustain")).to_have_attribute("data-active", "false")
        for key in ("a", "d", "g", "Space"):
            p.keyboard.up(key)
        self.assertEqual(external, [])
        self.assertTrue(any("/samples/" in url for url in requests))

    def test_real_engine_offline_pcm_and_all_sample_decodes(self) -> None:
        p = self.page
        p.route("**/__tests/audio-harness.js", lambda route: route.fulfill(
            path=self.harness, content_type="application/javascript"))
        results = p.evaluate("""async () => {
            const harness = await import('/__tests/audio-harness.js');
            const measurements = {};
            for (const kind of ['held','released','sustain','held-pedal','shared','mute','soft','chord','retrigger'])
                measurements[kind] = await harness.renderScenario(kind);
            return {measurements, samples: await harness.decodeAll(), range: await harness.renderRange()};
        }""")
        m = results["measurements"]
        self.assertEqual(results["samples"]["count"], 30)
        for entry in results["range"]:
            self.assertGreater(entry["attack"], 0.00001, entry)
        for name in m:
            self.assertGreater(m[name]["attack"], 0.00001, name)
        self.assertGreater(m["sustain"]["sustained"], 0.0001)
        self.assertAlmostEqual(m["sustain"]["sustained"], m["held"]["sustained"], places=7)
        self.assertAlmostEqual(m["released"]["attack"], m["held"]["attack"], places=7)
        self.assertGreater(m["sustain"]["tail"], 0.00001)
        self.assertLess(m["sustain"]["after"], 1e-8)
        self.assertLess(m["released"]["sustained"], 1e-8)
        self.assertGreater(m["held-pedal"]["after"], 0.00001)
        self.assertGreater(m["shared"]["sustained"], 0.0001)
        self.assertLess(m["mute"]["sustained"], 1e-8)
        self.assertAlmostEqual(m["soft"]["attack"] / m["held"]["attack"], 0.125, places=4)
        self.assertGreater(m["chord"]["attack"], m["held"]["attack"])
        self.assertGreater(m["retrigger"]["retrigger"], 0.0001)
        report = os.getenv("PIANO_AUDIO_REPORT")
        if report:
            Path(report).write_text(json.dumps(results, indent=2), encoding="utf-8")
        print("Audio PCM:", json.dumps({"measurements": m, "decodedBytes": results["samples"]["decodedBytes"]}))

    def import_track(self, track: bytes, name: str = "visual.mid") -> None:
        data = self.track_file(track)
        self.page.locator('input[type=file]').set_input_files({"name": name, "mimeType": "audio/midi", "buffer": data})
        expect(self.page.get_by_test_id("midi-name")).to_have_text(name)

    @staticmethod
    def track_file(track: bytes) -> bytes:
        return bytes.fromhex("4d546864000000060000000101e04d54726b") + len(track).to_bytes(4, "big") + track


    def test_midi_really_depresses_both_keyboards(self) -> None:
        p = self.page
        self.import_track(bytes.fromhex("00903c6400904064009043648f00803c00008040000080430000ff2f00"))
        canvas = p.locator(".instrument-art")
        before = canvas.evaluate("c => c.toDataURL()")
        key = p.locator('[data-midi="64"]')
        rest = key.evaluate("e => getComputedStyle(e).transform")
        p.get_by_role("button", name="Phát nhạc", exact=True).click()
        p.wait_for_function("window.__audioRms() > 0.0001")
        expect(p.locator(".key.playback")).to_have_count(3)
        down = key.evaluate("e => getComputedStyle(e).transform")
        changed = canvas.evaluate("c => c.toDataURL()") != before
        print("MIDI chord: sources =", p.evaluate("window.__audioProbe.starts"),
              "transform rest/playing =", rest, down, "instrument changed =", changed, flush=True)
        self.assertNotEqual(rest, down)
        self.assertTrue(changed)
        expect(p.locator(".key.playback")).to_have_count(0)

    def enable_roll(self) -> None:
        p = self.page
        p.add_script_tag(path=ROOT / "tests/visual_probe.js")
        p.get_by_role("button", name="Nốt rơi", exact=True).click()
        expect(p.locator(".falling-canvas")).to_be_visible()

    def visual_report(self, name: str, data: object) -> None:
        print(name, json.dumps(data), flush=True)
        if os.getenv("PIANO_PHASE05_EVIDENCE"):
            (ROOT / "tests" / f"phase05-{name}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    def test_falling_native_audio_attack_key_release_and_pedal(self) -> None:
        p = self.page
        self.enable_roll()
        # Half-second rest; C4, C#4, E4 for 0.5 s; pedal for another 0.5 s.
        self.import_track(bytes.fromhex("00b0407f8360903c6400903d58009040588360803c0000803d00008040008360b040008740ff2f00"))
        p.wait_for_function("window.__roll.frames.at(-1)?.bars.length === 3")
        preview = p.evaluate("""() => {
          const c = document.querySelector('.falling-canvas').getBoundingClientRect()
          return window.__roll.frames.at(-1).bars.map((bar,i) => {
            const k = document.querySelector('[data-midi="'+[60,61,64][i]+'"]').getBoundingClientRect()
            return {dx:bar.x+bar.w/2+c.left-k.left-k.width/2, height:bar.h,
                    expected:c.height/6, gap:c.height-bar.y-bar.h}
          })
        }""")
        for bar in preview:
            self.assertLess(abs(bar["dx"]), 1.1)
            self.assertLess(abs(bar["height"] - bar["expected"]), 0.1)
            self.assertLess(abs(bar["gap"] - bar["expected"]), 0.1)
        p.get_by_role("button", name="Phát nhạc", exact=True).click()
        p.wait_for_function("window.__audioProbe.scheduled.length >= 3")
        p.wait_for_function("window.__audioRms() > 0.0001")
        rms = p.evaluate("window.__audioRms()")
        expect(p.locator(".key.playback")).to_have_count(3)
        expect(p.locator(".key.sustained")).to_have_count(3)
        expect(p.locator(".key.playback")).to_have_count(0)
        expect(p.locator(".key.sustained")).to_have_count(0)
        changes = p.evaluate("""() => {
          const t = window.__audioProbe.scheduled[0], frames = window.__roll.frames
          const hit = frames.find(f=>f.bars.length && f.bars.every(b=>Math.abs(b.y+b.h-f.height)<0.01))
          const gone = frames.find(f=>f.wall>hit.wall && !f.bars.length)
          const down = window.__keyChanges.find(k=>k.down)
          const up = window.__keyChanges.find(k=>k.pedal&&!k.down)
          return {barOnMs:(hit.audio-t)*1000, keyOnMs:(down.audio-t)*1000,
            barOffMs:(gone.audio-t-.5)*1000,keyOffMs:(up.audio-t-.5)*1000,
            scheduledStart:t, simultaneousStarts:window.__audioProbe.scheduled.slice(0,3)}
        }""")
        for field in ("barOnMs", "keyOnMs", "barOffMs", "keyOffMs"):
            self.assertTrue(-3 <= changes[field] < 60, (field, changes))
        self.assertEqual(len(set(changes["simultaneousStarts"])), 1)
        self.visual_report("sync", {**changes, "rms": rms, "preview": preview})

    def test_falling_seek_pause_transpose_filters_resize_and_cleanup(self) -> None:
        p = self.page
        self.enable_roll()
        self.import_track(bytes.fromhex("0090306400903d648f0080300000803d008f00ff2f00"))
        p.wait_for_function("window.__roll.frames.at(-1)?.bars.length === 2")
        p.get_by_role("button", name="Phát nhạc", exact=True).click()
        expect(p.locator(".key.playback")).to_have_count(2)
        p.get_by_role("button", name="Tạm dừng", exact=True).click()
        expect(p.locator(".key.playback")).to_have_count(0)
        image = p.locator(".falling-canvas").evaluate("c=>c.toDataURL()")
        p.wait_for_timeout(160)
        self.assertEqual(image, p.locator(".falling-canvas").evaluate("c=>c.toDataURL()"))
        p.get_by_role("slider", name="Vị trí MIDI").fill("2.5")
        p.wait_for_function("!window.__roll.frames.at(-1).bars.length")
        p.get_by_role("slider", name="Vị trí MIDI").fill("1")
        p.wait_for_function("window.__roll.frames.at(-1).bars.length === 2")
        p.get_by_role("spinbutton", name="Chuyển giọng MIDI").fill("2")
        p.locator(".view-settings summary").click()
        p.get_by_label("Hiện tay").select_option("left")
        p.wait_for_function("window.__roll.frames.at(-1).bars.length===1 && window.__roll.frames.at(-1).bars[0].color==='#60a9ff'")
        p.locator(".view-settings summary").click()
        p.get_by_role("slider", name="Tốc độ MIDI").fill("10")
        p.get_by_role("button", name="Tiếp tục", exact=True).click()
        expect(p.locator('[data-midi="50"].playback, [data-midi="63"].playback')).to_have_count(2)
        p.get_by_role("button", name="Toàn màn hình", exact=True).click()
        expect(p.get_by_role("button", name="Thoát toàn màn hình")).to_be_visible()
        p.get_by_role("button", name="Thoát toàn màn hình").click()
        p.set_viewport_size({"width": 850, "height": 630})
        p.wait_for_function("Math.abs(document.querySelector('.falling-canvas').width - document.querySelector('.keys-scroll').clientWidth * Math.min(devicePixelRatio,2)) < 2")
        p.get_by_role("slider", name="Tốc độ MIDI").fill("200")
        p.evaluate("""Object.defineProperty(document,'hidden',{configurable:true,value:true});
                    document.dispatchEvent(new Event('visibilitychange')); delete document.hidden""")
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state", "paused")
        p.get_by_role("button", name="Dừng", exact=True).click()
        expect(p.get_by_role("slider", name="Vị trí MIDI")).to_have_value("0")
        self.import_track(bytes.fromhex("00901564874080150000ff2f00"), "second.mid")
        p.get_by_role("button", name="Phát nhạc", exact=True).click()
        expect(p.locator('[data-midi="23"].playback')).to_have_count(1)
        expect(p.locator(".key.playback")).to_have_count(0)
        p.get_by_role("button", name="Phát nhạc", exact=True).click()
        expect(p.locator('[data-midi="23"].playback')).to_have_count(1)
        p.get_by_role("button", name="Piano Studio", exact=True).click()
        count = p.evaluate("window.__roll.frames.length")
        p.wait_for_timeout(150)
        self.assertEqual(count, p.evaluate("window.__roll.frames.length"))

    def test_auto_follow_and_manual_override(self) -> None:
        p = self.page
        self.import_track(bytes.fromhex("00906c649e00806c0000ff2f00"))
        p.locator(".view-settings summary").click()
        p.get_by_label("Vùng phím").select_option("manual")
        p.locator(".view-settings summary").click()
        scroller = p.locator(".keys-scroll")
        before = scroller.evaluate("e=>e.scrollLeft")
        p.get_by_role("button", name="Phát nhạc", exact=True).click()
        p.wait_for_function("""() => {
          const key=document.querySelector('[data-midi="108"]').getBoundingClientRect()
          return key.right <= document.querySelector('.keys-scroll').getBoundingClientRect().right+1
        }""")
        self.assertGreater(scroller.evaluate("e=>e.scrollLeft"), before)
        p.get_by_role("button", name="Cuộn trái").click()
        scroller.evaluate("e=>e.scrollLeft=0")
        p.wait_for_timeout(300)
        self.assertEqual(scroller.evaluate("e=>e.scrollLeft"), 0)
        p.locator(".view-settings summary").click()
        p.get_by_label("Tự cuộn theo nốt").uncheck()
        p.wait_for_timeout(1800)
        self.assertEqual(scroller.evaluate("e=>e.scrollLeft"), 0)
        p.get_by_label("Vùng phím").select_option("all")
        self.assertLessEqual(scroller.evaluate("e=>e.scrollWidth - e.clientWidth"), 1)

    def test_large_score_frame_benchmark(self) -> None:
        self.run_large_score(False)

    def test_guided_large_score_frame_benchmark(self) -> None:
        self.run_large_score(True)

    def run_large_score(self, guided: bool, scoring: bool = False) -> None:
        p = self.page
        self.enable_roll()
        track = bytearray()
        for i in range(2048):
            bass = (48, 45, 53, 43)[i // 8 % 4]
            melody = (64, 67, 71, 72, 69, 67, 62, 65)[i % 8]
            pitches = (bass, bass + 7, melody)
            for pitch in pitches:
                track.extend([0, 144, pitch, 85])
            for j, pitch in enumerate(pitches):
                track.extend([120 if j == 0 else 0, 128, pitch, 0])
        track.extend([0, 255, 47, 0])
        heap_before = p.evaluate("performance.memory?.usedJSHeapSize ?? null")
        self.import_track(bytes(track), "Étude en sol.mid")
        if guided or scoring:
            self.practice_right("guided")
        p.get_by_role("button", name="Bắt đầu Game" if scoring else "Phát nhạc", exact=True).click()
        p.wait_for_function("window.__audioRms() > .0001")
        p.evaluate("window.__roll.frames.length=0")
        p.wait_for_function("window.__roll.frames.length>2 && window.__roll.frames.at(-1).wall-window.__roll.frames[0].wall>2400")
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state", "playing")
        result = p.evaluate("""() => {
          const f=window.__roll.frames, intervals=f.slice(1).map((v,i)=>v.wall-f[i].wall).sort((a,b)=>a-b)
          return {frames:f.length,windowMs:f.at(-1).wall-f[0].wall,
            fps:1000*(f.length-1)/(f.at(-1).wall-f[0].wall),medianFrameMs:intervals[Math.floor(intervals.length/2)],
            p95FrameMs:intervals[Math.floor(intervals.length*.95)],maxBars:Math.max(...f.map(v=>v.bars.length)),
            minBars:Math.min(...f.map(v=>v.bars.length)), contexts:window.__audioProbe.contexts.length}
        }""")
        self.assertGreater(result["minBars"], 5)
        self.assertLess(result["maxBars"], 100)
        self.assertEqual(result["contexts"], 1)
        if os.getenv("PIANO_PHASE05_EVIDENCE"):
            p.evaluate("window.scrollTo(0,0)")
            p.screenshot(path=ROOT / "tests/phase05-playing.png", animations="disabled")
        heap_playing = p.evaluate("performance.memory?.usedJSHeapSize ?? null")
        p.get_by_role("button", name="Tạm dừng", exact=True).click()
        p.route("**/__tests/midi-audio.js", lambda route: route.fulfill(path=self.midi_harness, content_type="application/javascript"))
        timing = p.evaluate("""async data => {
          const {parseMidi} = await import('/__tests/midi-audio.js')
          const bytes = Uint8Array.from(data), begin = performance.now(), song = parseMidi(bytes)
          return {parseMs:performance.now()-begin, parsedNotes:song.notes.length}
        }""", list(self.track_file(bytes(track))))
        self.assertEqual(timing["parsedNotes"], 6144)
        result.update(timing, heapBeforeImportBytes=heap_before, heapDuringPlaybackBytes=heap_playing)
        report = self.visual_report07 if scoring else self.visual_report06 if guided else self.visual_report
        if os.getenv("PIANO_PHASE08_EVIDENCE"):
            name="game" if scoring else "guided" if guided else "falling"
            (ROOT/"tests"/f"phase08-benchmark-{name}.json").write_text(json.dumps(result,indent=2),"utf-8")
        if guided and not scoring:
            self.visual_report07("guided-control",result)
        report("benchmark", {**result, "notes": 6144, "lookAheadSongSeconds": 3,
                           "viewport": [1366,768], "browser": self.browser.version})

    def visual_report07(self, name: str, data: object) -> None:
        if os.getenv("PIANO_PHASE07_EVIDENCE"):
            (ROOT / "tests" / f"phase07-{name}.json").write_text(json.dumps(data,indent=2),"utf-8")

    def shot07(self, name: str, selector: str) -> None:
        if os.getenv("PIANO_PHASE07_EVIDENCE"):
            self.page.locator(selector).screenshot(path=ROOT / "tests" / f"phase07-{name}.png",animations="disabled")

    def test_scoring_large_score_frame_benchmark(self) -> None:
        self.run_large_score(False, True)

    def test_scoring_wait_history_offline(self) -> None:
        p=self.page
        urls: list[str]=[]
        p.on("request",lambda r:urls.append(r.url))
        self.lesson_file()
        self.practice_right("wait")
        p.get_by_role("button",name="Bắt đầu Practice",exact=True).click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","waiting")
        p.keyboard.press("f")
        p.get_by_role("button",name="Thử lại",exact=True).click()
        p.keyboard.press("a")
        expect(p.locator("[data-target]")).to_have_count(3)
        p.get_by_role("button",name="Bỏ qua nốt",exact=True).click()
        result=p.get_by_test_id("practice-result")
        expect(result).to_contain_text("1/2")
        expect(result).to_contain_text("1 lần đánh sai")
        p.get_by_role("button",name="English",exact=True).click()
        expect(result).to_contain_text("Mean response")
        p.get_by_role("button",name="History",exact=True).click()
        expect(p.get_by_test_id("practice-result")).to_contain_text("groups completed")
        self.assertTrue(all(url.startswith(self.url+"/") for url in urls))
        data=p.request.get(self.url+"/api/sessions").json()[0]
        self.assertIsNone(data["rank"])
        self.assertIsNone(data["accuracy"])
        self.assertGreater(data["wait"]["responseMs"],0)
        self.visual_report07("wait",data)

    def test_scoring_activity_cleanup(self) -> None:
        p=self.page
        self.lesson_file()
        def run_pass() -> None:
            p.get_by_role("button",name="Bắt đầu Game",exact=True).click()
            expect(p.get_by_test_id("practice-live")).to_be_visible()
            p.get_by_role("button",name="Kết thúc lượt",exact=True).click()
            expect(p.get_by_test_id("practice-result")).to_contain_text("Bỏ dở")
            p.get_by_role("button",name="Đóng kết quả",exact=True).click()
        run_pass()
        cdp=p.context.new_cdp_session(p)
        cdp.send("Performance.enable")
        def listeners() -> int:
            cdp.send("HeapProfiler.collectGarbage")
            return int(next(m["value"] for m in cdp.send("Performance.getMetrics")["metrics"] if m["name"]=="JSEventListeners"))
        before=listeners()
        p.evaluate("""() => {
          const request=window.requestAnimationFrame.bind(window),cancel=window.cancelAnimationFrame.bind(window)
          const active=new Set();window.__passFrames=active
          window.requestAnimationFrame=fn=>{const id=request(t=>{active.delete(id);fn(t)});active.add(id);return id}
          window.cancelAnimationFrame=id=>{active.delete(id);cancel(id)}
        }""")
        for _ in range(4):
            run_pass()
        p.wait_for_timeout(160)
        after=listeners()
        pending=p.evaluate("window.__passFrames.size")
        self.assertLessEqual(after,before+2)
        self.assertEqual(pending,0)
        data=p.request.get(self.url+"/api/sessions").json()
        saved=[r for r in data if r["name"]=="lesson.mid" and r["activity"]=="game" and r["status"]=="aborted"]
        self.assertEqual(len(saved),5)
        self.visual_report07("activity-cleanup",{"passes":5,"listenersBefore":before,"listenersAfter":after,"pendingRAF":pending})

    def test_scoring_loop_reference_pcm(self) -> None:
        p = self.page
        p.route("**/__tests/practice.js", lambda route: route.fulfill(path=self.midi_harness,content_type="application/javascript"))
        result = p.evaluate("async()=> (await import('/__tests/practice.js')).practicePCM()")
        self.assertLess(result["referenceDifference"],1e-6,result)
        for key in ("first","second","manualAfterLoop"):
            self.assertGreater(result[key],.0001,result)
        self.visual_report07("pcm",result)

    def test_scoring_game_results_replay_loop_history(self) -> None:
        p = self.page
        name = "Clock study.mid"
        # C4 at 0, E4 at 0.75, G4 at 1.5. Half a second of silence after the last release.
        self.import_track(bytes.fromhex("00903c6478803c00845890406478804000845890436483608043008360ff2f00"),name)
        p.locator(".lesson-options summary").click()
        p.get_by_label("Tiếng mẫu phần luyện").check()
        p.locator(".lesson-options summary").click()
        p.get_by_role("button",name="Bắt đầu Game",exact=True).click()
        p.wait_for_function("window.__audioProbe.scheduled.length>0")
        p.wait_for_function("window.__audioProbe.contexts[0].context.currentTime-window.__audioProbe.scheduled[0] > .73")
        p.keyboard.down("d")
        p.wait_for_function("window.__audioRms()>.0001")
        p.keyboard.up("d")
        p.keyboard.press("w")
        expect(p.get_by_test_id("practice-live")).to_contain_text("Combo 0")
        self.shot07("game",".desk")
        result = p.get_by_test_id("practice-result")
        expect(result).to_contain_text("Hoàn thành")
        rows = p.request.get(self.url+"/api/sessions").json()
        game = next(r for r in rows if r["name"]==name and r["activity"]=="game")
        self.assertGreater(game["score"],0,game)
        self.assertEqual(game["counts"]["miss"],2)
        self.assertEqual(game["counts"]["wrong"],1)
        self.assertEqual(game["counts"]["maxCombo"],1)
        self.shot07("result",".practice-panel")
        p.evaluate("window.__audioProbe.scheduled.length=0")
        p.get_by_role("button",name="Nghe bản thu",exact=True).click()
        expect(p.get_by_role("dialog")).to_be_visible()
        p.wait_for_function("window.__audioRms()>.0001")
        expect(p.get_by_role("dialog")).to_have_count(0,timeout=10000)
        expect(p.get_by_test_id("midi-name")).to_have_text(name)
        self.assertEqual(len(p.request.get(self.url+"/api/sessions").json()),len(rows))
        with p.expect_download() as downloaded:
            p.get_by_role("button",name="Tải MIDI bản thu",exact=True).click()
        self.assertTrue(Path(str(downloaded.value.path())).read_bytes().startswith(b"MThd"))
        p.get_by_role("button",name="Luyện đoạn yếu").click()
        p.get_by_label("Tốc độ thích nghi",exact=True).check()
        p.get_by_label("Số lượt (0 = vô hạn)",exact=True).fill("2")
        self.shot07("loop",".practice-options")
        p.get_by_role("button",name="Bắt đầu Practice",exact=True).click()
        expect(p.get_by_role("slider",name="Tốc độ MIDI")).to_have_value("95",timeout=8000)
        expect(result).to_contain_text("Lượt 2")
        self.assertEqual(p.evaluate("window.__audioProbe.contexts.length"),1)
        p.reload()
        p.get_by_role("button",name="Lịch sử",exact=True).click()
        expect(p.locator(".history-list")).to_contain_text(name)
        expect(p.locator(".history-list time").first).to_have_text(
            re.compile(r"^\d{2}/\d{2}/\d{4}, \d{2}:\d{2}:\d{2}$")
        )
        latest=p.request.get(self.url+"/api/sessions").json()
        loops=[r for r in latest if r["fingerprint"]==game["fingerprint"] and r["activity"]=="practice"]
        self.assertEqual(sorted(r["iteration"] for r in loops),[1,2])
        self.assertEqual(len(latest),len(rows)+2)
        p.get_by_label("Bản nhạc",exact=True).select_option(game["fingerprint"])
        self.assertEqual(p.locator(".history-list button").count(),3)
        p.get_by_label("Ngày luyện",exact=True).fill("2000-01-01")
        expect(p.locator(".history")).to_contain_text("Chưa có lượt luyện phù hợp")
        p.get_by_label("Ngày luyện",exact=True).fill("")
        self.shot07("history",".history")
        self.visual_report07("workflow",{"game":game,"loops":loops,"contexts":1,"replayRestored":True,
                                       "exportBytes":Path(str(downloaded.value.path())).stat().st_size,"afterReload":len(latest)})

    def test_falling_speed_and_tempo_share_timeline_clock(self) -> None:
        p = self.page
        self.enable_roll()
        p.set_viewport_size({"width": 1920, "height": 1080})
        self.import_track(bytes.fromhex("00903c648360ff51030f42408740803c008740ff2f00"))
        results = []
        for speed in (10, 200):
            p.get_by_role("slider", name="Tốc độ MIDI").fill(str(speed))
            p.get_by_role("slider", name="Vị trí MIDI").fill("0.48")
            expect(p.get_by_test_id("midi-info")).to_contain_text("120.0 BPM")
            p.evaluate("window.__roll.frames.length=0; window.__audioProbe.scheduled.length=0")
            p.get_by_role("button", name="Tiếp tục", exact=True).click()
            p.wait_for_function("""window.__roll.frames.at(-1)?.audio-window.__audioProbe.scheduled[0] > 0.35""")
            result = p.evaluate("""speed => {
              const f=window.__roll.frames.at(-1), start=window.__audioProbe.scheduled[0]
              const fromBar=2.5-(f.height-f.bars[0].y)*3/f.height
              const expected=.48+(f.audio-start)*speed/100
              const lower=.48+(f.audioAtFrameStart-start)*speed/100
              return {speed,expected,lower,fromBar,slider:+document.querySelector('.midi-panel > input[type=range]').value}
            }""", speed)
            # The paint probe brackets the clock read during the frame.
            error = max(result["lower"]-result["fromBar"],result["fromBar"]-result["expected"],0)
            self.assertLess(error, 0.015, result)
            self.assertLess(abs(result["fromBar"]-result["slider"]), 0.11, result)
            expect(p.get_by_test_id("midi-info")).to_contain_text("60.0 BPM")
            p.get_by_role("button", name="Tạm dừng", exact=True).click()
            results.append(result)
        self.visual_report("speed", results)

    def lesson_file(self) -> None:
        melody = bytes.fromhex("00ff0302524800903c648170803c008170903c6400904064009043648360803c0000804000008043008360ff2f00")
        bass = bytes.fromhex("00ff03024c4878912958788129008170913258874081320000ff2f00")
        data = bytes.fromhex("4d546864000000060001000201e0")
        for track in (melody, bass):
            data += b"MTrk" + len(track).to_bytes(4,"big") + track
        self.page.locator("input[type=file]").set_input_files({"name":"lesson.mid","mimeType":"audio/midi","buffer":data})
        expect(self.page.get_by_test_id("midi-name")).to_have_text("lesson.mid")

    def lesson_shot(self, name: str) -> None:
        if os.getenv("PIANO_PHASE06_EVIDENCE"):
            self.page.evaluate("window.scrollTo(0,0)")
            self.page.screenshot(path=ROOT / "tests" / f"phase06-{name}.png")

    def practice_right(self, mode: str) -> None:
        p = self.page
        p.locator(".lesson-options summary").click()
        p.get_by_label("Tay luyện", exact=True).select_option("right")
        p.locator(".lesson-options summary").click()
        p.locator(f'[data-mode="{mode}"]').click()

    def test_learning_wait_live_chord_and_resume(self) -> None:
        p = self.page
        urls: list[str] = []
        p.on("request", lambda r: urls.append(r.url))
        self.lesson_file()
        self.practice_right("wait")
        p.get_by_role("button", name="Phát nhạc", exact=True).click()
        state = p.get_by_test_id("midi-state")
        expect(state).to_have_attribute("data-state","waiting")
        expect(p.locator("[data-target]")).to_have_count(1)
        preview = p.locator(".falling-canvas").evaluate("c=>c.toDataURL()")
        p.wait_for_timeout(340)
        self.assertEqual(preview, p.locator(".falling-canvas").evaluate("c=>c.toDataURL()"))
        self.assertEqual(p.evaluate("window.__audioRms()"), 0)
        p.keyboard.press("f")
        expect(p.locator(".lesson-error")).to_contain_text("F4")
        expect(state).to_have_attribute("data-state","waiting")
        p.keyboard.down("a")
        p.wait_for_function("window.__audioRms() > .0001")
        p.keyboard.up("a")
        p.wait_for_function("""document.querySelector('[data-midi="41"]').classList.contains('playback')""")
        expect(state).to_have_attribute("data-state","waiting")
        expect(p.locator("[data-target]")).to_have_count(3)
        self.lesson_shot("wait-chord")
        p.keyboard.press("g")
        p.keyboard.press("f")
        expect(p.locator('[data-target="67"]')).to_have_attribute("data-done","true")
        p.keyboard.press("d")
        self.lesson_shot("wait-partial")
        p.get_by_role("button",name="Tạm dừng",exact=True).click()
        p.keyboard.press("a")
        expect(state).to_have_attribute("data-state","paused")
        p.get_by_role("button",name="Tiếp tục",exact=True).click()
        expect(state).to_have_attribute("data-state","waiting")
        expect(p.locator('[data-done="true"]')).to_have_count(2)
        p.keyboard.press("a")
        expect(state).to_have_attribute("data-state","playing")
        expect(state).to_have_attribute("data-state","ended")
        self.assertTrue(all(url.startswith(self.url + "/") for url in urls))

    def test_learning_offline_native_reference_pcm(self) -> None:
        p = self.page
        p.route("**/__tests/lesson-pcm.js",lambda route:route.fulfill(path=self.midi_harness,content_type="application/javascript"))
        data = p.evaluate("async()=> (await import('/__tests/lesson-pcm.js')).learningPCM()")
        for field in ("manual","validTail","resumedBass"):
            self.assertGreater(data[field], 1e-5, data)
        for field in ("waiting","referenceDifference","quietAfterTail","afterStop"):
            self.assertLess(data[field], 1e-8, data)
        self.visual_report06("offline-pcm", data)

    def test_learning_live_pcm_barrier_skip_and_manual_isolation(self) -> None:
        p = self.page
        self.lesson_file()
        self.practice_right("wait")
        p.get_by_role("button",name="Phát nhạc",exact=True).click()
        state = p.get_by_test_id("midi-state")
        expect(state).to_have_attribute("data-state","waiting")
        p.wait_for_timeout(380)
        silence = p.evaluate("window.__audioRms()")
        self.assertEqual(silence, 0)
        self.assertEqual(p.evaluate("window.__audioProbe.starts"), 0)
        p.get_by_role("button",name="Bỏ qua nốt").click()
        p.wait_for_function("window.__audioRms()>.0001")
        accompaniment = p.evaluate("window.__audioRms()")
        expect(state).to_have_attribute("data-state","waiting")
        expect(p.get_by_role("slider",name="Vị trí MIDI")).to_have_value("0.5")
        p.wait_for_timeout(1100)
        after_tail = p.evaluate("window.__audioRms()")
        self.assertEqual(after_tail, 0)
        self.assertEqual(p.evaluate("window.__audioProbe.starts"), 1)
        p.keyboard.down("d")
        p.wait_for_function("window.__audioRms()>.0001")
        manual = p.evaluate("window.__audioRms()")
        p.keyboard.press("a")
        p.keyboard.press("g")
        expect(p.locator('[data-midi="50"].playback')).to_have_count(1)
        p.get_by_role("button",name="Dừng",exact=True).click()
        expect(p.locator('[data-midi="64"].held')).to_have_count(1)
        p.wait_for_timeout(110)
        held_after_stop = p.evaluate("window.__audioRms()")
        self.assertGreater(held_after_stop, .00001)
        p.keyboard.up("d")
        p.wait_for_timeout(1100)
        self.assertEqual(p.evaluate("window.__audioRms()"), 0)
        result = {"firstBarrier":silence,"bassAfterSkip":accompaniment,"secondBarrierAfterTail":after_tail,
                  "manualAtBarrier":manual,"manualAfterStop":held_after_stop,"afterRelease":0}
        self.visual_report06("pcm",result)

    def visual_report06(self, name: str, data: object) -> None:
        print("Phase06", name, json.dumps(data), flush=True)
        if os.getenv("PIANO_PHASE06_EVIDENCE"):
            (ROOT / "tests" / f"phase06-{name}.json").write_text(json.dumps(data, indent=2), "utf-8")

    def test_learning_auto_octave_wide_chord_and_mapping(self) -> None:
        p = self.page
        self.import_track(bytes.fromhex("0090156400903c6400906c64874080150000803c0000806c0000ff2f00"))
        p.locator('[data-mode="wait"]').click()
        p.get_by_role("button",name="Cài đặt").click()
        p.get_by_role("textbox",name="Gán phím 1",exact=True).press("z")
        p.keyboard.press("Escape")
        p.locator(".lesson-options summary").click()
        p.get_by_label("Auto Octave",exact=True).check()
        p.locator(".lesson-options summary").click()
        p.get_by_role("button",name="Phát nhạc",exact=True).click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","waiting")
        expect(p.locator('[data-target="60"] kbd')).to_have_text("Z")
        expect(p.locator('[data-target="108"] kbd')).to_contain_text("quãng 8")
        p.keyboard.down("z")
        p.keyboard.down("Space")
        expect(p.get_by_label("Quãng laptop")).to_have_value("4")
        p.keyboard.up("z")
        expect(p.get_by_label("Quãng laptop")).to_have_value("4")
        p.keyboard.up("Space")
        expect(p.get_by_label("Quãng laptop")).to_have_value("0")
        p.keyboard.press("h")
        expect(p.get_by_label("Quãng laptop")).to_have_value("8")
        expect(p.locator('[data-target="108"] kbd')).to_have_text("Z")
        p.locator('[data-midi="108"]').click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","playing")
        p.get_by_role("button",name="English").click()
        p.get_by_role("button",name="Fullscreen",exact=True).click()
        expect(p.get_by_role("button",name="Exit fullscreen")).to_be_visible()
        p.get_by_role("button",name="Exit fullscreen").click()
        p.set_viewport_size({"width":360,"height":780})
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_learning_modes_guided_and_manual_record_roundtrip(self) -> None:
        p = self.page
        self.lesson_file()
        self.practice_right("guided")
        p.get_by_role("slider",name="Tốc độ MIDI").fill("50")
        p.get_by_role("button",name="Ghi",exact=True).click()
        p.get_by_role("button",name="Tiếp tục",exact=True).click()
        p.keyboard.press("a")
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","playing")
        self.lesson_shot("guided-playing")
        expect(p.locator('[data-target="67"]')).to_be_visible()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","ended")
        p.locator('[data-mode="falling"]').click()
        expect(p.locator(".falling-canvas")).to_be_visible()
        p.locator('[data-mode="auto"]').click()
        p.get_by_role("button",name="Phát nhạc",exact=True).click()
        expect(p.locator('[data-midi="60"].playback')).to_have_count(1)
        p.locator('[data-mode="free"]').click()
        expect(p.get_by_role("button",name="Tiếp tục",exact=True)).to_be_disabled()
        expect(p.get_by_test_id("lesson-guide")).to_have_count(0)
        p.get_by_role("button",name="Dừng",exact=True).click()
        p.locator('[data-mode="wait"]').click()
        p.get_by_role("button",name="Phát nhạc",exact=True).click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","waiting")
        p.keyboard.press("a")
        expect(p.locator('[data-target="67"]')).to_be_visible()
        p.get_by_role("button",name="Dừng ghi",exact=True).click()
        with p.expect_download() as dl:
            p.get_by_role("button",name="Xuất MIDI",exact=True).click()
        path = dl.value.path()
        assert path
        p.locator("input[type=file]").set_input_files({"name":"practice.mid","mimeType":"audio/midi","buffer":Path(path).read_bytes()})
        expect(p.get_by_test_id("midi-info")).to_contain_text("2 nốt")
        expect(p.locator("[data-target]")).to_have_count(1)

    def test_learning_suspend_switches_and_filter_independence(self) -> None:
        p = self.page
        self.lesson_file()
        self.practice_right("wait")
        p.get_by_role("button",name="Phát nhạc",exact=True).click()
        state = p.get_by_test_id("midi-state")
        expect(state).to_have_attribute("data-state","waiting")
        p.locator(".view-settings summary").click()
        p.get_by_label("Hiện tay").select_option("left")
        p.locator(".view-settings summary").click()
        expect(p.locator('[data-target="60"]')).to_have_count(1)
        p.evaluate("window.__audioProbe.contexts[0].context.suspend()")
        expect(state).to_have_attribute("data-state","paused")
        p.get_by_role("button",name="Tiếp tục",exact=True).click()
        expect(state).to_have_attribute("data-state","waiting")
        p.evaluate("window.dispatchEvent(new Event('blur'))")
        expect(state).to_have_attribute("data-state","paused")
        p.get_by_role("button",name="Tiếp tục",exact=True).click()
        expect(state).to_have_attribute("data-state","waiting")
        p.get_by_role("button",name="Bỏ qua nốt").click()
        expect(state).to_have_attribute("data-state","waiting")
        p.keyboard.press("d")
        expect(p.locator("[data-done=true]")).to_have_count(1)
        p.get_by_role("button",name="Thử lại",exact=True).click()
        expect(p.locator("[data-done=true]")).to_have_count(0)
        # Repeated mode switches return to the same idle DOM/listener footprint.
        p.get_by_role("button",name="Dừng",exact=True).click()
        p.locator('[data-mode="auto"]').click()
        cdp = p.context.new_cdp_session(p)
        cdp.send("Performance.enable")
        def listeners() -> int:
            metrics = cdp.send("Performance.getMetrics")["metrics"]
            return int(next(m["value"] for m in metrics if m["name"]=="JSEventListeners"))
        cdp.send("HeapProfiler.collectGarbage")
        before = listeners()
        p.evaluate("""() => {
          const request=window.requestAnimationFrame.bind(window), cancel=window.cancelAnimationFrame.bind(window)
          const pending=new Set(); window.__lessonFrames=pending
          window.requestAnimationFrame=fn=>{const id=request(t=>{pending.delete(id);fn(t)});pending.add(id);return id}
          window.cancelAnimationFrame=id=>{pending.delete(id);cancel(id)}
        }""")
        for _ in range(3):
            for mode in ("wait","guided","falling","free","auto"):
                p.locator(f'[data-mode="{mode}"]').click()
        p.wait_for_timeout(160)
        cdp.send("HeapProfiler.collectGarbage")
        after = listeners()
        pending = p.evaluate("window.__lessonFrames.size")
        self.assertLessEqual(after, before+2)
        self.assertEqual(pending, 0)
        self.assertEqual(p.evaluate("window.__audioProbe.contexts.length"), 1)
        self.visual_report07("cleanup", {"switches":15,"nativeListenersBefore":before,"nativeListenersAfter":after,
                          "pendingNewRAF":pending,"audioContexts":1})
        self.visual_report06("cleanup", {"switches":15,"nativeListenersBefore":before,"nativeListenersAfter":after,
                          "pendingNewRAF":pending,"audioContexts":1})

    def test_midi_ui_import_transport_record_export_roundtrip(self) -> None:
        p = self.page
        external: list[str] = []
        def local_only(route: Route) -> None:
            if route.request.url.startswith(self.url+"/"):
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()
        p.route("**/*",local_only)
        # Hand-authored format 0 fixture: C4/E4/G4 chord for two seconds.
        track = bytes([0,144,60,100,0,144,64,90,0,144,67,80,143,0,128,60,0,
                       0,128,64,0,0,128,67,0,0,255,47,0])
        midi = b"MThd\x00\x00\x00\x06\x00\x00\x00\x01\x01\xe0MTrk" + len(track).to_bytes(4,"big") + track
        p.locator('input[type="file"]').set_input_files({"name":"known.mid","mimeType":"audio/midi","buffer":midi})
        expect(p.get_by_test_id("midi-name")).to_have_text("known.mid")
        p.get_by_role("button", name="Phát nhạc", exact=True).click()
        p.wait_for_function("window.__audioRms() > 0.0001")
        expect(p.get_by_test_id("chord")).to_contain_text("C")
        p.get_by_role("slider",name="Tốc độ MIDI").fill("150")
        p.get_by_role("slider",name="Vị trí MIDI").fill("0.5")
        p.get_by_role("button",name="Tạm dừng",exact=True).click()
        expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","paused")
        p.get_by_role("button",name="Tiếp tục",exact=True).click()
        p.get_by_role("spinbutton",name="Chuyển giọng MIDI").fill("2")
        p.get_by_role("button",name="100%",exact=True).focus()
        p.keyboard.down("a")
        expect(p.locator('[data-midi="60"]')).to_have_class(re.compile("held"))
        p.get_by_role("button",name="Dừng",exact=True).click()
        expect(p.locator('[data-midi="60"]')).to_have_class(re.compile("held"))
        p.wait_for_function("window.__audioRms() > 0.00001")
        p.keyboard.up("a")
        # A failed import must not remove the current song.
        p.locator('input[type="file"]').set_input_files({"name":"bad.mid","mimeType":"audio/midi","buffer":b"bad"})
        expect(p.get_by_test_id("midi-error")).to_be_visible()
        expect(p.get_by_test_id("midi-name")).to_have_text("known.mid")
        p.get_by_role("button",name="Ghi",exact=True).click()
        p.keyboard.down("a")
        p.keyboard.down("Space")
        p.wait_for_timeout(250)
        p.keyboard.up("a")
        p.get_by_role("button",name="Dừng ghi",exact=True).click()
        p.keyboard.up("Space")
        expect(p.get_by_role("button",name="Xuất MIDI",exact=True)).to_be_enabled()
        shot = os.getenv("PIANO_PHASE04_SCREENSHOT")
        if shot:
            p.screenshot(path=shot+"-recording.png",full_page=True)
        with p.expect_download() as download:
            p.get_by_role("button",name="Xuất MIDI",exact=True).click()
        exported = download.value.path()
        self.assertIsNotNone(exported)
        assert exported
        p.locator('input[type="file"]').set_input_files({"name":"roundtrip.mid","mimeType":"audio/midi","buffer":Path(exported).read_bytes()})
        expect(p.get_by_test_id("midi-info")).to_contain_text("1")
        p.get_by_role("button",name="English").click()
        p.get_by_role("button",name="Play",exact=True).click()
        p.wait_for_function("window.__audioRms() > 0.00001")
        if shot:
            p.screenshot(path=shot+"-playing.png",full_page=True)
        p.get_by_role("button",name="Fullscreen",exact=True).click()
        expect(p.get_by_role("button",name="Exit fullscreen",exact=True)).to_be_visible()
        p.get_by_role("button",name="Exit fullscreen",exact=True).click()
        p.set_viewport_size({"width":360,"height":780})
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertEqual(external,[])

    def test_midi_production_parser_transport_real_pcm(self) -> None:
        p = self.page
        p.route("**/__tests/midi-audio.js",lambda route:route.fulfill(path=self.midi_harness,content_type="application/javascript"))
        result = p.evaluate("async()=> (await import('/__tests/midi-audio.js')).measureMidi()")
        for key in ("normal","fast","slow","seek","pedalHeld"):
            self.assertGreater(result[key],0.00001,key)
        for key in ("canceled","manualStopDifference","speedPitchDifference","pedalAfter","manualPedalDoesNotHoldPlayback",
                    "timingDifference100","timingDifference200","timingDifference10","manualAfterPlaybackStop","playbackPedalDoesNotHoldManual"):
            self.assertLess(result[key],1e-8,key)
        target = os.getenv("PIANO_MIDI_AUDIO_REPORT")
        if target:
            Path(target).write_text(json.dumps(result,indent=2),encoding="utf-8")
        print("MIDI PCM:",json.dumps(result))

    def test_recording_ignores_synthetic_dom_play_events(self) -> None:
        p = self.page
        p.get_by_role("button",name="Ghi",exact=True).click()
        expect(p.get_by_role("button",name="Dừng ghi",exact=True)).to_be_visible()
        p.evaluate("window.dispatchEvent(new KeyboardEvent('keydown',{code:'KeyA',bubbles:true}))")
        p.locator('[data-midi="60"]').dispatch_event("pointerdown",{"pointerId":99,"button":0})
        expect(p.locator(".key.held")).to_have_count(0)
        p.get_by_role("button",name="Dừng ghi",exact=True).click()
        expect(p.get_by_role("button",name="Xuất MIDI",exact=True)).to_be_disabled()


if __name__ == "__main__":
    unittest.main(verbosity=2)
