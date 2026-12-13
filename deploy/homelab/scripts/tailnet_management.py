"""Plan or operate only the dedicated Windows Portainer Serve endpoint."""
import argparse
import http.client
import json
import os
import re
import shutil
import ssl
import subprocess
from pathlib import Path
from typing import Any

PORT = 10446
BRIDGE_PORT = 9456
TARGET = f"http://127.0.0.1:{BRIDGE_PORT}"
ROOT = Path(__file__).resolve().parents[3]
BRIDGE_SCRIPT = "deploy/homelab/scripts/remote_bridge.sh"


def tailscale_path() -> str:
    cli = shutil.which("tailscale")
    if cli:
        return cli
    candidate = Path(os.environ["ProgramFiles"]) / "Tailscale/tailscale.exe"
    if not candidate.is_file():
        raise ValueError("Windows Tailscale CLI is unavailable.")
    return str(candidate)


def query(cli: str, *parts: str) -> dict[str, Any]:
    result = subprocess.check_output([cli, *parts], timeout=12)
    data = json.loads(result)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("Unexpected Tailscale response.")
    return data


def occupied_ports(config: dict[str, Any]) -> set[str]:
    ports = set(config.get("TCP") or {})
    for category in ("Web", "AllowFunnel"):
        ports.update(authority.rsplit(":", 1)[-1] for authority in (config.get(category) or {}))
    for foreground in (config.get("Foreground") or {}).values():
        ports.update(occupied_ports(foreground))
    return ports


def bridge(action: str, authority: str) -> None:
    subprocess.run(["wsl.exe", "-d", "Ubuntu-24.04", "--cd", str(ROOT), "--exec", "bash",
                    BRIDGE_SCRIPT, action, authority], check=True, timeout=30)


def local_status(ca: Path) -> str:
    context = ssl.create_default_context(cafile=str(ca))
    connection = http.client.HTTPSConnection("localhost", 9446, context=context, timeout=4)
    try:
        connection.request("GET", "/api/status")
        response = connection.getresponse()
        data = json.loads(response.read())
        if response.status != 200:
            raise RuntimeError("Portainer local health check failed.")
        return str(data["Version"])
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "plan", "start", "stop", "logs"))
    parser.add_argument("--host", required=True, help="Exact MagicDNS hostname shown by the Windows node")
    parser.add_argument("--approved", action="store_true", help="Confirm approved policy, devices and certificate")
    parser.add_argument("--ca", type=Path, default=ROOT / ".release-build/phase15c1-trust/management.pem",
                        help="Portainer management CA certificate")
    args = parser.parse_args()
    try:
        host = args.host.lower()
        if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.){2}ts\.net", host):
            raise ValueError("Supply a canonical node MagicDNS hostname.")
        authority = f"{host}:{PORT}"
        cli = tailscale_path()
        state = query(cli, "status", "--json")
        this_host = (state.get("Self") or {}).get("DNSName", "").rstrip(".").lower()
        if host != this_host:
            raise ValueError("The approved hostname does not match the current Windows node.")
        serve = query(cli, "serve", "status", "--json")
        funnel = query(cli, "funnel", "status", "--json")
        enabled = host in {name.rstrip(".").lower() for name in (state.get("CertDomains") or ())}
        handlers = serve.get("Web", {}).get(authority, {}).get("Handlers", {})
        web = serve.get("TCP", {}).get(str(PORT), {})
        mine = handlers == {"/": {"Proxy": TARGET}} and web == {"HTTPS": True}
        others = set(serve.get("Web", {})) - {authority}
        active_funnel = any(value for value in (funnel.get("AllowFunnel") or {}).values())
        if args.action == "logs":
            bridge("logs", authority)
            return
        if args.action == "stop":
            if (
                not mine or any(x.endswith(f":{PORT}") for x in others)
                or str(PORT) in occupied_ports({"Foreground": serve.get("Foreground") or {}})
                or str(PORT) in occupied_ports({"AllowFunnel": serve.get("AllowFunnel") or {}})
            ):
                raise ValueError("The dedicated mapping differs from this project. No changes made.")
            subprocess.run([cli, "serve", "--bg", f"--https={PORT}", "--set-path=/", "off"], check=True)
            bridge("stop", authority)
            return
        local = local_status(args.ca)
        print(json.dumps({"host":host,"candidateUrl":f"https://{authority}","connected":state.get("BackendState")=="Running",
                          "magicDNS":(state.get("CurrentTailnet") or {}).get("MagicDNSEnabled"),
                          "certificateCapability":enabled,"portainerVersion":local,"homeLabServePresent":mine,
                          "existingServePorts":sorted(occupied_ports(serve)),"funnelConfigured":active_funnel}, indent=2))
        if args.action == "status":
            return
        if args.action == "plan":
            print(f'tailscale serve --bg --https={PORT} --set-path=/ {TARGET}')
            print(f'tailscale serve --bg --https={PORT} --set-path=/ off')
            return
        if not args.approved:
            raise ValueError("Obtain approval for the exact grant, peer and certificate before activating Serve.")
        if not enabled or state.get("BackendState") != "Running":
            raise ValueError("Windows Tailscale and certificate capability must be ready.")
        if str(PORT) in occupied_ports(serve) | occupied_ports(funnel):
            raise ValueError("The requested port already has a Tailscale mapping.")
        bridge("start", authority)
        subprocess.run([cli, "serve", "--bg", f"--https={PORT}", "--set-path=/", TARGET], check=True)
        updated = query(cli, "serve", "status", "--json")
        if updated.get("Web", {}).get(authority, {}).get("Handlers") != {"/": {"Proxy": TARGET}}:
            raise RuntimeError("The configured Serve endpoint needs operator review.")
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
