#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.."
snapshot=/run/totet-homelab/status.json
unit() {
    sudo -n /usr/bin/systemctl start "totet-homelab-$1.service"
}
status() {
    unit status || return
    /usr/bin/python3 -IB - "$snapshot" "${1:-summary}" <<'PY'
import json, sys
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text())
if sys.argv[2] == "url":
    print(data["url"] or "")
else:
    for service, item in data["services"].items():
        print(f"{service:10} {item['state']:8} {item['url']}  {item['detail']}")
    print("Kuma dashboard", data["dashboard"], "http://127.0.0.1:3001/dashboard")
    print("Kuma monitors", data["kuma"])
    print("TLS", *data["tls"])
    print("Backup", *data["backup"])
    print("Public Dev", data["public"], data["url"] or "")
    if data["dashboard"] != "up" or any(data["services"][key]["state"] != "up" for key in ("portainer", "piano")):
        sys.exit(1)
PY
}
native() (
    # The preview wrapper starts a long-lived process. It must release the launcher lock.
    exec 8>&-
    state="$HOME/.local/share"
    export PIANO_SERVER_HOME="$state/ai-piano-studio-$1"
    export PIANO_STUDIO_DATA="$PIANO_SERVER_HOME/data"
    port=$2
    shift 2
    # Treat an occupied port as existing. The report verifies TLS and health independently.
    [[ -z $(/usr/bin/ss -Hltn "sport = :$port") ]] || return 0
    [[ -x "$PIANO_SERVER_HOME/venv/bin/python" && -d "$PIANO_STUDIO_DATA" && -f "$1/dist/index.html" ]] || return 1
    shift
    /usr/bin/env "$@"
)
case "${1:-local}" in
    local)
        [[ $(id -u) != 0 ]] || exit 2
        mkdir -p -m 0700 "$HOME/.local/state/totet-homelab"
        exec 8>"$HOME/.local/state/totet-homelab/local-start.lock"
        flock -w 45 8
        result=0
        unit core || result=1
        native phase14 8767 .release-build/phase14-work \
            PIANO_PROFILE=server-auth PIANO_SERVER_PORT=8767 bash .release-build/phase14-work/scripts/linux_server.sh start ||
            echo "Native Auth 8767: start failed"
        native phase15a 9443 .release-build/phase15a-work \
            PIANO_TLS_BUNDLE="$HOME/.local/share/ai-piano-studio-phase15a/tls" \
            bash .release-build/phase15a-work/scripts/https_staging.sh start || echo "HTTPS staging 9443: start failed"
        origin=$(/usr/bin/python3 -IB -c 'import json;print(json.load(open("tests/phase15b-lan-tls.json"))["candidateUrl"])')
        native phase15b 9445 .release-build/phase15b-work PIANO_TLS_ORIGIN="$origin" \
            PIANO_PRIVATE_BIND=127.0.0.1 PIANO_PRIVATE_PORT=9445 \
            PIANO_TLS_BUNDLE="$HOME/.local/share/ai-piano-studio-phase15b/tls-lan" \
            bash .release-build/phase15b-work/scripts/private_server.sh start || echo "Private preview 9445: start failed"
        status || result=1
        exit "$result"
        ;;
    status) status ;;
    public)
        url=$(status url)
        if [[ -n "$url" ]]; then echo "Public Dev: $url"; exit 0; fi
        unit public
        # The controller remains under systemd; status is published only after the existing gate passes.
        for ((attempt=0; attempt<65; attempt++)); do
            if ! systemctl is-active --quiet totet-homelab-public.service; then
                echo "Public gate stopped. See journalctl -u totet-homelab-public.service -n 30."
                exit 1
            fi
            url=$(status url)
            if [[ -n "$url" ]]; then
                echo "Public Dev: $url"
                status || :
                echo "Keep this window open while sharing the demo. Use menu item 9 in another window to close it."
                while systemctl is-active --quiet totet-homelab-public.service; do sleep 10; done
                exit 0
            fi
            sleep 4
        done
        echo "Public gate still pending. Use launcher status to check."
        exit 1
        ;;
    close) unit close; status ;;
    *) exit 2 ;;
esac
