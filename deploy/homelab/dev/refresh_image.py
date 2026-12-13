"""Replace only the Studio Dev image behind an already approved, unchanged connector."""
import fcntl
import os
import re
import sys
from pathlib import Path

SNAPSHOT = Path("/opt/totet-homelab/deploy/homelab")
sys.path.insert(0, str(SNAPSHOT / "dev"))
import dev  # type: ignore[import-not-found]  # noqa: E402

LIVE = "ai-piano-studio:homelab-15c3-dev"


def refresh(candidate):
    if os.geteuid() or not re.fullmatch(r"sha256:[0-9a-f]{64}", candidate):
        raise ValueError("Expected the verified local candidate image ID and a root-owned copy of this script.")
    os.umask(0o077)
    receipt = dev.STATE / "public-url"
    with (dev.STATE / ".operator-lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        origin = receipt.read_text("ascii").strip()
        identity = dev.connector_instance()

        def verify_origin():
            if (not dev.QUICK_ORIGIN.fullmatch(origin) or receipt.read_text("ascii").strip() != origin
                    or dev.connector_instance() != identity or dev.candidate_origin() != origin):
                raise RuntimeError("Connector approval changed")

        def idle():
            dev.compose("exec", "-T", "studio-dev", "python", "-IBc",
                        (SNAPSHOT / "control/queue_check.py").read_text(), "/var/lib/piano-studio")

        def open_gate():
            dev.edge_health(origin, "maintenance")
            dev.command(sys.executable, dev.HERE / "network_check.py", "--live")
            dev.check_candidate(origin)
            verify_origin()
            flag = dev.STATE / "control/.next"
            flag.touch()
            flag.chmod(0o444)
            flag.replace(dev.ONLINE)
            dev.edge_health(origin, "healthy")
            dev.edge_homepage(origin)

        def install(image):
            dev.command(*dev.DOCKER, "image", "tag", image, LIVE)
            dev.compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "--wait-timeout", "90",
                        "studio-dev", origin=origin, config="Caddyfile.public")

        verify_origin()
        if not dev.ONLINE.is_file():
            raise RuntimeError("This maintenance path requires an active, verified demo.")
        idle()
        old = dev.command(*dev.DOCKER, "inspect", "-f", "{{.Image}}",
                          "piano-studio-dev-studio-dev-1", capture=True).strip()
        assert re.fullmatch(r"sha256:[0-9a-f]{64}", old)
        dev.command(*dev.DOCKER, "image", "inspect", "-f", "{{.Id}}", candidate, capture=True)
        dev.ONLINE.unlink()
        changing = False
        try:
            dev.edge_health(origin, "maintenance")
            idle()
            changing = True
            install(candidate)
            open_gate()
        except BaseException:
            dev.ONLINE.unlink(missing_ok=True)
            try:
                if changing:
                    install(old)
                open_gate()
            except BaseException:
                dev.ONLINE.unlink(missing_ok=True)
                raise
            raise
        print(f"Verified {origin}. Previous backend image: {old}", flush=True)


if __name__ == "__main__":
    refresh(sys.argv[1])
