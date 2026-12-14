#!/bin/bash
# Apply Code 1.88.1 changes together so a failed hunk leaves the checkout alone.
set -euo pipefail
project="$(cd "$(dirname "$0")/.." && pwd)"
source_dir="${1:-$project/.work/code-oss-1.88.1}"
cd "$source_dir"
if [[ "$(git rev-parse HEAD)" != e170252f762678dec6ca2cc69aba1570769a5d39 ]]; then
    echo 'Expected the upstream Code - OSS 1.88.1 checkout' >&2
    exit 1
fi
patches=()
for patch in "$project"/patches/code-oss/1.88.1-bb10-*.patch; do
    [[ "$patch" == *-ipc-paths.patch ]] || patches+=("$patch")
done
# The platform patch introduces QNX socket handling before the path changes.
patches+=("$project/patches/code-oss/1.88.1-bb10-ipc-paths.patch")
git apply "${patches[@]}"
