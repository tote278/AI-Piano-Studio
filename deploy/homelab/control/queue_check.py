"""Read-only preflight, executed inside the app container or as the native preview owner."""
import sqlite3
import sys
from contextlib import closing
from pathlib import Path


def check(folder: Path) -> None:
    if not (folder / "accounts.sqlite3").is_file():
        raise RuntimeError("Missing account registry")
    owners = folder / "owners"
    if owners.exists():
        for owner in owners.iterdir():
            path = owner / "studio.sqlite3"
            if not path.is_file():
                continue
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                if db.execute("SELECT 1 FROM ai_jobs WHERE state NOT IN "
                              "('completed','failed','cancelled') LIMIT 1").fetchone():
                    raise RuntimeError("AI queue busy. Wait for all jobs to finish.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
