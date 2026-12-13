"""Use the Windows Edge sampler against an actual WSL server with separate data."""
import argparse
import base64
import hashlib
import json
import os
import subprocess
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "tests"
HEADERS = {"X-Studio-Library": "1"}
WSL = ["wsl.exe", "-d", "Ubuntu-24.04", "--cd", str(ROOT), "--"]
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


@contextmanager
def server(folder, trace, port=0):
    command = [*WSL, "env", f"PIANO_STUDIO_DATA={folder}", f"PIANO_SERVER_PORT={port}",
               "bash", "scripts/linux_server.sh"]
    with trace.open("wb") as log:
        process = subprocess.Popen([*command, "run"], stdout=log, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 30
        url = None
        while time.monotonic() < deadline:
            lines = trace.read_text("utf-8", errors="replace").splitlines()
            for line in lines:
                if line.startswith("Studio server-local http://127.0.0.1:"):
                    url = line.rsplit(" ", 1)[1]
                    break
            if url:
                try:
                    with OPENER.open(url + "/api/health", timeout=2) as response:
                        assert json.load(response) == {"status": "ok"}
                    break
                except OSError:
                    pass
            if process.poll() is not None:
                raise AssertionError("\n".join(lines))
            time.sleep(0.2)
        else:
            raise AssertionError(trace.read_text(errors="replace"))
        yield url
    finally:
        if process.poll() is None:
            stopped = subprocess.run([*command, "stop"], capture_output=True, timeout=55)
            assert stopped.returncode == 0, stopped.stderr
            process.wait(timeout=15)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = [
        subprocess.check_output([*WSL, "mktemp", "-d", "/tmp/piano-phase13-browser.XXXXXXXX"], text=True).strip()
        for _ in range(2)
    ]
    results = {}
    errors, external = [], []
    with sync_playwright() as driver, tempfile.TemporaryDirectory() as work:
        edge = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe"
        browser = driver.chromium.launch(executable_path=str(edge))
        results["browser"] = browser.version
        p = browser.new_context(accept_downloads=True, viewport={"width": 1366, "height": 768}).new_page()
        p.add_init_script(path=T / "audio_probe.js")
        p.on("pageerror", lambda error: errors.append(str(error)))
        p.route("**/*", lambda route: route.continue_() if route.request.url.startswith(
            "http://127.0.0.1:") else (external.append(route.request.url), route.abort()))

        def button(name):
            return p.get_by_role("button", name=name, exact=True)

        def pcm(name):
            p.wait_for_function("window.__audioRms()>.0001")
            results[name] = p.evaluate("window.__audioRms()")

        with server(data[0], T / "phase13-browser-source.log") as url:
            results["windowsToWsl"] = url
            p.goto(url)
            expect(p.get_by_role("heading", name="Phòng đàn")).to_be_visible()
            assert p.evaluate("isSecureContext && !!crypto.subtle")
            results["webCrypto"] = p.evaluate("""async () => Array.from(
                new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode('phase13')))
            ).map(x=>x.toString(16).padStart(2,'0')).join('')""")
            assert results["webCrypto"] == hashlib.sha256(b"phase13").hexdigest()
            p.keyboard.down("a")
            pcm("manualPCM")
            p.keyboard.up("a")

            midi = (T / "phase09-final.mid").read_bytes()
            asset = p.request.post(url + "/api/library/import?name=Phase13.mid", data=midi, headers=HEADERS)
            assert asset.ok, asset.text()
            midi_id = asset.json()["id"]
            button("Thư viện").click()
            p.locator(".lib-row").filter(has_text="Phase13.mid").click()
            button("Mở trong Studio").click()
            pcm("autoPCM")
            button("Nốt rơi").click()
            expect(p.locator(".falling-canvas")).to_be_visible()
            button("Dừng").click()
            p.locator('[data-mode="wait"]').click()
            button("Phát nhạc").click()
            expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state", "waiting")
            button("Dừng").click()
            with p.expect_response(
                lambda response: response.url == url + "/api/sessions" and response.request.method == "POST",
                timeout=35000,
            ) as saved_game:
                button("Bắt đầu Game").click()
                expect(p.get_by_test_id("practice-result")).to_be_visible(timeout=35000)
            assert saved_game.value.ok, saved_game.value.text()
            history = p.request.get(url + "/api/sessions").json()
            assert history[0]["fingerprint"] == midi_id

            button("Audio → MIDI").click()
            p.locator(".ai-studio input[type=file]").set_input_files(T / "phase09-final.mp3")
            button("Phân tích âm thanh").click()
            expect(button("Chỉnh sửa MIDI")).to_be_enabled(timeout=30000)
            button("B · Nghe MIDI AI").click()
            pcm("aiPCM")
            row, = p.request.get(url + "/api/ai/jobs").json()
            button("Chỉnh sửa MIDI").click()
            expect(p.get_by_test_id("arrangement-roll")).to_be_visible()
            p.get_by_label("Mức độ", exact=True).select_option("intermediate")
            button("Tạo bản phối").click()
            button("Thêm nốt").click()
            button("Lưu vào thư viện").click()
            expect(p.get_by_text("Đã lưu bản MIDI mới.", exact=True)).to_be_visible()
            item = next(x for x in p.request.get(url + "/api/library/songs").json()["items"] if x.get("parentId"))
            p.screenshot(path=T / "phase13-linux-editor.png")

            button("Cài đặt").click()
            button("Hệ thống").click()
            expect(p.get_by_text("server-local", exact=True)).to_be_visible()
            p.screenshot(path=T / "phase13-linux-monitor.png")
            button("Đóng").click()
            button("Cài đặt").click()
            button("Sao lưu và khôi phục").click()
            with p.expect_download() as downloaded:
                button("Tải bản sao lưu").click()
            archive = Path(work) / "backup.zip"
            downloaded.value.save_as(archive)
            button("Đóng").click()
            results["contexts"] = p.evaluate("window.__audioProbe.contexts.length")
            assert results["contexts"] == 1
        with server(data[0], T / "phase13-browser-restart.log", int(url.rsplit(":", 1)[1])) as source:
            assert p.request.get(source + "/api/library/assets/" + midi_id).body() == midi
            assert p.request.get(source + "/api/sessions").json() == history
            assert p.request.get(source + "/api/library/assets/" + item["id"]).ok

        with server(data[1], T / "phase13-browser-target.log") as target:
            assert p.request.get(target + "/api/library/songs").json()["total"] == 0
            p.goto(target)
            button("Cài đặt").click()
            button("Sao lưu và khôi phục").click()
            p.once("dialog", lambda dialog: dialog.accept())
            p.get_by_label("ZIP khôi phục").set_input_files(archive)
            expect(p.get_by_text("ZIP hợp lệ và đã sẵn sàng.", exact=True)).to_be_visible()
            expect(p.get_by_text("Khởi động lại server-local", exact=False)).to_be_visible()
            assert p.request.get(target + "/api/library/songs").json()["total"] == 0
        with server(data[1], T / "phase13-browser-restore.log", int(target.rsplit(":", 1)[1])) as restored:
            assert p.request.get(restored + "/api/library/assets/" + midi_id).body() == midi
            assert p.request.get(restored + "/api/sessions").json() == history
            tests = [("/api/library/assets/" + item["id"], item["id"]),
                     ("/api/ai/jobs/" + row["id"] + "/midi", row["output"])]
            for path, checksum in tests:
                response = p.request.get(restored + path)
                assert response.ok and hashlib.sha256(response.body()).hexdigest() == checksum
            status = p.request.get(restored + "/api/data/status").json()
            assert not status["pending"] and json.loads(status["restored"]["value"])["lang"] == "vi"
            results["restoredBytes"] = archive.stat().st_size
            p.goto(restored)
            cdp = p.context.new_cdp_session(p)
            browser_cdp = browser.new_browser_cdp_session()

            def sample(label):
                p.evaluate("window.__audioProbe.scheduled=[]")
                cdp.send("HeapProfiler.collectGarbage")
                renderer_pids = [
                    str(proc["id"]) for proc in browser_cdp.send("SystemInfo.getProcessInfo")["processInfo"]
                    if proc["type"] == "renderer"
                ]
                command = "(Get-Process -Id " + ",".join(renderer_pids) + " | Measure-Object -Property WorkingSet64 -Maximum).Maximum"
                rss = int(subprocess.check_output(["powershell", "-NoProfile", "-Command", command], text=True))
                return {
                    "sample": label,
                    "rendererWorkingSetBytes": rss,
                    "jsHeapBytes": cdp.send("Runtime.getHeapUsage")["usedSize"],
                    "dom": cdp.send("Memory.getDOMCounters"),
                    "contexts": p.evaluate("window.__audioProbe.contexts.length"),
                }

            repeats = []
            for i in range(8):
                p.locator('[data-mode="auto"]').click()
                p.locator(".midi-file").evaluate("""(field, bytes) => {
                    const data = Uint8Array.from(atob(bytes), c => c.charCodeAt(0))
                    const transfer = new DataTransfer()
                    transfer.items.add(new File([data], 'Repeat.mid', {type:'audio/midi'}))
                    field.files = transfer.files
                    field.dispatchEvent(new Event('change', {bubbles:true}))
                }""", base64.b64encode(midi).decode())
                expect(p.get_by_test_id("midi-name")).to_have_text("Repeat.mid")
                button("Phát nhạc").click()
                p.wait_for_function("window.__audioRms()>.0001").dispose()
                button("Dừng").click()
                button("Phối nhạc").click()
                expect(p.get_by_test_id("arrangement-roll")).to_be_visible()
                button("Thêm nốt").click()
                button("Hoàn tác").click()
                button("Về phòng đàn").click()
                button("Bắt đầu Game").click()
                expect(button("Dừng")).to_be_enabled()
                button("Dừng").click()
                if i % 2 == 0:
                    job = p.request.post(
                        restored + "/api/ai/jobs", data={"source": row["source"], "force": True}, headers=HEADERS
                    ).json()["id"]
                    for _ in range(150):
                        state = p.request.get(restored + "/api/ai/jobs/" + job).json()["state"]
                        if state in {"completed", "failed", "cancelled"}:
                            break
                        time.sleep(0.1)
                    assert state == "completed", state
                sample_row = sample(i + 1)
                assert sample_row["contexts"] == 1
                repeats.append(sample_row)
            results["browserRepeat"] = repeats
        assert not external and not errors
        browser.close()
    results.update(errors=errors, external=external, historyId=history[0]["id"],
                   libraryHash=midi_id, arrangementHash=item["id"], aiHash=row["output"], isolatedData=data)
    args.out.write_text(json.dumps(results, indent=2), "utf-8")


if __name__ == "__main__":
    main()
