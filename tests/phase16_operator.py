"""Verify operator account changes on a disposable Linux registry."""

import io
import json
import runpy
import secrets
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.studio.accounts import Accounts  # noqa: E402

if __name__ == "__main__":
    invoke = runpy.run_path(str(ROOT / "deploy/homelab/dev/operator.py"))["run"]
    with tempfile.TemporaryDirectory() as folder:
        data = Path(folder)
        accounts = Accounts(data)
        accounts.initialize()
        password = secrets.token_urlsafe(20)
        user = accounts.create("qa_user", "QA", password)
        token = accounts.login("qa_user", password, None)
        for command in (["quota", "qa_user", "5"], ["lock", "qa_user"], ["unlock", "qa_user"]):
            with redirect_stdout(io.StringIO()):
                invoke(data, command)
        assert accounts.quota_for(user["id"]) == 5 * 1024**2
        assert accounts.current(token) is None
        token = accounts.login("qa_user", password, None)
        with redirect_stdout(io.StringIO()):
            invoke(data, ["revoke", "qa_user"])
        assert accounts.current(token) is None
        with redirect_stdout(io.StringIO()) as output:
            invoke(data, ["status"])
        assert json.loads(output.getvalue()) == {"accounts": 1, "running": 0, "queued": 0}
    print("PASS: operator count/queue, quota, lock, unlock and revoke on a disposable registry.")
