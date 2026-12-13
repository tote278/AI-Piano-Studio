"""Live Chromium workflow; provision exactly two ordinary QA users, with a per-operator Windows DPAPI retry receipt."""

import hashlib
import json
import os
import secrets
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio.tunnel_policy import QUICK_ORIGIN  # noqa: E402

OUT = ROOT / "tests"
EDGE = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe"


def live(origin):
    assert QUICK_ORIGIN.fullmatch(origin)
    host = urlsplit(origin).hostname
    evidence = "phase161" if "--phase161" in sys.argv else "phase16"
    proof = {"url": origin, "browser": "Microsoft Edge", "steps": []}

    def passed(step):
        proof["steps"].append(step)
        (OUT / f"{evidence}-browser.json").write_text(json.dumps(proof, indent=2) + "\n")
        print("PASS", step, flush=True)

    cache = Path(tempfile.gettempdir()) / ("totet-qa16-" + hashlib.sha256(origin.encode()).hexdigest()[:16])

    def dpapi(value, decrypt=False):
        command = "$s = [Console]::In.ReadToEnd(); "
        command += (
            "[Net.NetworkCredential]::new('',(ConvertTo-SecureString $s)).Password"
            if decrypt
            else "ConvertFrom-SecureString (ConvertTo-SecureString $s -AsPlainText -Force)"
        )
        return subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            input=value,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def remember():
        cache.write_text(dpapi(json.dumps(users)), encoding="ascii")

    if cache.exists():
        users = json.loads(dpapi(cache.read_text(encoding="ascii"), decrypt=True))
    else:
        users = [
            {
                "name": "qa16_" + secrets.token_hex(5),
                "password": secrets.token_urlsafe(24),
                "registered": False,
            }
            for _ in range(2)
        ]
        remember()
    args = ["--autoplay-policy=no-user-gesture-required"]
    # New Quick Tunnel names can precede ISP DNS propagation. Browser still validates edge TLS and hostname.
    dns = Request(
        "https://cloudflare-dns.com/dns-query?name=" + host + "&type=A",
        headers={"Accept": "application/dns-json"},
    )
    with urlopen(dns, timeout=12) as response:
        import ipaddress

        records = [
            ipaddress.IPv4Address(a["data"]) for a in json.load(response).get("Answer", []) if a["type"] == 1
        ]
    if records and records[0].is_global:
        args.append("--host-resolver-rules=MAP " + host + " " + str(records[0]))
    with sync_playwright() as pw, pw.chromium.launch(executable_path=str(EDGE), args=args) as browser:
        pages = []

        def btn(title):
            return page.get_by_role("button", name=title, exact=True)

        class Referrer(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(f'<a href="{origin}/?utm_source=chatgpt.com">Open Studio</a>'.encode())

        for i in range(2):
            ctx = browser.new_context(locale="vi-VN", viewport={"width": 1250, "height": 850})
            page = ctx.new_page()
            page.set_default_timeout(15000)
            with ThreadingHTTPServer(("127.0.0.1", 0), Referrer) as referrer:
                server_thread = threading.Thread(target=referrer.serve_forever, daemon=True)
                server_thread.start()
                try:
                    page.goto(f"http://127.0.0.1:{referrer.server_port}/")
                finally:
                    referrer.shutdown()
                    server_thread.join()
            with page.expect_response(lambda res: res.url.startswith(origin + "/?")) as opened:
                page.get_by_role("link", name="Open Studio").click()
            assert opened.value.ok and "text/html" in opened.value.headers["content-type"]
            headers = opened.value.request.all_headers()
            assert headers["sec-fetch-site"] == "cross-site" and headers["sec-fetch-mode"] == "navigate"
            passed("external link to HTML " + str(i + 1))
            name, auth = users[i]["name"], users[i]["password"]
            if not users[i]["registered"]:
                btn("Đăng ký").click()
                page.get_by_label("Tên hiển thị", exact=True).fill("Phase 16 QA " + str(i + 1))
                page.get_by_label("Tên đăng nhập", exact=True).fill(name)
                page.get_by_label("Mật khẩu", exact=True).fill(auth)
                page.get_by_label("Xác nhận mật khẩu", exact=True).fill(auth)
                btn("Tạo tài khoản").click()
                expect(btn("Vào Studio")).to_be_visible()
                users[i]["registered"] = True
                remember()
            else:
                btn("Đăng nhập").click()
            page.get_by_label("Tên đăng nhập", exact=True).fill(name)
            page.get_by_label("Mật khẩu", exact=True).fill(auth)
            btn("Vào Studio").click()
            expect(btn("Tài khoản")).to_be_visible()
            pages.append(page)
            passed("authenticated UI " + str(i + 1))
        page = pages[0]
        btn("AI Creator").click()
        page.get_by_label("Mô tả").fill("Piano nhẹ nhàng, buồn, tempo 70 BPM, dễ chơi.")
        btn("Sáng tác").click()
        btn("Tạo biến thể").click()
        with page.expect_download() as exported:
            btn("Xuất MIDI").click()
        assert exported.value.path().read_bytes().startswith(b"MThd")
        btn("Lưu vào thư viện").click()
        expect(page.get_by_text("Đã lưu vào thư viện.", exact=True)).to_be_visible()
        page.screenshot(path=str(OUT / f"{evidence}-creator.png"))
        passed("Creator, variation, private save and MIDI export")
        btn("Chỉnh MIDI").click()
        expect(page.get_by_test_id("arrangement-roll")).to_be_visible()
        passed("MIDI editor")
        page.get_by_role("navigation", name="Điều hướng").get_by_role(
            "button", name="Thư viện", exact=True
        ).click()
        for collection in ("creator", "arranged", "uploaded"):
            with page.expect_response(
                lambda res, collection=collection: "/api/library/songs?" in res.url
                and f"view={collection}" in res.url
            ) as listed:
                page.get_by_label("Nhóm bài").select_option(collection)
            assert listed.value.ok
            if collection == "creator":
                assert listed.value.json()["total"] >= 1
        with page.expect_response(
            lambda res: "/api/library/songs?" in res.url and "difficulty=beginner" in res.url
        ) as by_level:
            page.get_by_label("Độ khó", exact=True).select_option("beginner")
        assert by_level.value.ok
        passed("empty search with collection and difficulty filters")
        btn("Khám phá").click()
        if "--phase161" in sys.argv:
            cards = page.locator(".edition-grid article")
            expect(cards).to_have_count(8)
            page.screenshot(path=str(OUT / "phase161-live-catalog.png"))
            page.get_by_role("searchbox").fill("Gymnopedie")
            expect(cards).to_have_count(3)
            with page.expect_download() as preview:
                cards.first.get_by_role("link", name="Tải MIDI").click()
            assert preview.value.path().read_bytes().startswith(b"MThd")
            page.get_by_role("combobox", name="Mở bằng", exact=False).select_option("wait")
            cards.first.get_by_role("button", name="Luyện ngay").click()
            expect(page.get_by_test_id("midi-state")).to_have_attribute("data-state", "waiting")
            btn("Dừng").click()
            btn("Thư viện").click()
            btn("Khám phá").click()
            passed("licensed collection search, MIDI download, direct Wait practice")
        page.get_by_role("searchbox", name="Tìm bản nhạc").fill("Burgmuller")
        page.get_by_role("button", name="Lưu vào thư viện").first.click()
        expect(page.locator(".lib-detail h2")).to_be_visible()
        share_id = None
        if "--moderate" in sys.argv and not users[0].get("share_id"):
            page.get_by_text("Chia sẻ vào kho cộng đồng", exact=True).click()
            page.get_by_role("checkbox", name="Tôi có quyền phân phối", exact=False).check()
            with page.expect_response(
                lambda res: res.url.split("?")[0] == origin + "/api/community"
                and res.request.method == "POST"
            ) as submitted:
                btn("Gửi duyệt").click()
            assert submitted.value.status == 201
            share_id = submitted.value.json()["id"]
            assert len(share_id) == 32 and all(c in "0123456789abcdef" for c in share_id)
            users[0]["share_id"] = share_id
            remember()
        if "--moderate" in sys.argv:
            share_id = users[0]["share_id"]
            # Only a local operator can make this public-domain QA edition visible.
            approved = page.evaluate(
                """async id => {
                const response=await fetch('/api/community?mine=true',{headers:{'X-Studio-Library':'1'}});
                if(!response.ok) throw Error('Submission status unavailable');
                return (await response.json()).items.some(song=>song.id===id&&song.state==='approved');
            }""",
                share_id,
            )
            if not approved:
                operator = subprocess.Popen(
                    [
                        "wsl.exe",
                        "-d",
                        "Ubuntu-24.04",
                        "--cd",
                        str(ROOT),
                        "--exec",
                        "/usr/bin/bash",
                        "deploy/homelab/dev/operator.sh",
                        "community",
                        "approve",
                        "--id",
                        share_id,
                    ],
                    creationflags=subprocess.CREATE_NEW_CONSOLE,
                )
                assert operator.wait(timeout=240) == 0
            passed("public-domain submission approved with local operator CLI")
        expect(page.locator(".lib-row").first).to_be_visible()
        page.screenshot(path=str(OUT / f"{evidence}-hub.png"))
        passed("Mutopia edition saved to owner")
        page.get_by_label("Mở bằng chế độ").select_option("wait")
        btn("Mở trong Studio").click()
        expect(page.locator(".header-song")).to_be_visible()
        expect(page.get_by_test_id("midi-state")).to_have_attribute("data-state", "waiting")
        btn("Dừng").click()
        passed("guided wait practice with shared transport")
        btn("Audio → MIDI").click()
        page.locator(".ai-studio input[type=file]").set_input_files(OUT / "phase09-final.mp3")
        btn("Phân tích âm thanh").click()
        edit = btn("Chỉnh sửa MIDI")
        expect(edit).to_be_enabled(timeout=90000)
        with page.expect_download() as download:
            page.get_by_role("link", name="Tải MIDI").click()
        assert download.value.path().read_bytes().startswith(b"MThd")
        edit.click()
        expect(page.get_by_test_id("arrangement-note").first).to_be_visible()
        passed("MP3 import, Basic Pitch queue, MIDI download and edit")
        page = pages[1]
        btn("Tài khoản").click()
        # On a repeated run B may already own the Mutopia copy from the moderated exercise.
        copies = page.evaluate("""async () => (await (await fetch('/api/library/songs?view=all',
            {headers:{'X-Studio-Library':'1'}})).json()).items""")
        assert all(song["provider"] == "Community" and song["title"] == "l'Arabesque" for song in copies)
        expected = len(copies)
        expect(page.get_by_text(f"{expected} bài đã lưu · 0 bản phối")).to_be_visible()
        passed("second owner sees only their own library")
        if share_id:
            btn("Đóng").click()

            def open_catalog():
                page.get_by_role("navigation", name="Điều hướng").get_by_role(
                    "button", name="Thư viện", exact=True
                ).click()
                btn("Kho cộng đồng").click()

            open_catalog()
            row = page.locator("article").filter(has=page.locator(f'a[href*="{share_id}/midi"]'))
            row.get_by_role("button", name="Lưu vào thư viện").click()
            expect(page.locator(".lib-detail h2")).to_have_text("l'Arabesque")
            page = pages[0]
            open_catalog()
            page.get_by_role("checkbox", name="Bài tôi chia sẻ").check()
            btn("Hủy chia sẻ").click()
            expect(btn("Hủy chia sẻ")).to_have_count(0)
            page = pages[1]
            btn("Kho cộng đồng").click()
            expect(page.locator(f'a[href*="{share_id}/midi"]')).to_have_count(0)
            assert (
                page.evaluate(
                    """async id => (await fetch('/api/community/'+id+'/midi',
                {headers:{'X-Studio-Library':'1'}})).status""",
                    share_id,
                )
                == 404
            )
            users[0].pop("share_id", None)
            remember()
            passed("second owner copied community MIDI; author withdrew original")


if __name__ == "__main__":
    live(sys.argv[1])
