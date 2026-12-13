#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
root="${PIANO_SERVER_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/ai-piano-studio-phase15a}"
export PIANO_PROFILE=server-auth-https PIANO_SERVER_HOME="$root"
export PIANO_TLS_BUNDLE="${PIANO_TLS_BUNDLE:-$root/tls}"
export PIANO_CADDY_BIN="${PIANO_CADDY_BIN:-$root/tools/caddy}"
exec bash scripts/linux_server.sh "$@"
