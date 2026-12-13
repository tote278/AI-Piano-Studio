"""Render the actual three SMFs and ground truth on shared axes."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

T = Path(__file__).resolve().parents[1] / "tests"
data = json.loads((T / "phase09c-scores.json").read_text())["pieces"]["legacy"]["standard"]
events = json.loads((T / "phase09c-output/standard-C/events.json").read_text())
fig, axes = plt.subplots(4, 1, sharex=True, sharey=True, figsize=(12, 7.2), layout="constrained")
for ax, key, title in zip(
    axes,
    [None, "A", "B", "C"],
    ["MIDI chuẩn · thời điểm nhả phím", "Basic Pitch gốc", "Piano Clean", "High-resolution · note và CC64"], strict=False,
):
    row = data[key or "A"]
    notes = row["notes"] if key else row["truth"]
    matched = set(row["mapping"])
    segments = [[(a, p), (b, p)] for a, b, p, *_ in notes]
    ax.add_collection(
        LineCollection(
            segments,
            linewidths=3.2,
            colors=["#bb4931" if key and i not in matched else "#145d80" for i in range(len(notes))],
        )
    )
    if key == "C":
        for ped in events["est_pedal_events"]:
            ax.axvspan(ped["onset_time"], ped["offset_time"], color="#a5dcb0", alpha=0.35)
    ax.set_title(title, loc="left", fontsize=11)
    ax.set_ylim(32, 88)
    ax.set_ylabel("MIDI")
    ax.grid(axis="x", alpha=0.2)
axes[-1].set_xlim(0, 15.1)
axes[-1].set_xlabel("Thời gian (s) · cam: nốt thừa · nền xanh: pedal được model nhận diện")
fig.savefig(T / "phase09c-piano-roll.svg")
