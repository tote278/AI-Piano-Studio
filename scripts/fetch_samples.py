"""Reproduce the bundled, unmodified Salamander MP3 subset (development only)."""

import hashlib
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVISION = "efd8296360f9526e379bfbe5c1698ff54d6a1d34"
BASE = f"https://raw.githubusercontent.com/Tonejs/audio/{REVISION}/salamander/"
DEST = ROOT / "frontend/public/samples/salamander"
NAMES = ["A0"] + [f"{note}{octave}" for octave in range(1, 8)
                     for note in ("C", "Ds", "Fs", "A")] + ["C8"]


def download(name: str) -> dict[str, str | int]:
    with urllib.request.urlopen(BASE + name, timeout=60) as response:
        data = response.read()
    (DEST / name).write_bytes(data)
    return {"file": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "source": BASE + name}


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        files = list(pool.map(download, [name + ".mp3" for name in NAMES] + ["README"]))
    manifest = {"author": "Alexander Holm", "title": "Salamander Grand Piano",
                "license": "CC BY 3.0", "license_url": "https://creativecommons.org/licenses/by/3.0/",
                "revision": REVISION, "changes": "None: original MP3 bytes from Tonejs/audio.",
                "files": files}
    (DEST / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Downloaded {len(NAMES)} MP3 files: {sum(int(f['bytes']) for f in files if str(f['file']).endswith('.mp3'))} bytes")


if __name__ == "__main__":
    main()
