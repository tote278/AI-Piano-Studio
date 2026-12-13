#!/bin/sh
set -eu
case "$1" in
  Caddyfile.maintenance|Caddyfile.public)
    rm -f /run/piano-edge/origin.sock /run/piano-probe/origin.sock
    ;;
  Caddyfile.local) ;;
  *) exit 2 ;;
esac
export PIANO_TLS_PROXY_KEY="$(cat /run/piano-tls/proxy.token)"
export PIANO_TLS_ORIGIN_HOST="${PIANO_TLS_ORIGIN#https://}"
exec /usr/local/bin/caddy run --config "/etc/piano/$1" --adapter caddyfile
