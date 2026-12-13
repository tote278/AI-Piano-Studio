#!/usr/bin/env bash
# Local host entry point. Only Docker access uses the operator's existing sudo permission.
set -euo pipefail
cd -- "$(dirname "$0")"
engine=(sudo /usr/bin/docker --context default)
cid=$("${engine[@]}" ps --filter label=com.docker.compose.project=piano-studio-dev \
    --filter label=com.docker.compose.service=studio-dev --format '{{.ID}}')
[[ $cid =~ ^[0-9a-f]{12}$ ]] || { echo 'Expected exactly one running Dev Studio.' >&2; exit 1; }
if [[ ${1:-} == community ]]; then
    shift
    exec "${engine[@]}" exec -u 10001:10001 "$cid" python -m backend.studio.community --data /var/lib/piano-studio "$@"
fi
exec "${engine[@]}" exec -i -u 10001:10001 "$cid" python - "$@" < operator.py
