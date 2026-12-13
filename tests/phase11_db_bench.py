"""Compare real catalog pagination SQL against the Phase 10 snapshot."""

import argparse
import json
import statistics
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.studio.db import initialize  # noqa: E402
from backend.studio.storage import Store  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "studio.sqlite3"
        initialize(path)
        traces = []

        class TraceStore(Store):
            @contextmanager
            def db(self):
                with super().db() as db:
                    db.set_trace_callback(traces.append)
                    yield db

        store = TraceStore(path)
        with store.db() as db:
            for i in range(5000):
                key = f"{i:064x}"
                db.execute(
                    "INSERT INTO library_songs(id,title,format,size,duration,tracks,notes,added) VALUES(?,?,?,?,?,?,?,?)",
                    (key, f"Chopin {i}", "midi", 100, 3.5, 1, 4, str(i).zfill(5)),
                )
                db.execute(
                    "INSERT INTO song_sources VALUES(?,?,?)", (key, "fixture", '{"composer":"Chopin"}')
                )
        cases = {}
        for q in ("", "chópin"):
            traces.clear()
            results = []
            for _ in range(14):
                began = time.perf_counter()
                row = store.songs(q, "all", "added", 0)
                results.append(1000 * (time.perf_counter() - began))
                assert row["total"] == 5000 and len(row["items"]) == 20
            sql = list(dict.fromkeys(t for t in traces if t.startswith("SELECT")))
            with store.db() as db:
                plans = [
                    {"sql": query, "plan": [list(r) for r in db.execute("EXPLAIN QUERY PLAN " + query)]}
                    for query in sql
                ]
            data = results[2:]
            cases[q or "browse"] = {
                "medianMs": statistics.median(data),
                "minMs": min(data),
                "maxMs": max(data),
                "runs": data,
                "plans": plans,
            }
        args.out.write_text(json.dumps(cases, indent=2))


if __name__ == "__main__":
    main()
