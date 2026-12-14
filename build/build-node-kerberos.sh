#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 5 ]]; then
    printf 'Usage: %s <kerberos source> <Node headers> <node-addon-api headers> <BB10 MIT Kerberos install> <output.node>\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
source_dir="$(cd "$1" && pwd)"
krb="$(cd "$4" && pwd)"
compiler="${BB10_CXX:-$project/../cloud-projects/bb10-toolchain-arm64/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi-g++}"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

version="$(node -p 'require(process.argv[1]).version' "$source_dir/package.json")"
case "$version" in
    2.0.1|2.1.1) patch="$project/ports/kerberos/node-2.1.1-bb10.patch" ;;
    *) printf 'Unsupported Kerberos addon version %s\n' "$version" >&2; exit 2 ;;
esac
cp -R "$source_dir/src" "$scratch/src"
(cd "$scratch" && git apply "$patch")
src="$scratch/src"

"$compiler" -std=c++17 -D_QNX_SOURCE -DNODE_GYP_MODULE_NAME=kerberos \
    -O2 -fPIC -shared -I"$2" -I"$3" -I"$krb/include" \
    "$src/kerberos.cc" "$src/unix/base64.cc" "$src/unix/kerberos_gss.cc" "$src/unix/kerberos_unix.cc" \
    -Wl,--target2=got-rel "-Wl,-rpath-link,$krb/lib" -L"$krb/lib" \
    -lgssapi_krb5 -lkrb5 -lcom_err -lsocket -o "$5"
