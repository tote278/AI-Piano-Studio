"""Mutopia's published search form, HTML result tables and per-piece RDF."""

import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import unquote, urlencode, urljoin, urlsplit
from xml.etree import ElementTree

HOST = "www.mutopiaproject.org"
BASE = "https://" + HOST
PAGE = BASE + "/cgibin/make-table.cgi"


class LibraryError(Exception):
    def __init__(self, code: str, status: int = 422):
        self.code, self.status = code, status
        super().__init__(code)


def fold(s: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", s.casefold().replace("\u0111", "d"))
        if not unicodedata.combining(c)
    )


@lru_cache(maxsize=1)
def audio_links() -> dict[str, dict[str, Any]]:
    path = Path(__file__).resolve().parents[2] / "dist/samples/salamander/manifest.json"
    if not path.is_file():
        return {}
    manifest = json.loads(path.read_bytes())
    return {
        f["source"]: dict(
            title=manifest["title"] + " · " + f["file"],
            composer=manifest["author"],
            credit=manifest["author"],
            license=manifest["license"],
            provider="Tonejs/audio",
            source=f["source"],
            licenseUrl=manifest["license_url"],
            asset=f["source"],
            sha256=f["sha256"],
        )
        for f in manifest["files"]
    }


def check_url(url: str) -> None:
    try:
        u = urlsplit(url)
    except ValueError as exc:
        raise LibraryError("unsupported_url") from exc
    if (
        u.scheme != "https"
        or (u.netloc != HOST and url not in audio_links())
        or u.fragment
        or len(url) > 2048
        or any(ord(c) < 33 for c in url)
        or "\\" in unquote(url)
        or ".." in unquote(u.path).split("/")
    ):
        raise LibraryError("unsupported_url")


def asset_url(url: str) -> None:
    check_url(url)
    u = urlsplit(url)
    if url in audio_links():
        return
    if not u.path.startswith("/ftp/") or u.query or not u.path.lower().endswith((".mid", ".midi")):
        raise LibraryError("unsupported_url")


