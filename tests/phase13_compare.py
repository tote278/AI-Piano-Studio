"""Run the same fixtures and Basic Pitch settings on both runtimes."""
import argparse
import hashlib
import json
import socket
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio import ai_runtime  # noqa: E402
from backend.studio.transcription import Settings  # noqa: E402
from backend.studio.worker_process import WorkerProcess  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--isolated-network", action="store_true")
    args = parser.parse_args()
    assert ai_runtime.ready()
    interfaces = [name for _, name in socket.if_nameindex()] if args.isolated_network else None
    if args.isolated_network:
        assert interfaces == ["lo"], interfaces
    result = {"platform": sys.platform, "interfaces": interfaces, "cases": {}}
    with tempfile.TemporaryDirectory(prefix="piano13-cross-") as work:
        for ext in ("wav", "mp3"):
            source = ROOT / f"tests/phase09-final.{ext}"
            folder = Path(work) / ext
            folder.mkdir()
            (folder / "settings.json").write_text(Settings().model_dump_json(), "utf-8")
            child = WorkerProcess(source, folder)
            try:
                assert child.stdout
                output = child.stdout.read()
                assert child.wait() == 0, output
                report = json.loads((folder / "result.json").read_bytes())
                midi = (folder / "output.mid").read_bytes()
                result["cases"][ext] = {"source": hashlib.sha256(source.read_bytes()).hexdigest(),
                                        "midi": hashlib.sha256(midi).hexdigest(), "events": report["events"],
                                        "providers": report["providers"], "peakBytes": report["peakBytes"]}
            finally:
                child.kill()
                child.wait()
                if child.stdout:
                    child.stdout.close()
    args.out.write_text(json.dumps(result, indent=2), "utf-8")


if __name__ == "__main__":
    main()
