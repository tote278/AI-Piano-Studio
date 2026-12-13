"""Browser acceptance for the disposable candidate Compose project on loopback 9460."""

import os
import secrets
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests import phase15c1_container as fixture  # noqa: E402

ORIGIN = "https://localhost:9460"


def check(ca: Path) -> None:
    fixture.BROWSER_PATH = Path.home() / ".local/share/ai-piano-studio-phase15b/browser-binaries"
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(fixture.BROWSER_PATH)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        env = fixture.install_nss(Path(tmp), ca)
        with pw.chromium.launch(env=env, **fixture.CHROMIUM) as browser:
            page = browser.new_page(
                viewport={"width": 390, "height": 844}, locale="vi-VN", has_touch=True, is_mobile=True
            )
            page.set_default_timeout(15000)

            def button(title):
                return page.get_by_role("button", name=title, exact=True)

            def screenshot(name):
                assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
                page.screenshot(path=str(ROOT / "tests" / f"phase161-{name}.png"))

            assert page.goto(ORIGIN).ok
            button("Đăng ký").click()
            screenshot("signup")
            password = secrets.token_urlsafe(24)
            page.get_by_label("Tên hiển thị", exact=True).fill("Studio QA")
            page.get_by_label("Tên đăng nhập", exact=True).fill("candidate_ui")
            page.get_by_label("Mật khẩu", exact=True).fill(password)
            page.get_by_label("Xác nhận mật khẩu", exact=True).fill(password)
            button("Tạo tài khoản").click()
            expect(page.get_by_text("Đã tạo tài khoản.", exact=False)).to_be_visible()
            page.get_by_label("Tên đăng nhập", exact=True).fill("candidate_ui")
            page.get_by_label("Mật khẩu", exact=True).fill(password)
            button("Vào Studio").click()
            button("Thư viện").click()
            button("Khám phá").click()
            cards = page.locator(".edition-grid article")
            expect(cards).to_have_count(8)
            screenshot("mobile")
            page.set_viewport_size({"width": 1280, "height": 850})
            screenshot("catalog")
            button("Trang sau").click()
            button("Trang trước").click()
            page.get_by_role("searchbox").fill("fur elise")
            expect(cards).to_have_count(1)
            genre = page.get_by_role("combobox", name="Thể loại", exact=False)
            genre.select_option("Classical")
            page.get_by_label("Độ khó ước tính").select_option("intermediate")
            composer = page.get_by_role("combobox", name="Tác giả", exact=False)
            composer.select_option(
                label=next(o for o in composer.locator("option").all_text_contents() if "Beethoven" in o)
            )
            with page.expect_download() as exported:
                page.get_by_role("link", name="Tải MIDI").click()
            assert exported.value.path().read_bytes().startswith(b"MThd")
            button("Lưu vào yêu thích").click()
            expect(button("Yêu thích")).to_have_attribute("aria-pressed", "true")
            page.get_by_label("Mở bằng chế độ").select_option("falling")
            button("Mở trong Studio").click()
            expect(page.get_by_test_id("midi-state")).to_have_attribute("data-state", "playing")
            button("Dừng").click()
            button("Thư viện").click()
            button("Khám phá").click()
            page.get_by_role("combobox", name="Mở bằng", exact=False).select_option("editor")
            button("Editor").first.click()
            expect(page.get_by_test_id("arrangement-note").first).to_be_visible()
            button("AI Creator").click()
            button("Sáng tác").click()
            button("Lưu vào thư viện").click()
            expect(page.get_by_text("Đã lưu vào thư viện.", exact=True)).to_be_visible()
            button("Luyện chờ đánh").click()
            expect(page.get_by_test_id("midi-state")).to_have_attribute("data-state", "waiting")
            print(
                "PASS candidate Chromium mobile/desktop: signup, sign-in, discovery, filters, pagination, "
                "MIDI download, favorite, Falling, Editor, Creator save and Wait."
            )


if __name__ == "__main__":
    check(Path(sys.argv[1]))
