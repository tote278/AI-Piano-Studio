#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
cd -- "$root"
[[ -t 0 && -t 1 ]] || { echo 'Use a terminal for interactive sudo.' >&2; exit 1; }
echo 'Running HTTPS, AI worker and volume acceptance on dedicated Home Lab QA stacks.'
sudo -v
exec > >(tee -a "$root/tests/phase15c1-container-qa.log") 2>&1
"$HOME/.local/share/ai-piano-studio-phase15b/browser-qa/bin/python" tests/phase15c1_container.py
echo 'CONTAINER_QA_OK' | tee tests/phase15c1-qa-ready.txt
