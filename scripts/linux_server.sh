#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
profile="${PIANO_PROFILE:-server-local}"
instance=ai-piano-studio-phase13
if [[ "$profile" == server-auth ]]; then instance=ai-piano-studio-phase14; fi
if [[ "$profile" == server-auth-https ]]; then instance=ai-piano-studio-phase15a; fi
if [[ "$profile" == server-auth-private ]]; then instance=ai-piano-studio-phase15b; fi
root="${PIANO_SERVER_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/$instance}"
export PIANO_PROFILE="$profile" PIANO_AI_HOME="$root"
export PIANO_STUDIO_DATA="${PIANO_STUDIO_DATA:-$root/data}"
python="$root/venv/bin/python"
[[ -x "$python" ]] || { echo 'Run bash scripts/bootstrap_linux.sh first.' >&2; exit 1; }
umask 077
mkdir -p -- "$PIANO_STUDIO_DATA"
action="${1:-status}"
shift || true
case "$action" in
    run) exec "$python" -m backend.studio.server serve ;;
    start)
        if "$python" -m backend.studio.server status 2>/dev/null; then exit 0; fi
        nohup "$python" scripts/server_log.py "$PIANO_STUDIO_DATA/server.log" "$python" -m backend.studio.server serve \
            </dev/null >/dev/null 2>&1 &
        child=$!
        for ((i=0; i<60; i++)); do
            if "$python" -m backend.studio.server status 2>/dev/null; then exit 0; fi
            kill -0 "$child" 2>/dev/null || break
            sleep 0.2
        done
        echo 'Start did not reach health. See server.log.' >&2
        exit 1 ;;
    restart)
        "$python" -m backend.studio.server stop
        exec bash "$0" start ;;
    logs) exec tail -n 60 -F "$PIANO_STUDIO_DATA/server.log" ;;
    status|stop|backup|restore) exec "$python" -m backend.studio.server "$action" "$@" ;;
    *) echo "Usage: $0 {run|start|stop|restart|status|logs|backup ZIP|restore ZIP}" >&2; exit 2 ;;
esac
