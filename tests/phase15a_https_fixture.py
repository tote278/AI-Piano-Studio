"""Seed disposable accounts supplied over stdin for the loopback test."""
import json
import os
import sys
from pathlib import Path

from backend.studio.accounts import Accounts

if __name__ == "__main__":
    os.umask(0o077)
    directory = Path(sys.argv[1])
    assert directory.parent.name.startswith("phase15a-e2e.")
    assert not directory.exists()
    password = json.load(sys.stdin)["password"]
    directory.mkdir(mode=0o700)
    (directory / ".https-staging").touch()
    accounts = Accounts(directory)
    accounts.initialize()
    accounts.create("alpha_phase", "Alpha", password)
    accounts.create("beta_phase", "Beta", password)
    accounts.create("operator_phase", "Operator", password, "admin")
