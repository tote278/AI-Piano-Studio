"""Build the Dev piano collection on the operator workstation. Reuse verified MIDI by digest."""

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio.media import inspect  # noqa: E402
from backend.studio.provider import LibraryError, Mutopia, read_page  # noqa: E402

FOLDER = ROOT / "backend/studio/editions"
INDEX = FOLDER / "catalog.json"
SEARCHES = (
    "Elise",
    "Clair de lune",
    "Gymnop",
    "Maple Leaf",
    "Entertainer",
    "Turkish",
    "Moonlight",
    "Kinderszenen",
    "Invention",
    "Minuet",
    "Waltz",
    "Prelude",
    "Nocturne",
    "Sonatina",
    "Mazurka",
    "Bagatelle",
    "Sonata",
    "Etude",
    "Album",
    "Rag",
    "Piano",
)
LICENSES = {
    "Public Domain": "https://creativecommons.org/publicdomain/mark/1.0/",
    "Creative Commons Attribution-ShareAlike 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
}


def describe(row: dict[str, Any], path: Path) -> None:
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != row["sha256"] or digest != row["id"]:
        raise ValueError(f"Checksum mismatch: {path.name}")
    info = inspect(path, "score.mid")
    if info["notes"] < 8 or info["duration"] <= 0:
        raise LibraryError("empty_score")
    density = info["notes"] / info["duration"]
    row.update(
        notes=info["notes"],
        duration=round(info["duration"], 2),
        difficulty="beginner" if density < 5 else "intermediate" if density < 11 else "advanced",
        licenseUrl=LICENSES[row["license"]],
    )


def save(rows: list[dict[str, Any]]) -> None:
    tmp = INDEX.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", "utf8")
    tmp.replace(INDEX)


def sync(target: int) -> None:
    rows = json.loads(INDEX.read_text("utf8"))
    known = {r["asset"] for r in rows}
    hashes = {r["sha256"] for r in rows}
    for row in rows:
        describe(row, FOLDER / (row["sha256"] + ".mid"))
    provider = Mutopia()
    if any(not r.get("composerDisplay") for r in rows):
        names = {
            item["asset"]: item["composer"] for item in provider.search("Arabesque", "", "", "", 0)["items"]
        }
        for row in rows:
            if row["asset"] in names:
                row["composerDisplay"] = names[row["asset"]]
    save(rows)
    for page in range(4):
        for term in SEARCHES:
            if len(rows) >= target:
                return
            accepted = 0
            for listing in provider.search(term, "", "Piano", "", page)["items"]:
                url = listing["asset"]
                if (
                    not url
                    or url in known
                    or listing["instrument"].strip().lower() not in {"piano", "piano solo", "pianoforte"}
                ):
                    continue
                known.add(url)
                try:
                    meta = provider.metadata(url)
                    if meta["license"] not in LICENSES or not all(
                        meta[k] for k in ("credit", "composer", "title")
                    ):
                        continue
                    data = read_page(url, 512 * 1024)
                    digest = hashlib.sha256(data).hexdigest()
                    if digest in hashes:
                        continue
                    row = {**meta, "composerDisplay": listing["composer"], "id": digest, "sha256": digest}
                    with tempfile.TemporaryDirectory() as workspace:
                        sample = Path(workspace) / "score.mid"
                        sample.write_bytes(data)
                        describe(row, sample)
                    (FOLDER / (digest + ".mid")).write_bytes(data)
                except LibraryError as error:
                    print("Skipped", url, error, flush=True)
                    continue
                hashes.add(digest)
                rows.append(row)
                save(rows)
                print(len(rows), row["title"], flush=True)
                accepted += 1
                if accepted >= 5 or len(rows) >= target:
                    break
    if len(rows) < target:
        raise SystemExit(f"Verified {len(rows)} editions of {target} requested")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=60, choices=range(3, 101), metavar="3..100")
    sync(parser.parse_args().target)
