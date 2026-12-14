#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
    printf 'Usage: %s <output executable>\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
toolchain="${BB10_TOOLCHAIN:-$project/../cloud-projects/bb10-toolchain-arm64}"
arm="$toolchain/sysroot/armle-v7"
qt="$arm/usr/lib/qt4/lib"
compiler="$toolchain/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi-g++"

mkdir -p "$(dirname "$1")"
"$compiler" -std=c++17 -D_QNX_SOURCE -Wall -Wextra -Werror -O2 \
    -fno-exceptions -fno-rtti -isystem "$toolchain/sysroot/usr/include/qt4" \
    -L "$qt" -L "$arm/lib" -L "$arm/usr/lib" \
    -Wl,-rpath-link,"$qt:$arm/lib:$arm/usr/lib" \
    -Wl,-rpath,/usr/lib/qt4/lib -nodefaultlibs \
    "$project/packaging/bb10-file-picker.cc" \
    -lQtGui -lQtCore -lbps -l:libcpp.so.4 -lc -l:libgcc_s.so.1 -o "$1"
