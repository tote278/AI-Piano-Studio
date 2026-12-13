"""Local operator CLI. Run inside studio-dev as its normal UID via operator.sh."""

import argparse
import json
import sys
from pathlib import Path

# This entry point can be piped to python on stdin without installing any host code as root.
from backend.studio.accounts import Accounts
from backend.studio.auth_app import AccountUpdate
from backend.studio.transcription import TERMINAL


def run(folder: Path, argv: list[str]) -> None:
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("status")
    actions.add_parser("users")
    for name in ("lock", "unlock", "quota", "revoke"):
        command = actions.add_parser(name)
        command.add_argument("username")
        if name == "quota":
            command.add_argument("mib", type=int, choices=range(1, 4097), metavar="1..4096")
    args = parser.parse_args(argv)
    accounts = Accounts(folder)
    users = accounts.admin_users()
    if args.action == "users":
        for user in users:
            print(json.dumps(user, ensure_ascii=True))
        return
    if args.action == "status":
        import sqlite3
        from contextlib import closing

        queued = running = 0
        for user in users:
            path = accounts.owner_dir(user["id"]) / "studio.sqlite3"
            if path.exists():
                with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
                    for state, count in db.execute("SELECT state,count(*) FROM ai_jobs GROUP BY state"):
                        if state == "queued":
                            queued += count
                        elif state not in TERMINAL:
                            running += count
        print(json.dumps({"accounts": len(users), "running": running, "queued": queued}))
        return
    user = next((u for u in users if u["username"] == args.username), None)
    if user is None:
        parser.error("Unknown account")
    patch = AccountUpdate(
        locked={"lock": True, "unlock": False}.get(args.action),
        quota=args.mib * 1024**2 if args.action == "quota" else None,
        revoke=args.action == "revoke",
    )
    # A NULL actor identifies a local operator action in the existing audit schema.
    result = accounts.admin_update(None, user["id"], **patch.model_dump())
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    run(Path("/var/lib/piano-studio"), sys.argv[1:])
