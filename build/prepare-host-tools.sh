#!/usr/bin/env bash
set -euo pipefail

project="$(cd "$(dirname "$0")/.." && pwd)"
src="$project/.work/chromium-build/src"
cd "$src"

fetch_archive() (
    local bucket="$1"
    local checksum_file="$2"
    local hash archive
    hash="$(cat "$checksum_file")"
    archive="$(mktemp)"
    trap 'rm -f "$archive"' EXIT

    curl -fsSL --retry 2 "https://storage.googleapis.com/$bucket/$hash" -o "$archive"
    printf '%s  %s\n' "$hash" "$archive" | shasum -a 1 -c -
    tar -xf "$archive" -C "$(dirname "$checksum_file")"
)

if [[ ! -x third_party/node/linux/node-linux-arm64/bin/node ]]; then
    (
        version=v16.13.0
        filename="node-$version-linux-arm64.tar.xz"
        url="https://nodejs.org/dist/$version"
        scratch="$(mktemp -d)"
        trap 'rm -rf "$scratch"' EXIT

        curl -fsSL --retry 2 "$url/$filename" -o "$scratch/$filename"
        curl -fsSL --retry 2 "$url/SHASUMS256.txt" -o "$scratch/SHASUMS256.txt"
        (cd "$scratch" && awk -v file="$filename" '$2 == file' SHASUMS256.txt | shasum -a 256 -c -)
        destination=third_party/node/linux/node-linux-arm64
        mkdir -p "$destination"
        tar -xf "$scratch/$filename" --strip-components=1 -C "$destination"
    )
fi
if [[ ! -d third_party/node/node_modules/typescript ]]; then
    fetch_archive chromium-nodejs third_party/node/node_modules.tar.gz.sha1
fi
if [[ ! -x "$project/.work/esbuild-linux/esbuild" ]]; then
    printf 'infra/3pp/tools/esbuild/linux-arm64 version:2@0.14.13.chromium.2\n' |
        "$project/.work/depot_tools/cipd" ensure -root "$project/.work/esbuild-linux" -ensure-file -
fi

"$project/build/run-builder.sh" bash -ec '
    python3 build/util/lastchange.py --filter ".*" -o build/util/LASTCHANGE
    python3 build/util/lastchange.py --filter ".*" -m GPU_LISTS_VERSION --revision-id-only --header gpu/config/gpu_lists_version.h
    python3 build/util/lastchange.py -m SKIA_COMMIT_HASH -s third_party/skia --header skia/ext/skia_commit_hash.h
    python3 build/util/lastchange.py -s third_party/dawn --revision gpu/webgpu/DAWN_VERSION
'
