#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Muhammad H. Ali
# SPDX-License-Identifier: MIT
set -euo pipefail
[[ $# == 2 ]] || { echo "usage: $0 CLYTHC OUT" >&2; exit 2; }
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
sdk=$(dirname -- "$(dirname -- "$(realpath -- "$1")")")
out=$(realpath -m -- "$2")
mkdir -p -- "$out"
export ZIG_LOCAL_CACHE_DIR="$out/.build/zig-local" ZIG_GLOBAL_CACHE_DIR="$out/.build/zig-global"
"$sdk/libexec/zig-c.sh" -std=c11 -Wall -Wextra -Werror -g0 -Wl,--strip-debug "$src/linux/workers.c" "$sdk/lib/allocator.o" -pthread -o "$out/http-workers"
"$sdk/libexec/audit_no_gnu_abi.sh" "$out/http-workers"
notices=()
if [[ -f "$src/sources.txt.licenses.json" ]]; then notices+=("$src/sources.txt.licenses.json"); fi
python3 -B "$sdk/libexec/notices.py" "$sdk/ExternalLicenses.json" "$out/http-workers.licenses.json" "${notices[@]}"
