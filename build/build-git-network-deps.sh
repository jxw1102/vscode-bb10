#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 7 ]]; then
    printf 'Usage: %s <curl archive> <Expat archive> <nghttp2 archive> <BB10 OpenSSL build> <BB10 Kerberos install> <CA bundle> <output>\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
output_parent="$(cd "$(dirname "$7")" && pwd)"
output="$output_parent/$(basename "$7")"
kerberos="$(cd "$5" && pwd)"
case "$output:$kerberos" in
    "$project/"*:"$project/"*) ;;
    *) printf 'Keep the Kerberos install and output inside the project.\n' >&2; exit 2 ;;
esac
test ! -e "$output"

curl_sha="$(shasum -a 256 < "$1")"
expat_sha="$(shasum -a 256 < "$2")"
nghttp2_sha="$(shasum -a 256 < "$3")"
test "${curl_sha%% *}" = fc2186817a3966cc99567da5d7284bcd5ed0538d654a634f666ebeeeebe4b174
test "${expat_sha%% *}" = 61e7614b602201c28a189dafee78f5bceaee192bbde46a930752ff09cf5542fa
test "${nghttp2_sha%% *}" = c0f55121d88650e4b9227aec28cebaf664d2417ca60fe70be0f8d38829f52116

scratch="$(mktemp -d "$output_parent/.git-net-bb10.XXXXXX")"
trap 'rm -rf "$scratch"' EXIT

tar -xJf "$1" -C "$scratch"
tar -xJf "$2" -C "$scratch"
tar -xJf "$3" -C "$scratch"
mkdir -p "$scratch/openssl/include" "$scratch/openssl/lib" \
    "$scratch/build-curl" "$scratch/build-expat" "$scratch/build-nghttp2"
source_ssl_lib="$4"
if [[ -f "$4/lib/libssl.a" ]]; then
    source_ssl_lib="$4/lib"
fi
cp -RL "$4/include/openssl" "$scratch/openssl/include/"
cp "$source_ssl_lib/libssl.a" "$source_ssl_lib/libcrypto.a" "$scratch/openssl/lib/"
cat > "$scratch/krb5-config" <<'EOF'
#!/bin/sh
case "$1" in
    --libs) printf -- '-L%s/lib -lgssapi_krb5\n' "$BB10_GSS_ROOT" ;;
    --cflags) printf -- '-I%s/include\n' "$BB10_GSS_ROOT" ;;
    --version) printf '%s\n' 'Kerberos 5 release 1.22.3' ;;
    *) exit 2 ;;
esac
EOF
chmod +x "$scratch/krb5-config"

"$project/build/run-builder.sh" bash -ec '
    scratch="$1"
    krb="$2"
    jobs="$3"
    export CC=/out/bin/arm-blackberry-qnx8eabi-gcc
    export CXX=/out/bin/arm-blackberry-qnx8eabi-g++
    export AR=/out/bin/arm-blackberry-qnx8eabi-ar
    export RANLIB=/out/bin/arm-blackberry-qnx8eabi-ranlib
    export CFLAGS="-O2 -D_QNX_SOURCE"

    cd "$scratch/build-nghttp2"
    nghttp2="$scratch/nghttp2"
    "$scratch/nghttp2-1.71.0/configure" --build=aarch64-unknown-linux-gnu --host=arm-unknown-nto-qnx \
        --prefix="$nghttp2" --disable-shared --enable-static --enable-lib-only
    make -j "$jobs"
    make install

    cd "$scratch/build-curl"
    ssl="$scratch/openssl"
    env CPPFLAGS="-I$ssl/include" LDFLAGS="-L$ssl/lib -Wl,-rpath-link,$krb/lib" LIBS=-lsocket \
        BB10_GSS_ROOT="$krb" KRB5CONFIG="$scratch/krb5-config" PKG_CONFIG_LIBDIR="$PWD" \
        "$scratch/curl-8.24.0/configure" --build=aarch64-unknown-linux-gnu --host=arm-unknown-nto-qnx \
        --prefix=/usr --disable-shared --enable-static --with-openssl="$ssl" \
        --with-gssapi="$krb" --without-ca-bundle --without-ca-path \
        --with-zlib --without-libpsl --without-libidn2 --without-brotli --without-zstd \
        --with-nghttp2="$nghttp2" --without-libssh2 --without-libssh --without-wolfssh \
        --disable-ldap --disable-ldaps --disable-manual --disable-docs
    make -j "$jobs" -C lib
    make -j "$jobs" -C src curl
    make -C src install-binPROGRAMS DESTDIR="$scratch/install"
    make -C lib install DESTDIR="$scratch/install"
    make -C include install DESTDIR="$scratch/install"
    make install-binSCRIPTS DESTDIR="$scratch/install"
    "$scratch/install/usr/bin/curl-config" --features | grep -Fx HTTP2

    cd "$scratch/build-expat"
    "$scratch/expat-2.11.0/configure" --build=aarch64-unknown-linux-gnu --host=arm-unknown-nto-qnx \
        --prefix=/usr --disable-shared --enable-static --with-dev-urandom \
        --without-xmlwf --without-examples --without-tests --without-docbook
    make -j "$jobs"
    make install DESTDIR="$scratch/install"
' bash "$scratch" "$kerberos" "${BB10_GIT_JOBS:-4}"

stage="$scratch/install/usr"
cp "$scratch/openssl/lib/libssl.a" "$scratch/openssl/lib/libcrypto.a" "$stage/lib/"
cp "$scratch/nghttp2/lib/libnghttp2.a" "$stage/lib/"
mkdir -p "$stage/share/git-core" "$stage/share/licenses/git-network"
cp "$6" "$stage/share/git-core/cacert.pem"
cp "$scratch/curl-8.24.0/COPYING" "$stage/share/licenses/git-network/curl.txt"
cp "$scratch/expat-2.11.0/COPYING" "$stage/share/licenses/git-network/expat.txt"
cp "$scratch/nghttp2-1.71.0/COPYING" "$stage/share/licenses/git-network/nghttp2.txt"
cp "$4/LICENSE.txt" "$stage/share/licenses/git-network/openssl.txt"
mv "$stage" "$output"
printf '%s\n' "$output"
