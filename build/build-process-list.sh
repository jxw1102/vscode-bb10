#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
    printf 'Usage: %s <output executable>\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
toolchain="${BB10_TOOLCHAIN:-$project/../cloud-projects/bb10-toolchain-arm64}"
compiler="$toolchain/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi-gcc"
mkdir -p "$(dirname "$1")"
temporary="$(mktemp "$(dirname "$1")/.bb10-process-list.XXXXXX")"
trap 'rm -f "$temporary"' EXIT
"$compiler" -std=c11 -D_QNX_SOURCE -D_FILE_OFFSET_BITS=64 -Wall -Wextra -Werror \
    -O2 "$project/packaging/bb10-process-list.c" -o "$temporary"
chmod 755 "$temporary"
mv "$temporary" "$1"
