#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 ]]; then
    printf 'Usage: %s <Flite 2.2 source directory> <output executable>\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
source_dir="$(cd "$1" && pwd)"
output="$2"
sdk="$(cd "${BB10_TOOLCHAIN:-$project/../cloud-projects/bb10-toolchain-arm64}" && pwd)"
host=arm-unknown-nto-qnx8.0.0eabi
tool_prefix="$sdk/out14-mac/bin/$host"
voice=cmu_us_kal16

for patch_name in bb10-page-size.patch bb10-alsa-buffer.patch; do
    patch="$project/ports/flite/$patch_name"
    if ! git -C "$source_dir" apply --reverse --check "$patch" 2>/dev/null; then
        git -C "$source_dir" apply "$patch"
    fi
done

(
    cd "$source_dir"
    CC="$tool_prefix-gcc" AR="$tool_prefix-ar" RANLIB="$tool_prefix-ranlib" \
        CFLAGS='-O2 -D_QNX_SOURCE' \
        LDFLAGS="-L$sdk/sysroot/armle-v7/lib -L$sdk/sysroot/armle-v7/usr/lib" \
        ./configure --host="$host" --disable-shared --disable-sockets \
            --with-audio=alsa --with-vox="$voice"
    make -C include -j5 VOXES="$voice" OTHERLIBS=-lsocket
    make -C src -j5 VOXES="$voice" OTHERLIBS=-lsocket
    make -C lang -j5 VOXES="$voice" OTHERLIBS=-lsocket
)

mkdir -p "$(dirname "$output")"
"$tool_prefix-gcc" -std=c11 -O2 -Wall -Wextra -Werror -D_QNX_SOURCE \
    -I "$source_dir/include" -L "$source_dir/build/arm-nto-qnx8.0.0eabi/lib" \
    -L "$sdk/sysroot/armle-v7/lib" "$project/packaging/bb10-flite.c" \
    -lflite_cmu_us_kal16 -lflite_usenglish -lflite_cmulex -lflite \
    -lasound -lsocket -lm -o "$output"
