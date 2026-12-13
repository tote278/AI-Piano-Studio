"""Restore to a newly created and detached Docker volume."""
import os
import sys
from pathlib import Path

from backend.studio.auth_ops import restore
from backend.studio.tls_boundary import STAGING_PROFILE

if __name__ == "__main__":
    os.umask(0o077)
    archive, volume = map(Path, sys.argv[1:])
    initialized = {".volume-initialized", ".proxy"}
    if any(item.name not in initialized for item in volume.iterdir()):
        raise RuntimeError("Restore requires an empty, detached volume.")
    candidate = volume / ".validated-restore"
    restore(archive, candidate, profile=STAGING_PROFILE)
    for child in candidate.iterdir():
        child.rename(volume / child.name)
    candidate.rmdir()
