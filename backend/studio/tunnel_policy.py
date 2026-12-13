"""Routes and HTTPS origins accepted by the isolated demo profile."""

import re

TUNNEL_PROFILE = "server-auth-tunnel"
TUNNEL_COOKIE = "__Host-piano_tunnel"
LOCAL_ORIGIN = "https://localhost:9460"
QUICK_ORIGIN = re.compile(r"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.trycloudflare\.com")
KEY = r"[A-Za-z0-9_-]+"
PUBLIC_PATHS = (
    r"^/(?:|mark\.svg|(?:assets|samples/salamander|examples)/[A-Za-z0-9_.-]+"
    r"|api/(?:health|account/(?:status|login|register|logout|password|preferences|stats|export|sessions"
    rf"|sessions/{KEY})|sessions(?:/{KEY})?"
    rf"|community(?:/{KEY}(?:/(?:midi|copy|report|star))?)?"
    rf"|ai/(?:status|models|jobs(?:/{KEY}(?:/(?:save|retry|result|midi))?)?)"
    rf"|library/(?:providers|cache|editions(?:/{KEY})?|songs(?:/{KEY}(?:/play)?)?|assets/{KEY}|import|arrangements/{KEY})))$"
)
ROUTES = re.compile(PUBLIC_PATHS)


def tunnel_origin(value: str) -> str:
    if value != LOCAL_ORIGIN and not QUICK_ORIGIN.fullmatch(value):
        raise ValueError("Supply the exact HTTPS Quick Tunnel origin or the dev loopback origin.")
    return value


def allowed_path(path: str, raw: bytes) -> bool:
    return b"%" not in raw and not {".", ".."}.intersection(path.split("/")) and bool(ROUTES.fullmatch(path))
