#!/bin/sh
set -eu
umask 077
PIANO_TLS_PROXY_KEY=$(cat "$PIANO_TLS_BUNDLE/proxy.token")
export PIANO_TLS_PROXY_KEY
exec "${PIANO_CADDY_BIN:-/usr/bin/caddy}" run --config "${PIANO_CADDY_CONFIG:-/app/deploy/Caddyfile.staging}" --adapter caddyfile
