#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd -- "$root"
[[ -t 0 && -t 1 ]] || { echo 'Use a terminal for interactive sudo.' >&2; exit 1; }
echo 'Checking Caddy logs, starting Portainer and verifying the Piano container in isolated QA volumes.'
sudo -v
exec > >(tee -a "$root/tests/phase15c1-runtime-verification.log") 2>&1
lab=deploy/homelab/scripts/lab.sh
sudo docker --context default logs --tail 20 piano-homelab-app-proxy-1 > tests/phase15c1-proxy-initial.log 2>&1 || true
bash "$lab" management-start
echo 'MANAGEMENT_RUNNING' | tee tests/phase15c1-management-ready.txt
bash "$lab" build
bash "$lab" piano-start
bash "$lab" status
bash "$lab" stats
sudo docker --context default system df
sudo docker --context default image inspect ai-piano-studio:homelab-15c1 --format '{{.Id}} bytes={{.Size}}'
sudo docker --context default ps --format '{{.Names}} {{.Image}} {{.Ports}}'
sudo docker --context default network ls --filter name=piano-homelab
sudo docker --context default volume ls --filter name=piano-homelab
ss -H -ltn '( sport = :9446 or sport = :9448 or sport = :2375 or sport = :2376 )'
echo 'STACKS_RUNNING' | tee tests/phase15c1-stacks-ready.txt
"$HOME/.local/share/ai-piano-studio-phase15b/browser-qa/bin/python" tests/phase15c1_container.py
echo 'CONTAINER_QA_OK' | tee tests/phase15c1-qa-ready.txt
