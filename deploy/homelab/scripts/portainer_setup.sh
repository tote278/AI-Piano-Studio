#!/usr/bin/env bash
# Show the token on the operator's terminal. Never pipe this script into a file.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd -- "$root"
[[ -t 0 && -t 1 ]] || { echo 'Open this script in a visible terminal.' >&2; exit 1; }
ca="${XDG_DATA_HOME:-$HOME/.local/share}/ai-piano-studio-phase15c1/management-tls/ca.pem"
admin_status=$(curl --noproxy localhost --cacert "$ca" -s -o /dev/null -w '%{http_code}' \
    https://localhost:9446/api/users/admin/check || true)
if [[ "$admin_status" == 204 ]]; then
    echo 'Portainer already has an administrator. Open https://localhost:9446 and log in.'
    read -r -p 'Press Enter to close this terminal. ' _
    exit 0
fi
echo 'Reading the setup log of piano-homelab-management-portainer-1.'
sudo -v
target=piano-homelab-management-portainer-1
engine=(sudo docker --context default)
events=$("${engine[@]}" logs --tail 300 "$target" 2>&1)
last_event=$(awk 'tolower($0) ~ /setup_token|setup token|timed out for security purposes/ {last=$0} END {print last}' <<< "$events")
if [[ "${last_event,,}" == *"timed out for security purposes"* ]]; then
    echo 'Initial setup timed out. Restarting only the Portainer container.'
    "${engine[@]}" restart "$target" >/dev/null
    for ((i=0;i<20;i++)); do
        events=$("${engine[@]}" logs --since 25s "$target" 2>&1)
        last_event=$(awk 'tolower($0) ~ /setup_token|setup token/ {last=$0} END {print last}' <<< "$events")
        [[ -n "$last_event" ]] && break
        sleep 1
    done
fi
if [[ -n "$last_event" && "${last_event,,}" != *"timed out for security purposes"* ]]; then
    printf '\n%s\n\n' "$last_event"
    printf '%s\n' 'Setup-token log line located. Value was displayed only in the local terminal.' > tests/phase15c1-portainer-setup-receipt.txt
    echo 'Copy the setup token value into the Setup token field at https://localhost:9446.'
else
    echo 'No setup-token line is present. Check whether Portainer has already been initialized.'
    printf '%s\n' 'No setup-token log line found in the inspected startup logs.' > tests/phase15c1-portainer-setup-receipt.txt
fi
read -r -p 'Press Enter to close this terminal after setup. ' _
