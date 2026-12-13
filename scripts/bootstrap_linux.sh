#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
profile="${PIANO_PROFILE:-server-local}"
instance=ai-piano-studio-phase13
if [[ "$profile" == server-auth ]]; then instance=ai-piano-studio-phase14; fi
if [[ "$profile" == server-auth-https ]]; then instance=ai-piano-studio-phase15a; fi
if [[ "$profile" == server-auth-private ]]; then instance=ai-piano-studio-phase15b; fi
root="${PIANO_SERVER_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/$instance}"
locks=(-r vendor/requirements-linux-cp312-amd64.lock)
if [[ "$profile" == server-auth || "$profile" == server-auth-https || "$profile" == server-auth-private ]]; then locks+=(-r vendor/requirements-auth-linux.lock); fi
python3 -c 'import platform,sys; assert platform.machine()=="x86_64" and sys.version_info[:2]==(3,12), "Requires Linux x86_64 and Python 3.12"'
umask 077
mkdir -p -- "$root/wheels"
python3 -m venv "$root/venv"
python="$root/venv/bin/python"
if [[ "${PIANO_OFFLINE:-0}" == 1 ]]; then
    "$python" -m pip install --no-index --find-links "$root/wheels" --only-binary=:all: --require-hashes "${locks[@]}"
    flags=(--offline)
else
    "$python" -m pip download --only-binary=:all: --require-hashes --dest "$root/wheels" "${locks[@]}"
    "$python" -m pip install --no-index --find-links "$root/wheels" --only-binary=:all: --require-hashes "${locks[@]}"
    flags=()
fi
if [[ -n "${PIANO_MODEL_FILE:-}" ]]; then flags+=(--copy-model "$PIANO_MODEL_FILE"); fi
"$python" scripts/server_model.py "$root/.ai-runtime" "${flags[@]}"
"$python" -c 'import numpy, scipy, soundfile, soxr, quickjs, onnxruntime; assert "CPUExecutionProvider" in onnxruntime.get_available_providers(); print("CPU runtime:", onnxruntime.__version__, "libsndfile:", soundfile.__libsndfile_version__)'
if [[ "$profile" == server-auth || "$profile" == server-auth-https || "$profile" == server-auth-private ]]; then
    "$python" -c 'from argon2 import PasswordHasher; from argon2.low_level import Type; assert PasswordHasher().type is Type.ID'
fi
