"""Acceptance server permits loopback only. Installs no network mocks."""

import sys

from backend.studio.app import create_app as studio


def create_app():
    def guard(event, args):
        if (
            event == "socket.connect"
            and isinstance(args[1], tuple)
            and args[1][0] not in ("127.0.0.1", "localhost", "::1")
        ):
            raise PermissionError("external connection blocked")

    sys.addaudithook(guard)
    return studio()
