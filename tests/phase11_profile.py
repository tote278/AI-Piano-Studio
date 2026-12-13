"""Matched browser workload. Run exactly the requested seconds and write every cycle."""

import argparse
import base64
import json
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.browser_test import BrowserTests  # noqa: E402
from tests.ai_system import HEADERS, long_wav  # noqa: E402

T = ROOT / "tests"
STEPS = """
async () => {
 const gaps=[]; let last=performance.now()
 for(let i=0;i<30;i++){await new Promise(requestAnimationFrame); const now=performance.now();gaps.push(now-last);last=now}
 return gaps
}
"""
PROBE = """
(() => {
 const counts = new Set(), ids = new WeakMap()
 let next = 0
 for (const [target, name] of [[window,'window'],[document,'document']]) {
  const add=target.addEventListener.bind(target), remove=target.removeEventListener.bind(target)
  const key=(type,fn,opts)=>{if(!fn)return null;if(!ids.has(fn))ids.set(fn,++next)
     return name+'/'+type+'/'+ids.get(fn)+'/'+!!(typeof opts==='boolean'?opts:opts?.capture)}
  target.addEventListener=function(type,fn,opts){
    if(!opts?.once&&fn)counts.add(key(type,fn,opts))
    return add(type,fn,opts)
  }
  target.removeEventListener=function(type,fn,opts){counts.delete(key(type,fn,opts));return remove(type,fn,opts)}
 }
 window.__phase11Listeners=()=>counts.size
})()
"""


def report_processes(backend, browsers):
    script = """
    $all = Get-CimInstance Win32_Process
    $ids=@(%d)
    for ($i=0;$i -lt 3;$i++) {$ids+=@($all|Where-Object ParentProcessId -in $ids|ForEach-Object ProcessId)}
    $workers=@($ids|Where-Object {$_ -ne %d})
    $browserIds=@(%s)
    Get-Process | Where-Object {$_.Id -in $ids -or $_.Id -in $browserIds} |
    Select-Object Id, @{n='kind';e={if($_.Id -eq %d){'backend'}elseif($_.Id -in $workers){'worker'}else{'edge'}}},
        @{n='rss';e={$_.WorkingSet64}}, @{n='cpu';e={$_.CPU}} | ConvertTo-Json -Compress
    """ % (backend, backend, ",".join(str(pid) for pid in browsers), backend)
    # Invoke only at cycle boundaries. CDP measures the page separately.
    if sys.platform != "win32":
        return []
    raw = subprocess.check_output(["powershell", "-NoProfile", "-Command", script], timeout=15)
    rows = json.loads(raw)
    return rows if isinstance(rows, list) else [rows]


def percentile(values, p):
    return sorted(values)[min(len(values) - 1, int((len(values) - 1) * p))]


