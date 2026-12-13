"""Smoke the actual Windows launcher on a free loopback port using an isolated DB."""

import json
import os
import re
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    if os.name != "nt":
        raise RuntimeError("This check exercises start.cmd on Windows.")
    with tempfile.TemporaryDirectory() as directory:
        log = Path(directory) / "launcher.log"
        with log.open("wb") as output:
            proc = subprocess.Popen(["cmd.exe", "/d", "/c", "start.cmd"], cwd=ROOT,
                                    stdout=output, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                    creationflags=subprocess.CREATE_NO_WINDOW,
                                    env={**os.environ, "UVICORN_PORT": "0", "PIANO_NO_BROWSER": "1", "PIANO_STUDIO_DATA": directory})
        try:
            deadline = time.monotonic() + 40
            while True:
                logs = log.read_text("utf-8", errors="replace")
                match = re.search(r"Uvicorn running on (http://127\.0\.0\.1:\d+)", logs)
                if match:
                    break
                if proc.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError(logs)
                time.sleep(0.1)
            url = match[1]
            with urllib.request.urlopen(url + "/api/health", timeout=4) as response:
                assert json.load(response)["status"] == "ok"
            with sync_playwright() as driver:
                executable = os.environ.get("PIANO_CHROMIUM")
                if not executable and not Path(driver.chromium.executable_path).is_file():
                    executable = str(Path(os.environ["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe")
                browser = driver.chromium.launch(executable_path=executable)
                p = browser.new_page(viewport={"width": 1366, "height": 768})
                errors: list[str] = []
                p.on("pageerror", lambda e: errors.append(str(e)))
                p.add_init_script(path=ROOT / "tests/audio_probe.js")
                p.goto(url)
                version = json.loads((ROOT / "package.json").read_text("utf-8"))["version"]
                expect(p.locator("footer b")).to_have_text(version)
                p.get_by_role("button", name="Nốt rơi", exact=True).click()
                track = bytes.fromhex("00903c6400904064009043648f00803c00008040000080430000ff2f00")
                data = bytes.fromhex("4d546864000000060000000101e04d54726b") + len(track).to_bytes(4, "big") + track
                p.locator("input[type=file]").set_input_files({"name": "smoke.mid", "mimeType": "audio/midi", "buffer": data})
                p.get_by_role("button", name="Phát nhạc", exact=True).click()
                expect(p.locator(".key.playback")).to_have_count(3)
                p.wait_for_function("window.__audioRms() > .0001")
                rms = p.evaluate("window.__audioRms()")
                expect(p.locator(".falling-canvas")).to_be_in_viewport()
                expect(p.locator(".key.playback")).to_have_count(0)
                expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","ended")
                p.locator('[data-mode="wait"]').click()
                p.get_by_role("button",name="Phát nhạc",exact=True).click()
                expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","waiting")
                for key in ("a","d","g"):
                    p.keyboard.press(key)
                expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state","playing")
                p.get_by_role("button",name="Bắt đầu Game",exact=True).click()
                expect(p.get_by_test_id("practice-result")).to_contain_text("Hoàn thành",timeout=10000)
                with urllib.request.urlopen(url+"/api/sessions",timeout=4) as response:
                    sessions=json.load(response)
                assert len(sessions)==1 and sessions[0]["counts"]["miss"]==3
                receipt = p.request.post(url+"/api/library/import?name=launcher.mid",data=data,
                                         headers={"X-Studio-Library":"1"})
                assert receipt.ok and receipt.json()["notes"]==3
                if errors:
                    raise RuntimeError(str(errors))
                evidence = {"launcher": "start.cmd", "url": url, "version": version, "browser": browser.version,
                            "libraryMidi":receipt.json()["id"], "savedGame": sessions[0]["status"], "health": "ok", "waitChordCompleted": True, "chordKeys": 3, "released": True, "rms": rms, "errors": errors}
                print(json.dumps(evidence))
                if os.environ.get("PIANO_PHASE08_EVIDENCE"):
                    (ROOT / "tests/phase08-launcher.json").write_text(json.dumps(evidence, indent=2), "utf-8")
                elif os.environ.get("PIANO_PHASE07_EVIDENCE"):
                    (ROOT / "tests/phase07-launcher.json").write_text(json.dumps(evidence, indent=2), "utf-8")
                elif os.environ.get("PIANO_PHASE06_EVIDENCE"):
                    (ROOT / "tests/phase06-launcher.json").write_text(json.dumps(evidence, indent=2), "utf-8")
                elif os.environ.get("PIANO_PHASE05_EVIDENCE"):
                    (ROOT / "tests/phase05-launcher.json").write_text(json.dumps(evidence, indent=2), "utf-8")
                browser.close()
        finally:
            if proc.poll() is None:
                subprocess.run(["cmd.exe", "/d", "/c", "stop.cmd"], cwd=ROOT,
                               env={**os.environ,"PIANO_NO_BROWSER":"1","PIANO_STUDIO_DATA":directory},
                               check=True, timeout=65, stdout=subprocess.DEVNULL)
                assert proc.wait(timeout=10) == 0



if __name__ == "__main__":
    main()
