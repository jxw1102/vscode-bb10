#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 ]]; then
    printf 'Usage: %s <ripgrep source checkout> <output executable>\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
source_dir="$(cd "$1" && pwd)"
output="$2"
root="$project/.work"
port="$root/qnx65-armv7-toolchain/rust"
rust_port_revision=baa45224f18ae6b13c2e9c77c6663bb8181eb6a1
target=armv7-unknown-nto-qnx650
target_dir="$root/ripgrep-bb10"
toolchain="${BB10_TOOLCHAIN:-$project/../cloud-projects/bb10-toolchain-arm64}"
cross="$toolchain/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi"
export CARGO_HOME="$root/cargo"
export RUSTUP_HOME="$root/rustup"
export RUSTUP_TOOLCHAIN=nightly-2026-07-21
export PATH="$CARGO_HOME/bin:$PATH"

test "$(git -C "$port" rev-parse HEAD)" = "$rust_port_revision"
test -x "$cross-gcc"
test -x "$CARGO_HOME/bin/cargo"

cargo update --manifest-path "$source_dir/Cargo.toml" -p libc --precise 0.2.185
cargo fetch --manifest-path "$source_dir/Cargo.toml"

# The reference port adjusts the project-local Rust standard library.
bash "$port/port/apply_std_port.sh"
libc_cache="$(find "$CARGO_HOME/registry/src" -maxdepth 2 -type d -name 'libc-0.2.185')"
rust_library="$(rustc --print sysroot)/lib/rustlib/src/rust/library"
python3 "$project/ports/ripgrep/bb10-libc.py" "$port" "$libc_cache" "$rust_library/vendor/libc-0.2.185" \
    --metadata "$rust_library/std/src/os/nto/fs.rs"

mkdir -p "$target_dir"
cp "$port/$target.json" "$target_dir/$target.json"
export BB10_RG_CC="$cross-gcc"
export BB10_RG_SYSROOT="$toolchain/sysroot"
export BB10_RG_LINK_OBJECTS="$target_dir"
"$BB10_RG_CC" -O2 -c "$port/shim/unwind_shim.c" -o "$target_dir/unwind.o"
"$BB10_RG_CC" -O2 -D_QNX_SOURCE -c "$project/ports/ripgrep/enclosing-function.c" -o "$target_dir/enclosing.o"

export CC_armv7_unknown_nto_qnx650="$BB10_RG_CC"
export AR_armv7_unknown_nto_qnx650="$cross-ar"
export CRATE_CC_NO_DEFAULTS=1
export CFLAGS_armv7_unknown_nto_qnx650="-O3 -fPIC -D_QNX_SOURCE -D_FILE_OFFSET_BITS=64 -march=armv7-a -mfloat-abi=softfp"
export PCRE2_SYS_STATIC=1
export CARGO_TARGET_ARMV7_UNKNOWN_NTO_QNX650_LINKER="$project/ports/ripgrep/cc-linker.sh"
# Cargo normally assumes its registry sources are immutable.
port_hash="$(shasum -a 256 "$project/ports/ripgrep/bb10-libc.py" | cut -d ' ' -f 1)"
export CARGO_ENCODED_RUSTFLAGS=$'--cfg\x1f'"bb10_libc_port=\"$port_hash\""

cargo build --manifest-path "$source_dir/Cargo.toml" --target-dir "$target_dir" \
    -Z build-std=std,panic_abort -Z build-std-features= -Z json-target-spec \
    --target "$target_dir/$target.json" --release --features pcre2 --bin rg

"$cross-strip" --strip-debug -o "$output" "$target_dir/$target/release/rg"
