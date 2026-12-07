#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Muhammad H. Ali
# SPDX-License-Identifier: MIT
set -euo pipefail
[[ $# == 4 ]] || { echo "usage: bash build-feed.sh CLYTHC WEB_MODULE_DIR TLS_MODULE_DIR OUTPUT" >&2; exit 2; }
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
bindings=()
for name in h2wire web; do bindings+=(--module "$name=$2/$name.cmod"); done
for name in sha256 tlskeys tlsrecords x25519 x509 tlsclient; do bindings+=(--module "$name=$3/$name.cmod"); done
exec "$1" build "$source_dir/examples/feed.clyth" "${bindings[@]}" -o "$4"
