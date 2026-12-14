#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 4 ]]; then
    printf 'Usage: %s <node-pty source> <Node headers> <node-addon-api headers> <output.node>\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
source_dir="$(cd "$1" && pwd)"
node_headers="$(cd "$2" && pwd)"
addon_headers="$(cd "$3" && pwd)"
output="$4"
compiler="${BB10_CXX:-$project/../cloud-projects/bb10-toolchain-arm64/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi-g++}"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

version="$(node -p 'require(process.argv[1]).version' "$source_dir/package.json")"
patch="$project/ports/node-pty/$version-bb10.patch"
test -r "$patch"

cp -R "$source_dir/src" "$scratch/src"
cp "$source_dir/binding.gyp" "$scratch/binding.gyp"
(cd "$scratch" && git apply "$patch")
cp "$project/ports/node-pty/bb10-pty.h" "$scratch/src/unix/"

"$compiler" -std=c++17 -D_QNX_SOURCE -DNODE_GYP_MODULE_NAME=pty -Wno-ignored-attributes \
    -fPIC -shared -I"$node_headers" -I"$addon_headers" "$scratch/src/unix/pty.cc" -o "$output"
