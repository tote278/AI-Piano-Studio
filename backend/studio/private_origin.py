"""Address validation shared by the private HTTPS listener and certificate tool."""
import re
from ipaddress import IPv4Address, IPv4Network

PRIVATE_PROFILE = "server-auth-private"
PRIVATE_COOKIE = "__Host-piano_private"
RESERVED_PORTS = {8766, 8767, 9443}
LAN_RANGES = tuple(IPv4Network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"


def lan_ipv4(host: str) -> bool:
    try:
        ip = IPv4Address(host)
    except ValueError:
        return False
    return str(ip) == host and any(ip in network for network in LAN_RANGES)


def san_kind(host: str) -> str:
    if lan_ipv4(host):
        return "IP"
    if len(host) <= 253 and re.fullmatch(rf"(?:{LABEL}\.)+home\.arpa", host):
        return "DNS"
    raise ValueError("Private HTTPS needs an RFC 1918 IPv4 or an exact .home.arpa hostname.")


def private_port(value: str) -> int:
    if not re.fullmatch(r"[1-9][0-9]{3,4}", value):
        raise ValueError("Private HTTPS needs an explicit unprivileged port.")
    port = int(value)
    if not 1024 <= port <= 65535 or port in RESERVED_PORTS:
        raise ValueError("Choose a private port separate from 8766, 8767 and 9443.")
    return port


def private_origin(value: str) -> tuple[str, int]:
    match = re.fullmatch(r"https://([a-z0-9.-]+):([0-9]+)", value)
    if not match:
        raise ValueError("Set PIANO_TLS_ORIGIN to an exact HTTPS authority with a port.")
    host, port = match.groups()
    san_kind(host)
    return host, private_port(port)
