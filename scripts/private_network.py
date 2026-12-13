"""Inspect and print a scoped Windows/WSL NAT pilot plan, or roll it back."""
import argparse
import ctypes
import ipaddress
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

INVENTORY = r"""
$ErrorActionPreference = 'Stop'
$wifi = Get-NetConnectionProfile -InterfaceAlias 'Wi-Fi'
$firewall = Get-NetFirewallProfile -Profile Private -PolicyStore ActiveStore
$adapter = Get-NetAdapter -InterfaceIndex $wifi.InterfaceIndex
[ordered]@{
    category = [string]$wifi.NetworkCategory
    wifi = @((Get-NetIPAddress -InterfaceIndex $wifi.InterfaceIndex -AddressFamily IPv4 |
        Where-Object AddressState -eq Preferred) | Select-Object IPAddress, PrefixLength)
    firewallEnabled = ($firewall.Enabled -eq 'True')
    interface = [string]$adapter.Name
    ipHelper = [string](Get-Service iphlpsvc).Status
    listeners = @(Get-NetTCPConnection -State Listen | Select-Object LocalAddress, LocalPort)
    pilotRules = @(Get-NetFirewallRule -PolicyStore ActiveStore -Name 'AI-Piano-Studio-15B-*' -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty Name)
} | ConvertTo-Json -Depth 5 -Compress
"""
RANGES = tuple(ipaddress.IPv4Network(r) for r in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
RESERVED = {8766, 8767, 9443}


def command(*args: str, show: bool = False) -> str:
    result = subprocess.run(args, check=True, capture_output=True)
    output = result.stdout.decode("utf-8", errors="replace").strip()
    if show and output:
        print(output)
    return output


def powershell(body: str) -> str:
    return command("powershell.exe", "-NoProfile", "-Command", body)


def private_ip(value: str) -> ipaddress.IPv4Address:
    address = ipaddress.IPv4Address(value)
    if not any(address in network for network in RANGES):
        raise ValueError("Use an exact RFC 1918 IPv4 address.")
    return address


def inspect(laptop: str, lan_port: int, caddy_port: int, binding: str, names: tuple[str, str]) -> dict[str, Any]:
    state: dict[str, Any] = json.loads(powershell(INVENTORY))
    mode = command("wsl.exe", "-d", "Ubuntu-24.04", "--exec", "wslinfo", "--networking-mode")
    expected = [address for address in state["wifi"] if address["IPAddress"] == laptop]
    loopback = {row["LocalAddress"] for row in state["listeners"] if row["LocalPort"] == caddy_port}
    lan = [row["LocalAddress"] for row in state["listeners"] if row["LocalPort"] == lan_port]
    return {
        "interface": state["interface"], "networkCategory": state["category"], "wslMode": mode,
        "wifiAddresses": state["wifi"], "expectedPrefixLength": expected[0]["PrefixLength"] if expected else None,
        "privateFirewallEnabled": state["firewallEnabled"], "ipHelper": state["ipHelper"],
        "relayOnlyOnWindowsLoopback": loopback == {"127.0.0.1"}, "lanPortListeners": lan,
        "pilotForwardingPresent": bool(binding), "pilotRules": sorted(set(state["pilotRules"]) & set(names)),
    }


def address_blocks(allowed: list[ipaddress.IPv4Address]) -> list[str]:
    next_address = 0
    blocked = []
    for number in sorted(map(int, allowed)):
        if next_address < number:
            blocked.append(f"{ipaddress.IPv4Address(next_address)}-{ipaddress.IPv4Address(number - 1)}")
        next_address = number + 1
    if next_address <= 2**32 - 1:
        blocked.append(f"{ipaddress.IPv4Address(next_address)}-255.255.255.255")
    return blocked


def firewall_rule(name: str, action: str, laptop: str, port: int, addresses: list[str]) -> str:
    remote = ",".join(f"'{address}'" for address in addresses)
    return (
        f"New-NetFirewallRule -Name '{name}' -DisplayName '{name}' -Direction Inbound -Action {action} "
        f"-Profile Private -InterfaceAlias 'Wi-Fi' -LocalAddress '{laptop}' -Protocol TCP -LocalPort {port} "
        f"-RemoteAddress @({remote}) -EdgeTraversalPolicy Block"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "plan", "rollback"))
    parser.add_argument("--laptop", required=True, help="Expected Windows Wi-Fi IPv4 from the approved plan")
    parser.add_argument("--device", action="append", default=[], help="Approved source IPv4, repeat once per device")
    parser.add_argument("--lan-port", type=int, default=9444)
    parser.add_argument("--caddy-port", type=int, default=9445)
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Run this Windows NAT helper on Windows.")
    try:
        laptop = private_ip(args.laptop)
        if (
            any(not 1024 <= port <= 65535 or port in RESERVED for port in (args.lan_port, args.caddy_port))
            or args.lan_port == args.caddy_port
        ):
            raise ValueError("Use two dedicated ports distinct from 8766, 8767 and 9443.")
        port, relay = args.lan_port, args.caddy_port
        prefix = f"AI-Piano-Studio-15B-{laptop}-{port}"
        permit, deny = prefix + "-Allow", prefix + "-Block"
        portproxy = ("netsh", "interface", "portproxy")
        rules = command(*portproxy, "show", "v4tov4")
        bound = re.search(rf"^\s*{re.escape(str(laptop))}\s+{port}\s+(\S+\s+\d+)\s*$", rules, re.M)
        endpoint = " ".join(bound[1].split()) if bound else ""
        if args.action == "rollback":
            if not ctypes.windll.shell32.IsUserAnAdmin():
                raise ValueError("Run the approved rollback in an elevated PowerShell console.")
            if endpoint and endpoint != f"127.0.0.1 {relay}":
                raise ValueError("A different forwarding target exists. Its configuration has been left intact.")
            if endpoint:
                command(*portproxy, "delete", "v4tov4", f"listenaddress={laptop}", f"listenport={port}",
                        "protocol=tcp", show=True)
            powershell(f"Get-NetFirewallRule -Name '{permit}','{deny}' -ErrorAction SilentlyContinue | Remove-NetFirewallRule")
            print("Removed this pilot's Windows forwarding and two named firewall rules.")
            return

        state = inspect(str(laptop), port, relay, endpoint, (permit, deny))
        print(json.dumps(state, indent=2))
        if args.action == "check":
            return
        bits = state["expectedPrefixLength"]
        if bits is None or state["wslMode"] != "nat" or state["networkCategory"] != "Private":
            raise ValueError("The approved Wi-Fi IPv4, Windows Private profile or WSL NAT changed.")
        if not state["relayOnlyOnWindowsLoopback"] or state["ipHelper"] != "Running":
            raise ValueError("The dedicated Windows loopback relay or IP Helper was not observed.")
        if state["lanPortListeners"] or endpoint or state["pilotRules"]:
            raise ValueError("The candidate port or pilot rule names are in use.")
        devices = [private_ip(value) for value in args.device]
        network = ipaddress.IPv4Network(f"{laptop}/{bits}", strict=False)
        excluded = {network.network_address, network.broadcast_address, laptop}
        if (
            not 1 <= len(devices) <= 5 or len(set(devices)) != len(devices)
            or any(device in excluded or device not in network for device in devices)
        ):
            raise ValueError("Supply one to five distinct confirmed source IPv4 addresses on the selected Wi-Fi.")
        print("Preview only. Review the exact source addresses before approval:", *devices)
        if not state["privateFirewallEnabled"]:
            print("Set-NetFirewallProfile -Profile Private -Enabled True")
        print(firewall_rule(deny, "Block", str(laptop), port, address_blocks(devices)))
        print(firewall_rule(permit, "Allow", str(laptop), port, list(map(str, devices))))
        print(f"netsh interface portproxy add v4tov4 listenaddress={laptop} listenport={port} "
              f"connectaddress=127.0.0.1 connectport={relay} protocol=tcp")
        print(f'Rollback: python "{Path(__file__).resolve()}" rollback --laptop {laptop} '
              f"--lan-port {port} --caddy-port {relay}")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
