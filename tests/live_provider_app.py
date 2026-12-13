"""Live smoke only. A marker blocks non-loopback sockets after a real download."""

import ipaddress
import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from backend.studio import downloads, provider
from backend.studio.app import create_app


def create_live_app():
    directory = Path(os.environ["PIANO_LIVE_TEST_DIR"])

    def audit(event, args):
        if event == "socket.connect" and (directory / "offline").exists():
            if not ipaddress.ip_address(args[1][0]).is_loopback:
                raise OSError("External network disabled by live test")
        if (
            event == "socket.getaddrinfo"
            and (directory / "offline").exists()
            and args[0] not in ("127.0.0.1", "localhost", "::1")
        ):
            raise OSError("External DNS disabled by live test")

    sys.addaudithook(audit)
    real = provider.remote

    @contextmanager
    def observed(url):
        start = time.monotonic()
        with real(url) as response:
            yield response
            with (directory / "http.jsonl").open("a", encoding="utf-8") as log:
                print(
                    json.dumps(
                        dict(
                            url=url,
                            status=response.status,
                            elapsedMs=round((time.monotonic() - start) * 1000),
                            length=response.getheader("Content-Length"),
                        )
                    ),
                    file=log,
                )

    patch.object(provider, "remote", observed).start()
    patch.object(downloads, "remote", observed).start()
    return create_app()