def public(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    return a.is_global and not a.is_multicast and not a.is_reserved


@contextmanager
def remote(url: str) -> Iterator[http.client.HTTPResponse]:
    """Pin the public DNS answer to the socket. TLS still verifies the original hostname."""
    try:
        for _ in range(4):
            check_url(url)
            u = urlsplit(url)
            addresses = socket.getaddrinfo(str(u.hostname), 443, type=socket.SOCK_STREAM)
            if not addresses or any(not public(str(a[4][0])) for a in addresses):
                raise LibraryError("blocked_address")
            ip = str(addresses[0][4][0])
            ctx = ssl.create_default_context()
            with (
                socket.create_connection((ip, 443), timeout=10) as raw,
                ctx.wrap_socket(raw, server_hostname=str(u.hostname)) as tls,
            ):
                if tls.getpeername()[0] != ip:
                    raise LibraryError("blocked_address")
                connection = http.client.HTTPSConnection(str(u.hostname), timeout=10, context=ctx)
                connection.sock = tls
                try:
                    connection.request(
                        "GET",
                        u.path + ("?" + u.query if u.query else ""),
                        headers={"User-Agent": "AI-Piano-Studio/0.8", "Accept-Encoding": "identity"},
                    )
                    response = connection.getresponse()
                    if response.status in (301, 302, 303, 307, 308):
                        location = response.getheader("Location")
                        if not location:
                            raise LibraryError("redirect", 502)
                        target = urljoin(url, location)
                        if urlsplit(target).netloc != u.netloc:
                            raise LibraryError("unsupported_url")
                        url = target
                        continue
                    if response.status != 200:
                        raise LibraryError("provider_" + str(response.status), 502)
                    yield response
                    return
                finally:
                    connection.close()
        raise LibraryError("redirect", 502)
    except (TimeoutError, socket.timeout) as exc:
        raise LibraryError("timeout", 504) from exc
    except (OSError, http.client.HTTPException) as exc:
        raise LibraryError("network", 503) from exc


def read_page(url: str, limit: int = 512_000) -> bytes:
    with remote(url) as response:
        parts = bytearray()
        deadline = time.monotonic() + 20
        while chunk := response.read1(65536):
            if time.monotonic() > deadline or len(parts) + len(chunk) > limit:
                raise LibraryError("provider_response", 502)
            parts.extend(chunk)
        return bytes(parts)


class Listing(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict[str, Any]] = []
        self.cells: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.table = False
        self.cell = False
        self.anchor = ""
        self.next = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "table" and "result-table" in (a.get("class") or "").split():
            self.table = True
            self.cells = []
            self.links = []
        if self.table and tag == "td":
            self.cell = True
            self.cells.append("")
        if tag == "a":
            self.anchor = a.get("href") or ""
            if self.table and self.cell:
                self.links.append((self.anchor, str(len(self.cells) - 1)))

    def handle_data(self, data: str) -> None:
        if self.table and self.cell:
            self.cells[-1] += data
        if self.anchor and data.strip().startswith("Next ") and "startat=" in self.anchor:
            self.next = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "td":
            self.cell = False
        if tag == "a":
            self.anchor = ""
        if tag == "table" and self.table:
            self.table = False
            cells = [" ".join(c.split()) for c in self.cells]
            if len(cells) < 11 or not cells[0]:
                return
            urls = [urljoin(PAGE, u) for u, _ in self.links]
            info = next(
                (u for u in urls if re.fullmatch(re.escape(BASE) + r"/cgibin/piece-info\.cgi\?id=\d+", u)),
                None,
            )
            mid = next((u for u in urls if u.lower().endswith((".mid", ".midi"))), None)
            if mid:
                try:
                    asset_url(mid)
                except LibraryError:
                    mid = None
            if info:
                self.rows.append(
                    dict(
                        id=info.split("=")[-1],
                        title=cells[0],
                        composer=cells[1].removeprefix("by "),
                        arrangement=cells[2],
                        instrument=cells[4].removeprefix("for "),
                        genre=cells[6],
                        credit=cells[8],
                        license=cells[9],
                        source=info,
                        asset=mid,
                        provider="Mutopia",
                        formats=["MIDI"] if mid else [],
                    )
                )


class Facets(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.options: dict[str, list[list[str]]] = {"Composer": [], "Instrument": [], "Style": []}
        self.group = ""
        self.value = ""
        self.label = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "select":
            self.group = a.get("name") or ""
        if tag == "option":
            self.value = a.get("value") or ""
            self.label = ""

    def handle_data(self, data: str) -> None:
        if self.value:
            self.label += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "option" and self.group in self.options and self.value:
            self.options[self.group].append([self.value, self.label.strip()])
            self.value = ""
        if tag == "select":
            self.group = ""


class Provider(Protocol):
    name: str

    def filters(self) -> dict[str, Any]: ...
    def search(self, q: str, composer: str, instrument: str, genre: str, page: int) -> dict[str, Any]: ...
    def metadata(self, url: str) -> dict[str, Any]: ...


class Mutopia:
    name = "Mutopia"

    def filters(self) -> dict[str, Any]:
        parser = Facets()
        parser.feed(read_page(BASE + "/advsearch.html").decode("utf-8", "replace"))
        return dict(parser.options)

    def search(self, q: str, composer: str, instrument: str, genre: str, page: int) -> dict[str, Any]:
        listing = self._page(q, composer, instrument, genre, page)
        tokens = fold(q).split()
        if listing["items"] or listing["next"] or len(tokens)<2:
            return listing
        # The official form can miss a phrase with accents. Narrow a second provider page locally.
        term=max(tokens,key=len)
        alternatives=self._page(term,composer,instrument,genre,page)
        matches=[]
        for item in alternatives["items"]:
            text=fold(" ".join(str(item.get(k) or "") for k in ("title","composer","arrangement","genre","instrument")))
            if all(token in text for token in tokens):
                matches.append(item)
        return {"items":matches,"next":alternatives["next"]}

    def _page(self, q:str, composer:str, instrument:str, genre:str, page:int)->dict[str,Any]:
        params = dict(
            searchingfor=q, Composer=composer, Instrument=instrument, Style=genre, startat=str(page * 10)
        )
        raw = read_page(PAGE + "?" + urlencode(params))
        parsed = Listing()
        parsed.feed(raw.decode("utf-8", "replace"))
        if (
            b"Music Listing" not in raw
            and not parsed.rows
            and b"no pieces" not in raw.lower()
            and b"no matching" not in raw.lower()
        ):
            raise LibraryError("provider_response", 502)
        return {"items": parsed.rows, "next": parsed.next}

    def metadata(self, url: str) -> dict[str, Any]:
        asset_url(url)
        if url in audio_links():
            return audio_links()[url]
        rdf = url.rsplit(".", 1)[0] + ".rdf"
        raw = read_page(rdf, 65536)
        if b"<!DOCTYPE" in raw.upper():
            raise LibraryError("metadata")
        try:
            root = ElementTree.fromstring(raw)
        except ElementTree.ParseError as exc:
            raise LibraryError("metadata") from exc

        def field(key: str) -> str:
            return (root.findtext(".//{http://www.mutopiaproject.org/piece-data/0.1/}" + key) or "").strip()[
                :512
            ]

        license = field("licence") or field("license")
        if (
            not field("title")
            or urljoin(rdf, field("midFile")) != url
            or not re.fullmatch(
                r"Public Domain|Creative Commons Attribution(?:-ShareAlike)?(?: [1-4]\.0)?", license, re.I
            )
        ):
            raise LibraryError("license")
        return dict(
            title=field("title"),
            composer=field("composer"),
            license=license,
            credit=field("maintainer"),
            arrangement=field("arranger") or field("opus"),
            genre=field("style"),
            instrument=field("for"),
            asset=url,
            source=rdf,
            provider=self.name,
        )
