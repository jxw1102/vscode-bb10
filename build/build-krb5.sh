#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 3 ]]; then
    printf 'Usage: %s <krb5-1.22.3.tar.gz> <BB10 OpenSSL build> <output directory>\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
output_parent="$(cd "$(dirname "$3")" && pwd)"
output="$output_parent/$(basename "$3")"
case "$output" in
    "$project/"*) ;;
    *) printf 'Use an output directory inside the project.\n' >&2; exit 2 ;;
esac
test ! -e "$output"

checksum=fe90af8441ad9fa9b064b8e53077cefb782a96f8a68276b031dc54af1789ff0b
actual="$(shasum -a 256 < "$1")"
if [[ "${actual%% *}" != "$checksum" ]]; then
    printf 'Expected the MIT Kerberos 1.22.3 release archive.\n' >&2
    exit 1
fi

scratch="$(mktemp -d "$output_parent/.krb5-bb10.XXXXXX")"
trap 'rm -rf "$scratch"' EXIT

tar -xzf "$1" -C "$scratch"
source_dir="$scratch/krb5-1.22.3"
(cd "$source_dir" && git apply "$project/ports/kerberos/1.22.3-bb10.patch")
mkdir -p "$scratch/build" "$scratch/openssl/include" "$scratch/openssl/lib" "$scratch/stage"
cp -RL "$2/include/openssl" "$scratch/openssl/include/"
cp "$2/libcrypto.a" "$2/libssl.a" "$scratch/openssl/lib/"

"$project/build/run-builder.sh" bash -ec '
    scratch="$1"
    cd "$scratch/build"
    env CC=/out/bin/arm-blackberry-qnx8eabi-gcc \
        CXX=/out/bin/arm-blackberry-qnx8eabi-g++ \
        AR=/out/bin/arm-blackberry-qnx8eabi-ar \
        RANLIB=/out/bin/arm-blackberry-qnx8eabi-ranlib \
        CFLAGS="-O2 -D_QNX_SOURCE" CPPFLAGS="-I$scratch/openssl/include" \
        LDFLAGS="-L$scratch/openssl/lib" LIBS=-lsocket \
        DEFCCNAME="FILE:%{TEMP}/krb5cc_%{uid}" \
        krb5_cv_attr_constructor_destructor=yes,yes ac_cv_printf_positional=yes \
        "$scratch/krb5-1.22.3/src/configure" \
        --build=aarch64-unknown-linux-gnu --host=arm-unknown-nto-qnx \
        --prefix=/usr --sysconfdir=/etc --disable-rpath --without-krb5-config \
        --without-keyutils --with-tls-impl=openssl --enable-pkinit --with-spake-openssl
    make -j "$2" -C util
    make -j "$2" -C include
    components="util/et util/support lib/crypto lib/krb5 lib/gssapi
        plugins/preauth/pkinit plugins/tls/k5tls
        clients/kinit clients/klist clients/kdestroy clients/kpasswd clients/kswitch clients/kvno"
    for component in $components; do
        make -j "$2" -C "$component" KINIT_KDB_OBJ= KINIT_KDB_DEPS= KINIT_KDB_LIBS=
    done
    make install-mkdirs install-headers-mkdirs DESTDIR="$scratch/stage"
    make -C include install-headers DESTDIR="$scratch/stage"
    for component in $components; do
        make -C "$component" install install-headers DESTDIR="$scratch/stage"
    done
' bash "$scratch" "${BB10_KRB5_JOBS:-4}"

mkdir -p "$scratch/stage/usr/share/licenses/krb5"
cp "$source_dir/NOTICE" "$scratch/stage/usr/share/licenses/krb5/"
cp "$2/LICENSE.txt" "$scratch/stage/usr/share/licenses/krb5/OPENSSL-LICENSE.txt"
mv "$scratch/stage/usr" "$output"
printf '%s\n' "$output"
