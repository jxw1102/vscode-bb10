#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 4 ]]; then
    printf 'Usage: %s <@parcel/watcher source> <Node headers> <node-addon-api headers> <output.node>\n' "$0" >&2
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
port="$project/ports/parcel-watcher"
patch="$port/$version-bb10.patch"
test -r "$patch"

cp -R "$source_dir/src" "$scratch/src"
(cd "$scratch" && git apply "$patch")

src="$scratch/src"
uv_headers="$node_headers"
if [[ ! -f "$uv_headers/uv.h" ]]; then
    uv_headers="$(cd "$node_headers/../deps/uv/include" && pwd)"
fi

sources=(
    "$src/binding.cc"
    "$src/Watcher.cc"
    "$src/Backend.cc"
    "$src/DirTree.cc"
    "$src/Glob.cc"
    "$src/linux/InotifyBackend.cc"
    "$src/shared/BruteForceBackend.cc"
    "$src/unix/legacy.cc"
    "$src/watchman/BSER.cc"
    "$src/watchman/WatchmanBackend.cc"
)
if [[ -f "$src/Debounce.cc" ]]; then
    sources+=("$src/Debounce.cc")
fi

"$compiler" -std=c++17 -D_QNX_SOURCE -DNAPI_DISABLE_CPP_EXCEPTIONS -D_FILE_OFFSET_BITS=64 \
    -DINOTIFY -DBRUTE_FORCE -DWATCHMAN -DNODE_GYP_MODULE_NAME=watcher -Wno-ignored-attributes \
    -O2 -fPIC -shared -I"$node_headers" -I"$uv_headers" -I"$addon_headers" -I"$port" \
    "${sources[@]}" -Wl,--target2=got-rel -lsocket -o "$output"