def fixture():
    track = bytearray()
    for i in range(2048):
        bass = (48, 45, 53, 43)[i // 8 % 4]
        for note in (bass, bass + 7, 64 + i % 8):
            track.extend([0, 144, note, 85])
        for j, note in enumerate((bass, bass + 7, 64 + i % 8)):
            track.extend([120 if j == 0 else 0, 128, note, 0])
    track.extend([0, 255, 47, 0])
    return BrowserTests.track_file(bytes(track))


class Profile(BrowserTests):
    factory = "tests.ai_offline_app:create_app"

    def run_profile(self, out, seconds, process_samples=False, in_page_upload=False, detached_dom=False):
        p = self.page
        p.add_init_script(PROBE)
        external = []
        p.route(
            "**/*",
            lambda r: r.continue_()
            if r.request.url.startswith(self.url + "/")
            else (external.append(r.request.url), r.abort()),
        )
        startup = time.perf_counter()
        p.reload()
        expect(p.get_by_role("heading", name="Phòng đàn")).to_be_visible()
        startup_ms = (time.perf_counter() - startup) * 1000
        cdp = p.context.new_cdp_session(p)
        cdp.send("Performance.enable")
        cdp.send("HeapProfiler.enable")
        browser_cdp = self.browser.new_browser_cdp_session()
        api = self.url + "/api"
        rows = []
        report = {
            "startupMs": startup_ms,
            "browser": self.browser.version,
            "rows": rows,
            "targetSeconds": seconds,
            "external": external,
        }

        def btn(s):
            return p.get_by_role("button", name=s, exact=True)

        def processes():
            snapshot = browser_cdp.send("SystemInfo.getProcessInfo")["processInfo"]
            by_pid = {r["id"]: r["type"] for r in snapshot}
            rows = report_processes(self.server.pid, by_pid)
            for item in rows:
                if item["kind"] == "edge":
                    item["kind"] = by_pid.get(item["Id"], "edge")
            return rows

        def sample(name):
            before = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
            began = time.monotonic()
            frames = p.evaluate(STEPS)
            frame_time = time.monotonic() - began
            after = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
            began = time.perf_counter()
            with urllib.request.urlopen(api + "/health", timeout=6) as r:
                self.assertEqual(json.load(r), {"status": "ok"})
            rows.append(
                {
                    "cycle": cycle,
                    "phase": name,
                    "p95FrameMs": percentile(frames, 0.95),
                    "medianFrameMs": statistics.median(frames),
                    "pageCpuBusyPct": 100 * (after["TaskDuration"] - before["TaskDuration"]) / frame_time,
                    "apiMs": 1000 * (time.perf_counter() - began),
                    "heapBytes": after["JSHeapUsedSize"],
                    "nodes": after["Nodes"],
                    "listenersCdp": after["JSEventListeners"],
                    "globalListeners": p.evaluate("window.__phase11Listeners()"),
                    "contexts": p.evaluate("window.__audioProbe.contexts.length"),
                    "pcmRms": p.evaluate("window.__audioRms()"),
                }
            )

            if process_samples:
                rows[-1]["processes"] = processes()

        def load(data, name):
            field = p.locator(".midi-file")
            if in_page_upload:
                field.evaluate("""(input, data) => {
                  const bytes = Uint8Array.from(atob(data.base64), c => c.charCodeAt(0))
                  const transfer = new DataTransfer()
                  transfer.items.add(new File([bytes], data.name, {type:"audio/midi"}))
                  input.files = transfer.files
                  input.dispatchEvent(new Event("change", {bubbles:true}))
                }""", {"name":name,"base64":base64.b64encode(data).decode("ascii")})
            else:
                field.set_input_files({"name": name, "mimeType": "audio/midi", "buffer": data})
            expect(p.get_by_test_id("midi-name")).to_have_text(name)

        def job(force):
            r = p.request.post(api + "/ai/jobs", data={"source": audio, "force": force}, headers=HEADERS)
            self.assertTrue(r.ok, r.text())
            result = r.json()
            r.dispose()
            return result

        def wait_job(key, states):
            for _ in range(230):
                response = p.request.get(api + "/ai/jobs/" + key)
                j = response.json()
                response.dispose()
                if j["state"] in states:
                    return j
                p.wait_for_timeout(50)
            raise AssertionError("worker did not reach " + str(states))

        def cleanup_job(key):
            r = p.request.delete(api + "/ai/jobs/" + key, headers=HEADERS)
            self.assertTrue(r.ok, r.text())
            r.dispose()
            wait_job(key, {"completed", "cancelled", "failed"})

        massive = fixture()
        short = (T / "phase09-final.mid").read_bytes()
        upload = p.request.post(api + "/library/import?name=profile.wav", data=long_wav(), headers=HEADERS)
        self.assertTrue(upload.ok, upload.text())
        audio = upload.json()["id"]
        upload.dispose()
        initial = job(True)
        wait_job(initial["id"], {"completed"})
        self.assertTrue(job(False)["cached"])
        started = time.monotonic()
        cycle = 0
        while cycle == 0 or time.monotonic() - started < seconds:
            if cycle == 0:
                sample("startup")
            p.locator('[data-mode="auto"]').click()
            p.keyboard.down("a")
            p.wait_for_function("window.__audioRms()>.0001").dispose()
            sample("manual")
            p.keyboard.up("a")
            load(massive, "Profile 6144.mid")
            btn("Phát nhạc").click()
            sample("midi")
            btn("Nốt rơi").click()
            sample("falling")
            btn("Phối nhạc").click()
            expect(p.get_by_test_id("arrangement-roll")).to_be_visible()
            btn("Thêm nốt").click()
            btn("Hoàn tác").click()
            p.get_by_test_id("arrangement-roll").evaluate("(el)=>{el.scrollLeft=1600;el.scrollTop=790}")
            sample("editor")
            btn("Về phòng đàn").click()
            load(short, "Profile short.mid")
            btn("Bắt đầu Game").click()
            sample("game")
            btn("Dừng").click()
            p.locator('[data-mode="wait"]').click()
            btn("Phát nhạc").click()
            expect(p.get_by_test_id("midi-state")).to_have_attribute("data-state", "waiting")
            sample("wait")
            btn("Dừng").click()
            if not p.get_by_label("Lặp A–B", exact=True).is_visible():
                btn("Thiết lập lượt luyện").click()
            p.get_by_label("Lặp A–B", exact=True).check()
            p.get_by_label("Số lượt (0 = vô hạn)", exact=True).fill("2")
            btn("Bắt đầu Practice").click()
            sample("practice")
            btn("Dừng").click()
            btn("Audio → MIDI").click()
            expect(p.get_by_role("heading", name="Chuyển âm thanh thành MIDI")).to_be_visible()
            sample("audioToMidi")
            btn("Thư viện").click()
            expect(p.get_by_role("heading", name="Thư viện nhạc")).to_be_visible()
            sample("library")
            btn("Studio").click()
            j = job(True)
            running = wait_job(j["id"], {"running", "completed"})
            p.keyboard.down("s")
            p.wait_for_function("window.__audioRms()>.0001").dispose()
            sample("parallel")
            p.keyboard.up("s")
            cleanup_job(j["id"])
            rows[-1]["workerObserved"] = running["state"] == "running"
            btn("Phối nhạc").click()
            btn("Về phòng đàn").click()
            p.evaluate("window.__audioProbe.scheduled=[]")
            cdp.send("HeapProfiler.collectGarbage")
            sample("cleanup")
            if not process_samples:
                rows[-1]["processes"] = processes()
            self.assertEqual(rows[-1]["contexts"], 1)
            cycle += 1
            report["elapsedSeconds"] = time.monotonic() - started
            report["errors"] = self.errors
            report["completedCycles"] = cycle
            pending = out.with_suffix(".tmp")
            pending.write_text(json.dumps(report, indent=2), "utf-8")
            pending.replace(out)
            self.assertFalse(self.errors)
            self.assertFalse(external)
            if time.monotonic() - started < seconds:
                remaining = (seconds - (time.monotonic() - started)) * 1000
                p.wait_for_timeout(min(1200, max(0, remaining)))
        if detached_dom:
            cdp.send("HeapProfiler.collectGarbage")
            report["detached"] = cdp.send("DOM.getDetachedDomNodes")["detachedNodes"]
        report["wallSeconds"] = time.monotonic() - started
        out.write_text(json.dumps(report, indent=2), "utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=int, default=0)
    ap.add_argument("--detached-dom", action="store_true")
    ap.add_argument("--in-page-upload", action="store_true")
    ap.add_argument("--process-samples", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    try:
        Profile.setUpClass()
        profile = Profile()
        try:
            profile.setUp()
            profile.run_profile(args.out, args.seconds, args.process_samples, args.in_page_upload, args.detached_dom)
        finally:
            profile.doCleanups()
    finally:
        Profile.doClassCleanups()


if __name__ == "__main__":
    main()
