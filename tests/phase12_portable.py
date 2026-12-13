"""Run the actual ZIP outside the workspace with a clean data directory and a restricted PATH."""

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import tempfile
import time
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "tests"
HEADERS = {"X-Studio-Library": "1"}
CHORD = bytes.fromhex(
    "4d546864000000060000000101e04d54726b0000001d00903c6400904064009043648f00803c00008040000080430000ff2f00"
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--version", default="1.0.0")
    args = parser.parse_args()
    evidence = {"zipSha256": digest_file(args.archive), "zipBytes": args.archive.stat().st_size}
    with tempfile.TemporaryDirectory(prefix="Piano kiểm thử ngoài dự án ") as directory:
        temp = Path(directory)
        with zipfile.ZipFile(args.archive) as z:
            assert z.testzip() is None
            z.extractall(temp)
        package = next(temp.glob("AI-Piano-Studio-*-Windows"))
        assert package.parent == temp and ROOT not in package.parents
        checks = []
        for line in (package / "checksums.sha256").read_text().splitlines():
            expected, name = line.split("  ", 1)
            assert digest_file(package / name) == expected, name
            checks.append(name)
        assert not any(
            ("/tests/" in n or "PyTorch" in n or ".sqlite3" in n or "node_modules" in n) for n in checks
        )
        assert (package / "VERSION").read_text().strip() == args.version
        win = os.environ["SystemRoot"]
        data = temp / "Dữ liệu thử phiên một"
        env = {
            **os.environ,
            "PIANO_STUDIO_DATA": str(data),
            "UVICORN_HOST": "127.0.0.1",
            "PIANO_NO_BROWSER": "1",
            "PATH": str(Path(win) / "System32") + ";" + win,
            "PYTHONHOME": str(temp / "Nonexistent Python home"),
            "PYTHONPATH": str(temp / "Nonexistent Python modules"),
        }
        cmd = str(Path(win) / "System32/cmd.exe")
        runtime = package / "runtime/python.exe"
        runtime_check = json.loads(
            subprocess.check_output(
                [
                    str(runtime),
                    "-c",
                    "import sys,json; print(json.dumps(dict(python=sys.version,path=sys.path,isolated=sys.flags.isolated)))",
                ],
                cwd=temp,
                env=env,
            )
        )
        assert runtime_check["isolated"] == 1 and all(str(package) in path for path in runtime_check["path"])

        fallback = subprocess.run(
            [
                str(runtime), "-c",
                'from unittest.mock import patch; from scripts.launch import show; '
                'patch("os.startfile", side_effect=OSError("simulated unregistered browser")).start(); '
                'show("http://127.0.0.1:8765")',
            ],
            cwd=temp,
            env={**env, "PIANO_NO_BROWSER": "0"},
            capture_output=True,
            check=True,
            timeout=15,
        )
        assert b"Open http://127.0.0.1:8765 manually" in fallback.stderr

        @contextmanager
        def server(port: int, suffix: str, host: str = "127.0.0.1") -> Iterator[str]:
            log = temp / f"launcher-{suffix}.log"
            effective = {**env, "UVICORN_PORT": str(port), "UVICORN_HOST": host}
            with log.open("wb") as output:
                proc = subprocess.Popen(
                    [cmd, "/d", "/c", "start.cmd"],
                    cwd=package,
                    env=effective,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            try:
                deadline = time.monotonic() + 25
                match = None
                while time.monotonic() < deadline:
                    match = re.search(
                        r"Uvicorn running on (http://(?:127\.0\.0\.1|\[::1\]):\d+)", log.read_text(errors="replace")
                    )
                    if match:
                        break
                    if proc.poll() is not None:
                        raise RuntimeError(log.read_text(errors="replace"))
                    time.sleep(0.10)
                assert match, log.read_text(errors="replace")
                yield match[1]
            finally:
                if proc.poll() is None:
                    stop = subprocess.run(
                        [cmd, "/d", "/c", "stop.cmd"],
                        cwd=package,
                        env=effective,
                        capture_output=True,
                        timeout=60,
                    )
                    assert stop.returncode == 0, stop.stdout + stop.stderr
                    assert proc.wait(timeout=12) == 0
                (T / f"phase12-portable-{suffix}.log").write_bytes(log.read_bytes())

        edge = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe"
        with socket.socket() as occupied, sync_playwright() as driver:
            occupied.bind(("127.0.0.1", 0))
            occupied.listen(1)
            held = occupied.getsockname()[1]
            browser = driver.chromium.launch(executable_path=str(edge))
            context = browser.new_context(accept_downloads=True, viewport={"width": 1366, "height": 768})
            p = context.new_page()
            p.add_init_script(path=T / "audio_probe.js")
            errors = []
            external = []
            p.on("pageerror", lambda exc: errors.append(str(exc)))
            p.route(
                "**/*",
                lambda route: route.continue_()
                if route.request.url.startswith(("http://127.0.0.1:",))
                else (external.append(route.request.url), route.abort()),
            )

            def btn(name):
                return p.get_by_role("button", name=name, exact=True)

            with server(held, "first") as url:
                assert int(url.rsplit(":", 1)[1]) != held
                with socket.create_connection(("127.0.0.1", held), timeout=1):
                    pass
                duplicate = subprocess.run(
                    [cmd, "/d", "/c", "start.cmd"],
                    cwd=package,
                    env={**env, "UVICORN_PORT": str(held)},
                    capture_output=True,
                    timeout=15,
                )
                assert duplicate.returncode == 0 and url.encode() in duplicate.stdout
                p.goto(url)
                expect(p.locator("footer b")).to_have_text(args.version)
                p.keyboard.down("a")
                p.wait_for_function("window.__audioRms()>.0001")
                evidence["manualPCM"] = p.evaluate("window.__audioRms()")
                p.keyboard.up("a")
                samples = {}
                for example, label in (
                    ("melody", "Giai điệu"),
                    ("chords", "Hợp âm"),
                    ("two-hands", "Hai tay"),
                    ("repeats", "Lặp nốt"),
                ):
                    assert p.request.get(url + f"/examples/{example}.mid").body().startswith(b"MThd")
                    p.locator(".guide-button").click()
                    if example == "melody":
                        p.screenshot(path=T / "phase12-guide.png")
                    count = p.evaluate("window.__audioProbe.starts")
                    btn(label).click()
                    expect(p.get_by_test_id("midi-name")).to_have_text(label)
                    p.wait_for_function(
                        "(count) => window.__audioProbe.starts>count && window.__audioRms()>.0001",
                        arg=count,
                    )
                    samples[example] = p.evaluate("window.__audioRms()")
                    btn("Dừng").click()
                evidence["examplePCM"] = samples
                # All shipped examples must traverse production validation and storage.
                for name in ("melody", "chords", "two-hands", "repeats"):
                    content = p.request.get(url + f"/examples/{name}.mid").body()
                    trial = p.request.post(
                        url + f"/api/library/import?name={name}.mid", data=content, headers=HEADERS
                    )
                    assert trial.ok and trial.json()["id"] == sha(content)
                midi = (T / "phase09-final.mid").read_bytes()
                saved = p.request.post(
                    url + "/api/library/import?name=Bai-thu.mid", data=midi, headers=HEADERS
                )
                assert saved.ok
                midi_id = saved.json()["id"]
                p.locator(".midi-file").set_input_files(
                    {"name": "game.mid", "mimeType": "audio/midi", "buffer": midi}
                )
                expect(p.get_by_test_id("midi-name")).to_have_text("game.mid")
                btn("Bắt đầu Game").click()
                expect(p.get_by_test_id("practice-result")).to_be_visible(timeout=30000)
                history = p.request.get(url + "/api/sessions").json()
                assert len(history) == 1 and history[0]["fingerprint"] == midi_id
                btn("Audio → MIDI").click()
                expect(p.get_by_role("heading", name="Chuyển âm thanh thành MIDI")).to_be_visible()
                p.locator(".ai-studio input[type=file]").set_input_files(T / "phase09-final.wav")
                btn("Phân tích âm thanh").click()
                expect(btn("Chỉnh sửa MIDI")).to_be_enabled(timeout=30000)
                btn("B · Nghe MIDI AI").click()
                p.wait_for_function("window.__audioRms()>.0001")
                evidence["aiPCM"] = p.evaluate("window.__audioRms()")
                btn("Chỉnh sửa MIDI").click()
                expect(p.get_by_test_id("arrangement-roll")).to_be_visible()
                arrangements = {}
                for level in ("beginner", "intermediate", "advanced"):
                    p.get_by_label("Mức độ", exact=True).select_option(level)
                    btn("Tạo bản phối").click()
                    expect(btn("Hoàn tác")).to_be_enabled()
                    arrangements[level] = p.get_by_test_id("arrangement-count").inner_text()
                evidence["arrangements"] = arrangements
                p.get_by_label("Mức độ", exact=True).select_option("beginner")
                btn("Tạo bản phối").click()
                btn("Lưu vào thư viện").click()
                expect(p.get_by_text("Đã lưu bản MIDI mới.", exact=True)).to_be_visible()
                btn("Cài đặt").click()
                btn("Sao lưu và khôi phục").click()
                expect(btn("Tải bản sao lưu")).to_be_enabled()
                p.screenshot(path=T / "phase12-data.png")
                with p.expect_download() as result:
                    btn("Tải bản sao lưu").click()
                backup = Path(result.value.path()).read_bytes()
                assert backup.startswith(b"PK")
                btn("Đóng").click()
                p.set_viewport_size({"width": 380, "height": 780})
                assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
                assert p.locator(".top nav").evaluate("""nav => {
                    const header = nav.closest('.top').getBoundingClientRect()
                    return Array.from(nav.querySelectorAll('button')).every(button =>
                        button.getBoundingClientRect().bottom <= header.bottom)
                }""")
                p.screenshot(path=T / "phase12-mobile.png")
                p.set_viewport_size({"width": 1920, "height": 1080})
                btn("Studio").click()
                expect(p.get_by_role("heading", name="Phòng đàn")).to_be_visible()
                p.screenshot(path=T / "phase12-full-hd.png")
            restarted_port = int(url.rsplit(":", 1)[1])
            with server(restarted_port, "restart") as restarted:
                assert p.request.get(restarted + "/api/library/assets/" + midi_id).body() == midi
                assert p.request.get(restarted + "/api/sessions").json() == history
                before = p.request.get(restarted + "/api/library/songs").json()["total"]
                mark = p.request.post(
                    restarted + "/api/library/import?name=temporary.mid", data=CHORD, headers=HEADERS
                )
                assert mark.ok, mark.text()
                p.goto(restarted)
                btn("Cài đặt").click()
                btn("Sao lưu và khôi phục").click()
                p.once("dialog", lambda dlg: dlg.accept())
                p.get_by_label("ZIP khôi phục").set_input_files(
                    {"name": "backup.zip", "mimeType": "application/zip", "buffer": backup}
                )
                expect(p.get_by_text("ZIP hợp lệ và đã sẵn sàng.", exact=True)).to_be_visible()
                assert p.request.get(restarted + "/api/library/songs").json()["total"] == before + 1
                p.evaluate("""() => {
                    const key = "ai-piano-studio.view.v1"
                    localStorage.setItem(key, JSON.stringify({...JSON.parse(localStorage.getItem(key)), lang:"en"}))
                }""")
            with server(restarted_port, "restore") as restored:
                assert p.request.get(restored + "/api/library/songs").json()["total"] == before
                assert p.request.get(restored + "/api/library/assets/" + midi_id).body() == midi
                assert p.request.get(restored + "/api/sessions").json() == history
                status = p.request.get(restored + "/api/data/status").json()
                assert status["pending"] is False and json.loads(status["restored"]["value"])["lang"] == "vi"
                jobs = p.request.get(restored + "/api/ai/jobs").json()
                assert jobs[0]["state"] == "completed"
                assert (
                    sha(p.request.get(restored + "/api/ai/jobs/" + jobs[0]["id"] + "/midi").body())
                    == jobs[0]["output"]
                )
                rollback, = (data / "backups").glob("before-restore-*")
                assert (rollback / "library-media" / (mark.json()["id"] + ".media")).read_bytes() == CHORD
                p.goto(restored)
                p.wait_for_function("""() =>
                    JSON.parse(localStorage.getItem('ai-piano-studio.view.v1')).lang === 'vi' &&
                    JSON.parse(localStorage.getItem('piano.preferencesBeforeRestore')).lang === 'en'
                """)
            with server(0, "ipv6", "::1") as ipv6:
                assert p.request.get(ipv6 + "/api/health").json() == {"status": "ok"}
            assert errors == [] and external == []
            evidence.update(
                artifactVersion=args.version,
                browser=browser.version,
                relocated=str(package),
                runtime=runtime_check,
                filesVerified=len(checks),
                initialPortCollision=held,
                duplicateReused=True,
                stopRestart=True,
                ipv6Loopback=True,
                browserFallback=True,
                browserPreferencesRoundTrip=True,
                restore=True,
                libraryHash=midi_id,
                history=history[0]["id"],
                backupBytes=len(backup),
                externalBrowserRequests=external,
                errors=errors,
            )
            browser.close()
    args.out.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
