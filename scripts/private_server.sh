#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
export PIANO_PROFILE=server-auth-private
: "${PIANO_TLS_ORIGIN:?Set the exact private HTTPS origin}"
: "${PIANO_PRIVATE_BIND:?Set the Caddy IPv4 bind address}"
: "${PIANO_PRIVATE_PORT:?Set the Caddy listener port}"
: "${PIANO_TLS_BUNDLE:?Set the private TLS bundle directory}"
: "${PIANO_STUDIO_DATA:?Set a dedicated private data directory}"
export PIANO_SERVER_HOME="${PIANO_SERVER_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/ai-piano-studio-phase15b}"
export PIANO_CADDY_BIN="${PIANO_CADDY_BIN:-$PIANO_SERVER_HOME/tools/caddy}"
case "${1:-status}" in
    tls) exec bash scripts/linux_server.sh status ;;
    boundary)
        bash scripts/linux_server.sh status
        python3 -c 'from backend.studio.private_origin import private_origin, private_port; import os; private_origin(os.environ["PIANO_TLS_ORIGIN"]); private_port(os.environ["PIANO_PRIVATE_PORT"])'
        mapfile -t listeners < <(ss -H -ltn "sport = :$PIANO_PRIVATE_PORT" | awk '{print $4}')
        if (( ${#listeners[@]} != 1 )) || [[ "${listeners[0]}" != "$PIANO_PRIVATE_BIND:$PIANO_PRIVATE_PORT" ]]; then
            echo 'Unexpected Caddy listener address.' >&2
            exit 1
        fi
        test "$(stat -c %a -- "$PIANO_STUDIO_DATA/.proxy")" = 700
        test -S "$PIANO_STUDIO_DATA/.proxy/studio.sock"
        printf 'Caddy %s, backend private Unix socket.\n' "${listeners[0]}" ;;
    start|run|status|stop|logs|restart) exec bash scripts/linux_server.sh "$@" ;;
    *) echo 'Usage: private_server.sh {start|run|status|stop|logs|restart|tls|boundary}' >&2; exit 2 ;;
esac
