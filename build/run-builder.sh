#!/usr/bin/env bash
set -euo pipefail

project="$(cd "$(dirname "$0")/.." && pwd)"
src="$(cd "${BB10_CHROMIUM_SOURCE:-$project/.work/chromium-build/src}" && pwd)"
toolchain="${BB10_TOOLCHAIN:-$project/../cloud-projects/bb10-toolchain-arm64}"
image="${BB10_BUILDER_IMAGE:-electron-bb10-build:local}"
default_gn="$project/.work/gn-linux/gn"
if [[ "$image" == electron-bb10-build:43 ]]; then
    default_gn="$src/buildtools/linux64/gn"
fi
gn="${BB10_GN:-$default_gn}"

test -x "$gn"
test -d "$src"
test -x "$toolchain/out14/bin/arm-blackberry-qnx8eabi-g++"

esbuild="${BB10_ESBUILD:-$project/.work/esbuild-linux/esbuild}"
if [[ "$image" == electron-bb10-build:43 && -z "${BB10_ESBUILD:-}" ]]; then
    esbuild="$project/.work/esbuild-linux-x64/esbuild"
fi

set -- "$image" "$@"
if [[ "$image" != electron-bb10-build:43 ]]; then
    set -- -e "QEMU_LD_PREFIX=$src/build/linux/debian_bullseye_armhf-sysroot" "$@"
fi
sdk_string_header="$src/out/BB10/qnx-sdk-include/string.h"
if [[ -f "$sdk_string_header" ]]; then
    # Keep existing Ninja dependencies on the SDK path aware of the correction.
    set -- -v "$sdk_string_header:/sysroot/usr/include/string.h:ro" "$@"
fi
if [[ -x "$esbuild" &&
      -f "$src/third_party/devtools-frontend/src/third_party/esbuild/esbuild" ]]; then
    set -- -v "$esbuild:$src/third_party/devtools-frontend/src/third_party/esbuild/esbuild:ro" "$@"
fi

exec docker run --rm -i --platform linux/arm64 \
    -v "$project:$project" -w "$src" \
    -v "$toolchain/out14:/out:ro" -v "$toolchain/sysroot:/sysroot:ro" \
    -v "$gn:/usr/local/bin/gn:ro" \
    -e GIT_CONFIG_COUNT=2 \
    -e GIT_CONFIG_KEY_0=safe.directory -e "GIT_CONFIG_VALUE_0=$src" \
    -e GIT_CONFIG_KEY_1=safe.directory -e "GIT_CONFIG_VALUE_1=$src/*" \
    "$@"
