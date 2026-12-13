#!/usr/bin/env bash
# Called by the WSL operator after building the committed image. No live Compose inputs.
set -euo pipefail
umask 077
[[ $# == 1 && $1 =~ ^sha256:[a-f0-9]{64}$ ]]
image=$1
root=$(pwd)
stage=$(mktemp -d)
qa="piano-dev-candidate-${stage##*.}"
qa=${qa,,}
export DEV_STATE="$stage" DEV_ORIGIN=https://localhost:9460 DEV_REGISTRATION=1 QA_IMAGE="$image"
export DEV_PATHS
DEV_PATHS=$(python3 -c 'from backend.studio.tunnel_policy import PUBLIC_PATHS; print(PUBLIC_PATHS)')
if ss -Hltn 'sport = :9460' | read -r _; then echo 'Candidate port occupied' >&2; exit 1; fi
cat > "$stage/candidate.yml" <<'YAML'
services:
  studio-dev:
    image: ${QA_IMAGE}
YAML
# Explicitly pass only the deployment values to privileged Compose.
compose=(sudo env "DEV_STATE=$DEV_STATE" "DEV_ORIGIN=$DEV_ORIGIN" "DEV_PATHS=$DEV_PATHS" "DEV_REGISTRATION=1" "QA_IMAGE=$image"
         /usr/bin/docker --context default compose -p "$qa" -f "$root/deploy/homelab/dev/compose.yaml" -f "$stage/candidate.yml" --profile local)
cleanup(){
    "${compose[@]}" down --timeout 15
    # This mktemp directory holds only the candidate certificate, proof and override.
    sudo rm -f -- "$stage/tls/proxy.token" "$stage/tls/localhost.key"
    rm -rf -- "$stage"
}
trap cleanup EXIT
mkdir "$stage/tls"
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=Candidate-QA -days 1 \
    -keyout "$stage/ca.key" -out "$stage/ca.pem" 2>/dev/null
openssl req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=localhost \
    -keyout "$stage/tls/localhost.key" -out "$stage/leaf.csr" 2>/dev/null
echo 'subjectAltName=DNS:localhost,IP:127.0.0.1' > "$stage/leaf.ext"
openssl x509 -req -in "$stage/leaf.csr" -CA "$stage/ca.pem" -CAkey "$stage/ca.key" -CAcreateserial -days 1 \
    -extfile "$stage/leaf.ext" -out "$stage/tls/localhost.pem"
openssl rand -hex 32 > "$stage/tls/proxy.token"
chmod 0755 "$stage/tls"
chmod 0644 "$stage/tls/localhost.pem"
sudo chown 10001:10001 "$stage/tls/proxy.token" "$stage/tls/localhost.key"
"${compose[@]}" up -d --no-build --wait --wait-timeout 90 studio-dev caddy-local
curl --retry 4 --fail --silent --cacert "$stage/ca.pem" https://localhost:9460/api/health
"$HOME/.local/share/ai-piano-studio-phase15b/browser-qa/bin/python" tests/phase161_candidate.py "$stage/ca.pem"
