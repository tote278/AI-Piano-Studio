"""Deterministic HTTP upstream for UI tests. Only this test factory installs the mock transport."""

import http.client
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from backend.studio import downloads, provider
from backend.studio.app import create_app

MID = bytes.fromhex("4d546864000000060000000101e04d54726b0000000d00903c648360803c0000ff2f00")
ASSET = provider.BASE + "/ftp/Test/study/study.mid"
HTML = f"""<h2>Music Listing</h2><table class="result-table"><tr><td>Library Test Study</td><td>by Fixture Composer</td>
<td>Study 1</td><td></td></tr><tr><td>for Piano</td><td></td><td>Study</td><td></td></tr><tr><td>Test suite</td>
<td>Public Domain</td><td><a href="piece-info.cgi?id=1">More Information</a></td></tr>
<tr><td><a href="{ASSET}">.mid</a></td></tr></table>"""
RDF = b"""<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:mp="http://www.mutopiaproject.org/piece-data/0.1/">
<rdf:Description><mp:title>Library Test Study</mp:title><mp:composer>Fixture Composer</mp:composer>
<mp:for>Piano</mp:for><mp:licence>Public Domain</mp:licence><mp:midFile>study.mid</mp:midFile></rdf:Description></rdf:RDF>"""


class Upstream(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path.endswith(".mid"):
            body = MID
        elif url.path.endswith(".rdf"):
            body = RDF
        elif "advsearch" in url.path:
            body = b"<select name='Instrument'><option value='Piano'>Piano</option></select>"
        else:
            query = parse_qs(url.query)
            matches = query.get("searchingfor", [""])[0].lower() in ("", "study")
            if matches and query.get("startat", ["0"]) == ["0"]:
                body = (HTML + '<a href="make-table.cgi?startat=10">Next 10</a>').encode()
            elif matches:
                body = (
                    HTML.replace("Library Test Study", "Second test arrangement")
                    .replace("id=1", "id=2")
                    .encode()
                )
            else:
                body = b"<h2>Music Listing</h2>"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def create_fixture_app():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    @contextmanager
    def fixture(url):
        provider.check_url(url)
        parsed = urlsplit(url)
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        try:
            conn.request("GET", parsed.path + "?" + parsed.query)
            yield conn.getresponse()
        finally:
            conn.close()

    # Scoped to the isolated test server process.
    patch.object(provider, "remote", fixture).start()
    patch.object(downloads, "remote", fixture).start()
    return create_app()
