#!/usr/bin/env bash
set -euo pipefail

args=()
for arg in "$@"; do
    case "$arg" in
        -lgcc_s) args+=("-l:libgcc_s.so.1");;
        *) args+=("$arg");;
    esac
done

exec "$BB10_RG_CC" -L"$BB10_RG_SYSROOT/armle-v7/lib" -L"$BB10_RG_SYSROOT/armle-v7/usr/lib" \
    "${args[@]}" "$BB10_RG_LINK_OBJECTS/unwind.o" "$BB10_RG_LINK_OBJECTS/enclosing.o"
