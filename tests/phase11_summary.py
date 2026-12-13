"""Summarize matched runs and append measurements from disk, including partial soak data."""

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "tests"
MiB = 1048576


def read(name):
    return json.loads((T / f"phase11-{name}.json").read_text("utf-8"))


def summary(values):
    values = list(values)
    return {"min": min(values), "median": statistics.median(values), "max": max(values)} if values else None


def profile(label):
    files = sorted(T.glob(f"phase11-{label}-profile-*.json"))
    if not files and label == "baseline":
        files = [T / "phase11-baseline-profile.json"]
    runs = [json.loads(f.read_text()) for f in files]
    result = {}
    for phase in dict.fromkeys(r["phase"] for run in runs for r in run["rows"]):
        rows = [r for run in runs for r in run["rows"] if r["phase"] == phase]
        result[phase] = {
            k: summary(r[k] for r in rows)
            for k in (
                "p95FrameMs",
                "pageCpuBusyPct",
                "apiMs",
                "heapBytes",
                "globalListeners",
                "listenersCdp",
                "pcmRms",
            )
        }
        for kind in ("backend", "renderer", "worker"):
            result[phase][kind] = summary(
                max(p["rss"] for p in r["processes"] if p["kind"] == kind) / MiB
                for r in rows
                if any(p["kind"] == kind for p in r.get("processes", []))
            )
    return {"startup": summary(r["startupMs"] for r in runs), "runs": len(runs), "phases": result}


def main():
    soak = read("soak")
    clean = [r for r in soak["rows"] if r["phase"] == "cleanup"]
    parallel = [r for r in soak["rows"] if r["phase"] == "parallel"]
    resources = {
        "contexts": summary(r["contexts"] for r in clean),
        "globalListeners": summary(r["globalListeners"] for r in clean),
        "cdpListeners": summary(r["listenersCdp"] for r in clean),
        "heapMiB": summary(r["heapBytes"] / MiB for r in clean),
        "backendMiB": summary(
            p["rss"] / MiB for r in clean for p in r["processes"] if p["kind"] == "backend"
        ),
        "rendererMiB": summary(
            max(p["rss"] for p in r["processes"] if p["kind"] == "renderer") / MiB for r in clean
        ),
        "workersAfterCleanup": sum(p["kind"] == "worker" for r in clean for p in r["processes"]),
        "healthMs": summary(r["apiMs"] for r in soak["rows"]),
        "parallelPcmRms": summary(r["pcmRms"] for r in parallel),
        "workerObserved": sum(r["workerObserved"] for r in parallel),
        "consoleErrors": soak["errors"],
        "external": soak["external"],
    }
    resources["heapFirst10MiB"] = summary(r["heapBytes"] / MiB for r in clean[:10])
    resources["heapLast10MiB"] = summary(r["heapBytes"] / MiB for r in clean[-10:])
    ai = {}
    for mode in ("baseline", "after"):
        data = read(mode + "-ai-bench")
        ai[mode] = {
            s: {
                k: summary(r[k] for r in data if r["seconds"] == s)
                for k in (
                    "wall",
                    "peakBytes",
                    "modelSeconds",
                    "decodeSeconds",
                    "inferenceSeconds",
                    "postSeconds",
                    "cpuSeconds",
                )
            }
            for s in (30, 180, 300)
        }
    result = {
        "baseline": profile("baseline"),
        "after": profile("after"),
        "ai": ai,
        "soak": {"elapsed": soak["elapsedSeconds"], "cycles": len(clean), "resources": resources},
    }
    (T / "phase11-summary.json").write_text(json.dumps(result, indent=2), "utf8")


if __name__ == "__main__":
    main()
