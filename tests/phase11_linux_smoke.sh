#!/bin/sh
# Run only in an existing Linux environment, from the project root.
set -eu
scratch=$(mktemp -d -t piano11-linux.XXXXXXXX)
cleanup() {
    if [ -n "${server:-}" ]; then kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; fi
}
trap cleanup EXIT
python3 -m venv "$scratch/venv"
python="$scratch/venv/bin/python"
"$python" -m pip --disable-pip-version-check --no-cache-dir install -q --timeout 15 -r requirements.txt
PIANO_STUDIO_DATA="$scratch/data" "$python" -m uvicorn backend.studio.app:create_app \
    --factory --host 127.0.0.1 --port 0 > "$scratch/uvicorn.log" 2>&1 &
server=$!
for _ in $(seq 1 90); do
    url=$(sed -n 's/.*Uvicorn running on \(http:\/\/127\.0\.0\.1:[0-9]*\).*/\1/p' "$scratch/uvicorn.log")
    if [ -n "$url" ]; then break; fi
    if ! kill -0 "$server" 2>/dev/null; then cat "$scratch/uvicorn.log"; exit 1; fi
    sleep .2
done
"$python" - "$url" <<'PY'
import hashlib,json,sys,urllib.request
from pathlib import Path
base=sys.argv[1]
def fetch(path,data=None,headers=None):
    return urllib.request.urlopen(urllib.request.Request(base+path,data,headers or {}),timeout=6).read()
health=json.loads(fetch('/api/health'))
sys_info=json.loads(fetch('/api/system'))
ai=json.loads(fetch('/api/ai/status'))
assert health=={'status':'ok'} and sys_info['sqlite']['schema']==4
assert not sys_info['ai']['ready'] and not ai['setupSupported']
assert b'<script' in fetch('/')
original=Path('tests/phase09-final.mid').read_bytes()
song=json.loads(fetch('/api/library/import?name=linux.mid',original,{'X-Studio-Library':'1'}))
identity=hashlib.sha256(original).hexdigest()
assert song['id']==identity and song['notes']==30
assert fetch('/api/library/assets/'+identity)==original
print(json.dumps({'version':sys_info['version'],'health':health,'sqlite':sys_info['sqlite'],'static':True,
                 'backendRssBytes':sys_info['backend']['workingSetBytes'],'aiReady':sys_info['ai']['ready'],
                 'midiBytesVerified':True,'sha256':identity}))
PY
