#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd -- "$root"
[[ -t 0 && -t 1 ]] || { echo 'Use an interactive terminal for sudo.' >&2; exit 1; }
echo 'Read-only Docker inventory, logs and resource statistics for the Home Lab.'
sudo -v
umask 077
python3 tests/phase15c2_docker_inventory.py
echo 'Inventory saved to tests/phase15c2-docker-host.json.'
