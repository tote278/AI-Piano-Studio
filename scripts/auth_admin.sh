#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
profile="${PIANO_PROFILE:-server-auth}"
instance=ai-piano-studio-phase14
if [[ "$profile" == server-auth-https ]]; then instance=ai-piano-studio-phase15a; fi
if [[ "$profile" == server-auth-private ]]; then
    instance=ai-piano-studio-phase15b
    : "${PIANO_STUDIO_DATA:?Set a dedicated private data directory}"
fi
root="${PIANO_SERVER_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/$instance}"
export PIANO_PROFILE="$profile" PIANO_STUDIO_DATA="${PIANO_STUDIO_DATA:-$root/data}"
exec "$root/venv/bin/python" -m backend.studio.auth_ops "$@"
