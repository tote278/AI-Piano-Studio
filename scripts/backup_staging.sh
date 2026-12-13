#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ "$#" != 1 || ! -d "$1" ]]; then
    echo 'Pass an existing private backup directory. Stop the target instance before backup.' >&2
    exit 2
fi
destination=$(realpath -- "$1")
if [[ $(stat -c '%u:%a' -- "$destination") != "$(id -u):700" ]]; then
    echo 'Use a backup directory owned by the current operator with mode 0700.' >&2
    exit 2
fi
name="studio-v5-$(date -u +%Y%m%dT%H%M%SZ).zip"
bash "$(dirname -- "${BASH_SOURCE[0]}")/auth_admin.sh" backup --archive "$destination/$name"
(
    cd -- "$destination"
    set -o noclobber
    sha256sum "$name" > "$name.sha256"
)
printf '%s\n' "$destination/$name"
