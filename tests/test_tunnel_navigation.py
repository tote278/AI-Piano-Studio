"""Exercise external links at the full proxy and origin boundary."""
import unittest
from pathlib import Path
from unittest.mock import Mock

from starlette.responses import PlainTextResponse

from backend.studio.auth_app import AuthBoundary
from backend.studio.tls_boundary import PROXY_HEADER, TLSBoundary
from backend.studio.tunnel_policy import LOCAL_ORIGIN, TUNNEL_PROFILE


class PublicNavigationTests(unittest.IsolatedAsyncioTestCase):
    async def status(self, path="/", *, method="GET", mode="navigate", dest="document", query=b"",
                     origin="https://navigation-test.trycloudflare.com", extra=()):
        tls = TLSBoundary(origin, "test-proof", Path("unused"), TUNNEL_PROFILE, Path("."), "127.0.0.1", 443)
        app = AuthBoundary(PlainTextResponse("studio"), Mock(), Mock(), Mock(), tls)
        headers = [(b"host", tls.authority.encode()), (PROXY_HEADER, b"test-proof"), (b"sec-fetch-site", b"cross-site"),
                   (b"sec-fetch-mode", mode.encode()), (b"sec-fetch-dest", dest.encode()), *extra]
        messages = []

        async def send(message):
            messages.append(message)

        await app({"type": "http", "path": path, "raw_path": path.encode(), "method": method, "scheme": "http",
                   "query_string": query, "headers": headers, "client": None}, Mock(), send)
        return messages[0]["status"]

    async def test_external_link_to_public_home(self):
        for query in (b"", b"utm_source=chatgpt.com"):
            with self.subTest(query=query):
                self.assertEqual(await self.status(query=query), 200)

    async def test_other_cross_site_requests_stay_private(self):
        for params in ({"path": "/api/account/status"}, {"path": "/api/library/songs"}, {"path": "/assets/index.js"},
                       {"method": "POST"}, {"method": "HEAD"}, {"dest": "iframe"}, {"dest": "frame"},
                       {"mode": "cors", "dest": "empty"}, {"mode": "no-cors"}, {"origin": LOCAL_ORIGIN},
                       {"extra": [(b"origin", b"https://external.invalid")]},
                       {"extra": [(b"host", b"external.invalid")]}, {"extra": [(PROXY_HEADER, b"invalid")]},
                       {"extra": [(b"sec-fetch-dest", b"iframe")]}):
            with self.subTest(params=params):
                self.assertEqual(await self.status(**params), 403)
