"""Summarize repeated runs and attach measured resource use to the handoff."""

import json
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "tests"


def read(name):
    return json.loads((T / f"phase09c-{name}.json").read_bytes())


def condensed(rows):
    return {
        k: {
            "median": median(r[k] for r in rows),
            "min": min(r[k] for r in rows),
            "max": max(r[k] for r in rows),
        }
        for k in ("wall", "load", "decode", "inference", "post", "cpu", "peakMiB", "rtf")
    }


def summarize():
    groups = defaultdict(list)
    for r in read("basic-bench"):
        groups[r["model"], r["seconds"], r["mode"]].append({**r, "peakMiB": r["peak"] / 2**20})
    failures = {}
    for device in ["cpu", "cuda"]:
        p = T / f"phase09c-{device}-bench.json"
        if not p.exists():
            continue
        for r in json.loads(p.read_bytes()):
            if r["code"]:
                failures[device] = {
                    "length": r["seconds"],
                    "code": r["code"],
                    "stages": r["stages"],
                    "error": r["errorTail"],
                }
                continue
            stages = r["stages"]
            loaded = next(x for x in stages if x["stage"] == "loaded")
            last = None
            for mode, decoded, forwarded, done in zip(
                ["cold", "warm"],
                *[[s for s in stages if s["stage"] == stage] for stage in ["decoded", "forwarded", "done"]],
                strict=True,
            ):
                base = last or {"seconds": 0, "cpu": 0}
                load = loaded["seconds"] if mode == "cold" else 0
                wall = done["seconds"] - base["seconds"]
                # Include process startup and teardown in the cold observation.
                if mode == "cold":
                    wall += max(0, r["wall"] - max(s.get("seconds", 0) for s in stages))
                groups["C-" + device, r["seconds"], mode].append(
                    dict(
                        wall=wall,
                        load=load,
                        decode=decoded["seconds"] - base["seconds"] - load,
                        inference=forwarded["seconds"] - decoded["seconds"],
                        post=done["seconds"] - forwarded["seconds"],
                        cpu=done["cpu"] - base["cpu"],
                        peakMiB=done["peakWorkingSet"] / 2**20,
                        rtf=wall / r["seconds"],
                    )
                )
                last = done
    rows = []
    out = {}
    for (model, length, mode), runs in groups.items():
        m = condensed(runs)
        out[f"{model}/{length}/{mode}"] = {"n": len(runs), **m}
        wall = m["wall"]
        rows.append(
            [
                model,
                length,
                mode,
                len(runs),
                f"{wall['median']:.2f} ({wall['min']:.2f}–{wall['max']:.2f})",
                *[f"{m[k]['median']:.3f}" for k in ["load", "decode", "inference", "post", "cpu"]],
                f"{m['peakMiB']['max']:.1f}",
                f"{m['rtf']['median']:.3f}",
            ]
        )
    (T / "phase09c-benchmark-summary.json").write_text(
        json.dumps({"summaries": out, "failures": failures}, indent=2)
    )
    return "\n".join(
        "| " + " | ".join(map(str, row)) + " |"
        for row in [
            [
                "Model",
                "Audio s",
                "Mode",
                "N",
                "Wall median (min–max) s",
                "Load",
                "Decode",
                "Inference",
                "Post",
                "CPU s",
                "Max MiB",
                "RTF",
            ],
            ["---"] * 12,
            *rows,
        ]
    )


def update_report():
    table = summarize()
    path = ROOT / "PHASE09C_SPECIALIZED_PIANO_HANDOFF.md"
    report = path.read_text("utf8")
    begin = "<!-- measured-performance -->"
    end = "<!-- end-performance -->"
    if begin in report:
        before, tail = report.split(begin, 1)
        _, after = tail.split(end, 1)
    else:
        before, after = report.split("## Tái hiện trên Windows", 1)
        after = "\n\n## Tái hiện trên Windows" + after
    note = """## Hiệu năng trên laptop

Intel Core i5-12500H, 31,7 GiB RAM, RTX 3060 Laptop 6 GiB, driver 610.62. Mỗi lượt chạy nguội tạo tiến trình mới. Lượt warm tái dùng model trong cùng tiến trình. Peak RAM là working set lớn nhất trong tiến trình. Số liệu commit dùng để áp trần 1.536 MiB được ghi riêng trong JSON. Thời gian tính bằng giây; RTF là wall chia thời lượng audio. N là số phép đo hoàn thành ở từng chế độ. Wall nguội tính cả tạo và kết thúc tiến trình, vì vậy có thể lớn hơn tổng thời gian của các công đoạn. Với A/B, CPU là thời gian CPU cho decode, inference và xuất MIDI sau bước nạp model. Với C, CPU nguội bao gồm cả nạp model.

"""
    refs = "[A/B từng lượt](tests/phase09c-basic-bench.json) · [C CPU từng lượt và peak commit](tests/phase09c-cpu-bench.json) · [Min/median/max từng công đoạn](tests/phase09c-benchmark-summary.json)"
    path.write_text(before + begin + "\n" + note + table + "\n\n" + refs + "\n" + end + after, "utf8")


if __name__ == "__main__":
    update_report()
