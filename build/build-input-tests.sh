#!/usr/bin/env bash
# Build the same deterministic input traces for a Passport without opening a window.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p out/input-tests
build/run-builder.sh bash -ec '
  for name in pad-pointer wheel-batch scroll-editor; do
    /out/bin/arm-blackberry-qnx8eabi-g++ -std=c++17 -O2 -UNDEBUG \
      -fno-exceptions -fno-rtti -I. -Wl,--gc-sections \
      "../../../build/check-$name.cc" -o "../../../out/input-tests/$name.arm"
  done
'
