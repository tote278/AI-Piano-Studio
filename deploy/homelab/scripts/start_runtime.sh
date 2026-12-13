#!/usr/bin/env bash
# Operator enters sudo directly in this terminal, then starts the two named stacks.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd -- "$root"
[[ -t 0 && -t 1 ]] || { echo 'Use a terminal for interactive sudo.' >&2; exit 1; }
echo 'Starting the scoped Home Lab stacks, with TLS loopback ports 9446 and 9448.'
sudo -v
exec > >(tee -a "$root/tests/phase15c1-container-start.log") 2>&1
for port in 9446 9448; do
    if [[ -n "$(ss -H -ltn "sport = :$port")" ]]; then
        echo "Port $port is already occupied." >&2
        exit 1
    fi
done
lab=deploy/homelab/scripts/lab.sh
bash "$lab" prepare
bash "$lab" build
bash "$lab" piano-start
bash "$lab" management-start
bash "$lab" status
bash "$lab" stats
sudo docker --context default system df
sudo docker --context default image inspect ai-piano-studio:homelab-15c1 --format '{{.Id}} bytes={{.Size}}'
sudo docker --context default ps --format '{{.Names}} {{.Image}} {{.Ports}}'
sudo docker --context default network ls --filter name=piano-homelab
sudo docker --context default volume ls --filter name=piano-homelab
ss -H -ltn '( sport = :9446 or sport = :9448 or sport = :2375 or sport = :2376 )'
echo 'STACKS_RUNNING' | tee "$root/tests/phase15c1-stacks-ready.txt"
