#!/usr/bin/env bash
set -euo pipefail

code_oss_only=false
runtime_only=false
if [[ ${1:-} == --code-oss-only ]]; then
    code_oss_only=true
    shift
elif [[ ${1:-} == --runtime-only ]]; then
    runtime_only=true
    shift
fi
if [[ $# != 0 ]]; then
    printf 'Usage: %s [--code-oss-only|--runtime-only]\n' "$0" >&2
    exit 2
fi

project="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project"

build_dir=${BB10_ELECTRON28_RUNTIME:-.work/chromium-build/src/out/BB10}
toolchain="${BB10_TOOLCHAIN:-../cloud-projects/bb10-toolchain-arm64}"
cross_bin="$toolchain/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi"
code_app=out/code-oss-1.88.1-bb10-app
runtime_lib="$toolchain/out14/arm-unknown-nto-qnx8.0.0eabi/lib"
credits="$build_dir/gen/components/resources/about_credits.html"
if ! test -x "$build_dir/electron" || ! test -s "$build_dir/resources/default_app.asar"; then
    printf 'The Electron 28 desktop executable and default application must be built first.\n' >&2
    exit 1
fi
# A stale SDK overlay gave Blink different NodeRareData layouts in node.cc
# and element.cc. Never repackage the previous link during an SDK rebuild.
if [[ -z "${BB10_ELECTRON28_RUNTIME:-}" ]]; then
    math_header="$build_dir/qnx-sdk-include/math.h"
    if ! grep -Fxq '#pragma pack(push, 8)' "$math_header" ||
       ! grep -Fxq '#pragma pack(pop)' "$math_header" ||
       [[ "$math_header" -nt "$build_dir/electron" ]]; then
        echo 'Refresh the QNX SDK headers and rebuild Electron 28 before packaging.' >&2
        exit 1
    fi
fi
if ! test -s "$credits" || rg -Fq 'This is sample credits page.' "$credits"; then
    printf 'Build the Chromium credits for Electron 28 before packaging.\n' >&2
    exit 1
fi
grep -Fxq '#define ELECTRON_VERSION_STRING "28.2.0"' "$build_dir/gen/electron/electron_version.h"
if ! "$runtime_only"; then
    python3 build/check-node-addon-exports.py "$cross_bin-readelf" "$build_dir/electron" "$code_app"
fi

scratch="$(mktemp -d out/.electron28-package.XXXXXX)"
trap 'rm -rf "$scratch"' EXIT
if [[ -n "${BB10_ELECTRON28_RUNTIME:-}" ]]; then
    cp "$build_dir/runtime-deps.txt" "$scratch/runtime-deps.txt"
else
    build/run-builder.sh gn desc out/BB10 //electron:electron_app runtime_deps > "$scratch/runtime-deps.txt"
fi

libraries=(
    --library "$runtime_lib/libstdc++.so.6"
    --library "$runtime_lib/libatomic.so.3"
    --library "$toolchain/sysroot/armle-v7/lib/libgcc_s.so.1"
    --library "$toolchain/sysroot/armle-v7/lib/libasound.so.2"
)

stage_runtime() {
    local stage="$1"
    shift
    python3 build/stage-electron.py "$build_dir" "$scratch/runtime-deps.txt" "$scratch/launcher" \
        "$stage" "${libraries[@]}" --file-picker out/bb10-file-picker \
        --speech-helper out/bb10-flite "$@"
    python3 build/set-qnx-stack.py "$stage/runtime/electron"
    cp LICENSE "$stage/runtime/LICENSE.bb10"
    cp .work/chromium-build/src/electron/LICENSE "$stage/runtime/LICENSE"
    cp "$credits" "$stage/runtime/LICENSES.chromium.html"
    cp .work/flite-2.2/COPYING "$stage/runtime/LICENSE.flite"
}

if "$runtime_only"; then
    "$cross_bin-gcc" -std=c11 -D_QNX_SOURCE -DBB10_ELECTRON28_RUNTIME \
        -Wall -Wextra -Werror -O2 packaging/electron-launcher.c -o "$scratch/launcher"
    kit=electron-28.2.0-bb10-armv7
    mkdir "$scratch/$kit"
    stage_runtime "$scratch/$kit/native"
    cp build/package-bb10.py "$scratch/$kit/"
    cp packaging/Electron28-runtime.md "$scratch/$kit/README.md"
    COPYFILE_DISABLE=1 tar -czf "$scratch/$kit.tar.gz" -C "$scratch" "$kit"
    mv "$scratch/$kit.tar.gz" out/
    shasum -a 256 "out/$kit.tar.gz" >"out/$kit.tar.gz.sha256"
    exit 0
fi

package_app() {
    local filename="$1" id="$2" name="$3" version="$4" build_id="$5" author="$6" description="$7"
    shift 7
    local stage="$scratch/${filename%.bar}"
    stage_runtime "$stage" "$@"
    if [[ "$filename" == Code.bar ]]; then
        for size in 720 1440; do
            sips -z "$size" "$size" packaging/Code-splash.png --out "$stage/splash-${size}x${size}.png" >/dev/null
        done
        python3 build/bb10_remote_ssh.py "$stage/runtime/resources/app"
        cp -R ports/code-oss-1.88.1/ssh-agents "$stage/runtime/resources/app/extensions/cyberberry.ssh-agents"
        python3 build/bb10_preview.py "$stage/runtime/resources/app"
        python3 build/bb10_performance.py "$stage/runtime/resources/app"
        python3 build/bb10_window.py "$stage/runtime/resources/app"
        python3 build/bb10_help.py "$stage/runtime/resources/app" "$build_id"
    fi
    local metadata=(--description "$description")
    if [[ "$filename" == Code.bar && ${#description} -gt 255 ]]; then
        metadata+=(--manifest-description "${description/Git repositories/Git repos}")
    fi
    python3 build/package-bb10.py "$stage" "$scratch/$filename" \
        --id "$id" --name "$name" --version "$version" --build-id "$build_id" --author "$author" "${metadata[@]}" \
        --permission access_shared --permission access_internet --permission record_audio \
        --permission post_notification
    if [[ "$filename" == Code.bar ]]; then
        python3 build/deploy-passport.py "$scratch/$filename" --check
        python3 build/check-code-bar.py "$scratch/$filename" "$build_id" --icon "$scratch/code-icon.png"
        python3 build/check-remote-bar.py "$scratch/$filename"
    fi
    mv "$scratch/$filename" "out/$filename"
    shasum -a 256 "out/$filename" >"out/$filename.sha256"
}

code_id=org.codeoss.bb10.legacy
test -x out/git-bb10-http2/bin/curl
test -s out/git-bb10-http2/share/git-core/cacert.pem
launcher_flags=(-DBB10_CODE_OSS_188_DEVELOPMENT)
# Older testing runtimes spend excessive time in TurboFan debug checks.
if ! grep -Eq '^dcheck_always_on[[:space:]]*=[[:space:]]*false([[:space:]]|$)' "$build_dir/args.gn"; then
    launcher_flags+=(-DBB10_BASELINE_JIT_ONLY)
fi
build/build-process-list.sh "$scratch/bb10-process-list"
"$cross_bin-gcc" -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2 \
    "${launcher_flags[@]}" packaging/electron-launcher.c -o "$scratch/launcher"
"$cross_bin-gcc" -std=c11 -D_QNX_SOURCE \
    -Wall -Wextra -Werror -O2 packaging/bb10-node.c -o "$scratch/node"
sips -z 86 86 packaging/Code.png --out "$scratch/code-icon.png" >/dev/null
package_app Code.bar "$code_id" 'Code' 1.88.1 78 'CyberBerry' \
    "$(cat packaging/Code-description.txt)" \
    --uri-scheme code-oss --uri-target "$code_id.uri" \
    --app "$code_app" --icon "$scratch/code-icon.png" --tools out/git-bb10-http2 \
    --kerberos out/krb5-bb10-app-runtime --spawn-helper out/bb10-spawn-helper \
    --process-list "$scratch/bb10-process-list" --node-cli "$scratch/node"

if ! "$code_oss_only"; then
    "$cross_bin-gcc" -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2 packaging/electron-launcher.c -o "$scratch/launcher"
    electron_id=org.codeoss.bb10.electron28
    package_app Electron28BB10.bar "$electron_id" 'Electron 28' 28.2.0 1 'CyberBerry' '' \
        --uri-scheme electron-bb10 --uri-target "$electron_id.uri"
fi
