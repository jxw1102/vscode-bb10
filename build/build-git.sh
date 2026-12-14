#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 && $# != 4 ]]; then
    printf 'Usage: %s <Git source checkout> <tool staging directory> [<network dependencies> <Kerberos install>]\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
source_dir="$(cd "$1" && pwd)"
output_parent="$(cd "$(dirname "$2")" && pwd)"
output="$output_parent/$(basename "$2")"
case "$source_dir:$output" in
    "$project/"*:"$project/"*) ;;
    *) printf 'Use paths inside the mounted project directory.\n' >&2; exit 2 ;;
esac
test ! -e "$output"
test "$(git -C "$source_dir" describe --tags --exact-match)" = v2.56.1

patch="$project/ports/git/bb10.patch"
if ! git -C "$source_dir" apply --reverse --check "$patch"; then
    git -C "$source_dir" apply "$patch"
fi

network_args=(NO_CURL=1 NO_EXPAT=1)
if [[ $# == 4 ]]; then
    network="$(cd "$3" && pwd)"
    kerberos="$(cd "$4" && pwd)"
    case "$network:$kerberos" in
        "$project/"*:"$project/"*) ;;
        *) printf 'Use dependency paths inside the mounted project directory.\n' >&2; exit 2 ;;
    esac
    patch="$project/ports/git/bb10-http-ca.patch"
    if ! git -C "$source_dir" apply --reverse --check "$patch"; then
        git -C "$source_dir" apply "$patch"
    fi
    http2_archive=""
    if [[ -f "$network/lib/libnghttp2.a" ]]; then
        http2_archive=" $network/lib/libnghttp2.a"
    fi
    network_args=(
        NO_CURL= NO_EXPAT= EXPAT_NEEDS_XMLPARSE_H=
        "CURL_CONFIG=$network/bin/curl-config"
        "CURL_CFLAGS=-I$network/include"
        "CURL_LDFLAGS=$network/lib/libcurl.a$http2_archive $network/lib/libssl.a $network/lib/libcrypto.a -L$kerberos/lib -Wl,-rpath-link,$kerberos/lib -lgssapi_krb5"
        "EXPATDIR=$network" "EXPAT_LIBEXPAT=$network/lib/libexpat.a -lm"
    )
fi

stage="$(mktemp -d "$output_parent/.git-bb10.XXXXXX")"
trap 'rm -rf "$stage"' EXIT

"$project/build/run-builder.sh" make -C "$source_dir" -j "${BB10_GIT_JOBS:-6}" install \
    uname_S=QNX uname_M=armv7l prefix=/git-bb10 DESTDIR="$stage" \
    CC=/out/bin/arm-blackberry-qnx8eabi-gcc AR=/out/bin/arm-blackberry-qnx8eabi-ar \
    NO_RUST=1 NO_OPENSSL=1 NO_GETTEXT=1 NO_TCLTK=1 NO_PERL=1 NO_PYTHON=1 \
    "${network_args[@]}" \
    RUNTIME_PREFIX=1 PROCFS_EXECUTABLE_PATH=/proc/self/exefile \
    NO_PTHREADS= PTHREAD_LIBS= NO_ICONV= NEEDS_LIBICONV=1 NO_REGEX=1 \
    CFLAGS='-O2 -D_QNX_SOURCE -D_FILE_OFFSET_BITS=64 -pthread'

toolchain="${BB10_TOOLCHAIN:-$project/../cloud-projects/bb10-toolchain-arm64}"
"$toolchain/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi-gcc" \
    -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2 "$project/ports/git/dispatch.c" -o "$stage/git-dispatch"
python3 "$project/ports/git/compact-install.py" "$stage/git-bb10" "$stage/git-dispatch"
mkdir -p "$stage/git-bb10/share/licenses/git"
cp "$source_dir/COPYING" "$stage/git-bb10/share/licenses/git/"
if [[ $# == 4 ]]; then
    mkdir -p "$stage/git-bb10/share/git-core"
    cp "$network/bin/curl" "$stage/git-bb10/bin/curl"
    cp "$network/share/git-core/cacert.pem" "$stage/git-bb10/share/git-core/"
    cp -R "$network/share/licenses/git-network" "$stage/git-bb10/share/licenses/"
fi
mv "$stage/git-bb10" "$output"
printf '%s\n' "$output"
