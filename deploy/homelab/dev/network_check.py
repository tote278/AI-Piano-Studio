"""Check known host surfaces from the dev edge routing context without starting a tunnel."""

import argparse
import ipaddress
import json
import subprocess

from dev import DOCKER, compose

HOST_PORTS = (22, 2375, 2376, 3001, 8767, 9443, 9445, 9446, 9448, 9456, 9460, 10446)
NETWORK = "piano-studio-dev_edge"
PROBE = r"""
import concurrent.futures
import itertools
import socket
import sys
def probe(target):
    ip, port = target
    try:
        with socket.create_connection((ip, port), timeout=.5):
            return (ip, port)
    except OSError:
        return None
ports = list(map(int, sys.argv[1].split(",")))
with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
    opened = [result for result in pool.map(probe, itertools.product(sys.argv[2:], ports)) if result]
if opened:
    print("Unexpected reachable host ports:", opened)
    raise SystemExit(1)
print(f"Closed {len(ports)} known ports at each of {len(sys.argv[2:])} host addresses.")
"""


def read(*args):
    return subprocess.check_output(args, text=True)


def targets(gateway):
    addresses = {"127.0.0.1", gateway}
    for route in json.loads(read("ip", "-j", "route", "show", "default")):
        if route.get("gateway"):
            addresses.add(route["gateway"])
    for link in json.loads(read("ip", "-j", "-4", "addr", "show")):
        addresses.update(addr["local"] for addr in link["addr_info"] if not link["ifname"].startswith(("br-", "veth")))
    # WSL NAT's Windows relay is the default route. Mirrored mode can have separate Windows addresses.
    try:
        output = subprocess.check_output(
            ["/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-NonInteractive",
             "-Command", "(Get-NetIPAddress -AddressFamily IPv4).IPAddress"],
            text=True, timeout=20, stderr=subprocess.DEVNULL,
        )
        for line in output.splitlines():
            try:
                addresses.add(str(ipaddress.IPv4Address(line.strip())))
            except ipaddress.AddressValueError:
                continue
    except (OSError, subprocess.SubprocessError, UnicodeError):
        # Require independent Windows relay enumeration before approving public.
        raise RuntimeError("Unable to enumerate Windows relay addresses.") from None
    return sorted(addresses)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.live:
        cid = compose("ps", "-q", "cloudflared", capture=True).strip()
        if not cid:
            parser.error("cloudflared must be running")
        network = "container:" + cid
    else:
        # Compose creates the edge network without ever starting cloudflared.
        compose("create", "cloudflared")
        network = NETWORK
    info, = json.loads(read(*DOCKER, "network", "inspect", NETWORK))
    if info["EnableIPv6"]:
        raise RuntimeError("The dev edge network should be IPv4-only.")
    ingress, = json.loads(read(*DOCKER, "network", "inspect", "piano-studio-dev_ingress"))
    if not ingress["Internal"] or ingress["Options"].get("com.docker.network.bridge.gateway_mode_ipv4") != "isolated":
        raise RuntimeError("The dev ingress bridge must be internal and isolated.")
    if args.live:
        actual = {entry["Name"] for entry in ingress["Containers"].values()}
        if actual != {"piano-studio-dev-caddy-dev-1", "piano-studio-dev-cloudflared-1"}:
            raise RuntimeError("Unexpected containers on the dev ingress bridge.")
    gateway = info["IPAM"]["Config"][0]["Gateway"]
    subprocess.run(
        [*DOCKER, "run", "--rm", "--network", network, "--read-only", "--cap-drop", "ALL",
         "--security-opt", "no-new-privileges", "--user", "10001:10001", "--entrypoint", "python",
         "ai-piano-studio:homelab-15c3-dev", "-c", PROBE, ",".join(map(str, HOST_PORTS)), *targets(gateway)],
        check=True, timeout=40,
    )


if __name__ == "__main__":
    main()
