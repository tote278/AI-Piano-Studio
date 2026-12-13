#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd -- "$root"
[[ -t 0 && -t 1 ]] || { echo 'Use a terminal for interactive sudo.' >&2; exit 1; }
echo 'Checking sandbox, Piano Clean, worker crash recovery and timeout in an isolated QA project.'
sudo -v
exec > >(tee -a tests/phase15c1-worker.log) 2>&1
"$HOME/.local/share/ai-piano-studio-phase15b/browser-qa/bin/python" tests/phase15c1_worker.py
echo 'WORKER_QA_OK' | tee tests/phase15c1-worker-ready.txt
