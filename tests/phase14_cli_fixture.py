"""Provision an ephemeral test admin through the real interactive CLI."""
import os
import pty
import select
import sys
import time
from pathlib import Path

if __name__ == "__main__":
    secret = sys.stdin.buffer.readline().strip()
    assert secret and len(secret) >= 12
    os.environ["PIANO_PROFILE"] = "server-auth"
    os.environ["PIANO_STUDIO_DATA"] = sys.argv[1]
    path = Path(sys.argv[1]).resolve()
    assert path.parent == Path("/tmp") and path.name.startswith("phase14-edge.")
    pid, terminal = pty.fork()
    if pid == 0:
        os.execv(sys.executable, [sys.executable, "-m", "backend.studio.auth_ops", "create-admin"])
    seen = bytearray()
    try:
        for prompt,value in ((b"Username:",b"edge_admin"),(b"Display name:",b"Operator"),
                             (b"Password:",secret),(b"Repeat password:",secret)):
            end = time.monotonic()+15
            chunk = bytearray()
            while prompt not in chunk and time.monotonic()<end:
                if select.select([terminal],[],[],.4)[0]:
                    chunk.extend(os.read(terminal,1024))
            assert prompt in chunk
            seen.extend(chunk)
            os.write(terminal,value+b"\n")
        _, result = os.waitpid(pid,0)
        assert result == 0
        while select.select([terminal],[],[],.2)[0]:
            try:
                seen.extend(os.read(terminal,1024))
            except OSError:
                break
        assert secret not in seen and b"Created admin: edge_admin" in seen
    finally:
        os.close(terminal)
