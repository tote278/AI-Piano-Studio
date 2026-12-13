"""Open the loopback Portainer UI in a browser with an isolated CA store."""
import json
import os
import tempfile
from pathlib import Path

from phase15c1_container import install_nss
from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "https://localhost:9446"
CA = Path.home() / ".local/share/ai-piano-studio-phase15c1/management-tls/ca.pem"
EVIDENCE = ROOT / "tests/phase15c1-portainer-ui.json"


def save(evidence):
    EVIDENCE.write_text(json.dumps(evidence, indent=2), "utf-8")


def main():
    os.umask(0o077)
    evidence = {}
    assert not (Path.home() / ".pki/nssdb").is_dir()
    with tempfile.TemporaryDirectory(prefix="portainer-browser-") as directory:
        env = install_nss(Path(directory), CA)
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = env["PLAYWRIGHT_BROWSERS_PATH"]
        os.environ["NODE_EXTRA_CA_CERTS"] = str(CA)
        with sync_playwright() as engine, engine.chromium.launch(
            channel="chromium", headless=False, env=env, args=["--no-proxy-server"]
        ) as browser:
            page = browser.new_page(viewport={"width":1280,"height":820})
            bearer = None

            def observe(request):
                nonlocal bearer
                if request.url.startswith(URL + "/api/"):
                    value = request.headers.get("authorization", "")
                    if value.startswith("Bearer "):
                        bearer = value

            page.on("request", observe)
            assert page.goto(URL, timeout=18000).ok
            assert page.evaluate("isSecureContext")
            evidence.update(url=URL, chrome=browser.version, certificateVerified=True, ui=True,
                            authenticated=False)
            save(evidence)
            page.bring_to_front()
            (ROOT / "tests/phase15c1-portainer-browser-ready.txt").write_text("PORTAINER_UI_OPEN\n")
            print("Portainer is open. Complete initialization and login in that browser.",flush=True)
            for _ in range(420):
                if page.is_closed():
                    break
                try:
                    page.wait_for_timeout(650)
                except Error:
                    if page.is_closed():
                        break
                    raise
                if not bearer:
                    continue
                authorization = {"Authorization": bearer}
                endpoints = page.request.get(URL+"/api/endpoints", headers=authorization)
                if not endpoints.ok:
                    continue
                evidence["authenticated"] = True
                environments = endpoints.json()
                evidence["localEnvironments"] = [{"name":item["Name"],"status":item["Status"]}
                                                  for item in environments if item.get("URL") == "unix:///var/run/docker.sock"]
                save(evidence)
                local = next((item for item in environments if item.get("URL")=="unix:///var/run/docker.sock"),None)
                if not local:
                    continue
                base = f"{URL}/api/endpoints/{local['Id']}/docker"
                paths = {"containers":"/containers/json?all=true","images":"/images/json",
                         "networks":"/networks","volumes":"/volumes"}
                inventory = {}
                for label, route in paths.items():
                    reply = page.request.get(base+route,headers=authorization)
                    assert reply.ok,(label,reply.status)
                    details = reply.json()
                    if label == "containers":
                        target = [r for r in details if "/piano-homelab-app-studio-1" in r["Names"]]
                        candidates = [r for r in details if r["State"] == "exited" and
                                      r["Labels"].get("com.docker.compose.project","").startswith("piano-homelab-qa-worker-")
                                      and r["Labels"].get("com.docker.compose.service")=="studio"]
                    inventory[label] = len(details["Volumes"] if label=="volumes" else details)
                assert len(target)==1
                container = target[0]["Id"]
                stats = page.request.get(base+f"/containers/{container}/stats?stream=false",headers=authorization)
                logs = page.request.get(base+f"/containers/{container}/logs?stdout=true&stderr=true&tail=10",headers=authorization)
                assert stats.ok and logs.ok
                evidence.update(inventory=inventory, containerStats=bool(stats.json().get("memory_stats")),
                                scopedLogsBytes=len(logs.body()))
                if candidates:
                    fixture = candidates[0]["Id"]
                    try:
                        for action in ("start","stop","restart"):
                            reply = page.request.post(base+f"/containers/{fixture}/{action}",headers=authorization)
                            assert reply.ok,(action,reply.status)
                    finally:
                        reply = page.request.post(base+f"/containers/{fixture}/stop",headers=authorization)
                        assert reply.ok or reply.status == 304
                    evidence["onlyQAContainerLifecycle"] = True
                save(evidence)
                page.screenshot(path=ROOT/"tests/phase15c1-portainer.png",animations="disabled")
                print("Portainer local environment, inventory, stats and logs verified.",flush=True)
                # Leave the browser for the operator while retaining a bounded verifier session.
                page.wait_for_timeout(45000)
                break


if __name__ == "__main__":
    main()
