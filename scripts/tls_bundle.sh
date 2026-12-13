#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ "$#" -lt 1 || "$#" -gt 2 || -e "$1" ]]; then
    echo 'Usage: tls_bundle.sh NEW_ABSOLUTE_DIRECTORY [private-host-or-IP]' >&2
    exit 2
fi
directory="$1"
host=localhost
leaf=localhost
ca_name='AI Piano Studio Staging CA'
kind=DNS
subject=localhost
if [[ "$#" == 2 ]]; then
    host="$2"
    kind=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && python3 -c 'import sys; from backend.studio.private_origin import san_kind; print(san_kind(sys.argv[1]))' "$host")
    leaf=private
    subject='AI Piano Studio Private'
    ca_name='AI Piano Studio Private Pilot CA'
fi
mkdir -m 700 -- "$directory"
cd -- "$directory"
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out ca.key
openssl req -x509 -new -key ca.key -sha256 -days 30 -subj "/CN=$ca_name" \
  -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
  -addext 'keyUsage=critical,keyCertSign,cRLSign' -out ca.pem
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$leaf.key"
openssl req -new -key "$leaf.key" -subj "/CN=$subject" -out "$leaf.csr"
cat > "$leaf.ext" <<EOF
subjectAltName=$kind:$host
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=serverAuth
EOF
openssl x509 -req -in "$leaf.csr" -CA ca.pem -CAkey ca.key -CAcreateserial \
  -out "$leaf.pem" -days 14 -sha256 -extfile "$leaf.ext"
openssl rand -hex 32 > proxy.token
verify=-verify_hostname
if [[ "$kind" == IP ]]; then verify=-verify_ip; fi
openssl verify -CAfile ca.pem "$verify" "$host" "$leaf.pem"
