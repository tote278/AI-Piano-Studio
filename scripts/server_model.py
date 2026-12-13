"""Provision the pinned Basic Pitch model during bootstrap or image build."""
import argparse
import hashlib
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "models/basic-pitch/manifest.json").read_bytes())
LOCK = ROOT / "vendor/requirements-linux-cp312-amd64.lock"


def verified(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size != SPEC["bytes"]:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == str(SPEC["sha256"])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path)
    parser.add_argument("--copy-model", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    args.runtime.mkdir(parents=True, exist_ok=True)
    target = args.runtime / "nmp.onnx"
    if not verified(target):
        if args.offline and args.copy_model is None:
            raise SystemExit("The verified nmp.onnx model is needed for offline bootstrap.")
        with tempfile.TemporaryDirectory(dir=args.runtime) as work:
            destination = Path(work) / "nmp.onnx"
            if args.copy_model:
                shutil.copyfile(args.copy_model, destination)
            else:
                with urllib.request.urlopen(SPEC["source"], timeout=45) as source:
                    destination.write_bytes(source.read(SPEC["bytes"] + 1))
            if not verified(destination):
                raise SystemExit("The Basic Pitch model hash or size differs from the manifest.")
            destination.replace(target)
    (args.runtime / "installed").write_bytes(hashlib.sha256(LOCK.read_bytes()).hexdigest().encode("ascii"))


if __name__ == "__main__":
    main()
