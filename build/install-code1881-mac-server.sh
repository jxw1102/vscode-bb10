#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
commit=e170252f762678dec6ca2cc69aba1570769a5d39
server=.work/vscode-reh-darwin-arm64
dest="$HOME/.vscode-server-oss/bin/$commit"
if [[ $(uname -sm) != 'Darwin arm64' ]]; then
    echo 'Requires an Apple silicon Mac' >&2
    exit 1
fi
expected=$(printf '1.88.1\n%s\narm64' "$commit")
[[ "$("$server/bin/code-server-oss" --version)" == "$expected" ]]
mkdir -p "$(dirname "$dest")"
if [[ ! -e "$dest" ]]; then
    tmp=$(mktemp -d "$HOME/.vscode-server-oss/bin/.stage.XXXXXX")
    trap 'rm -rf "$tmp"' EXIT
    cp -R "$server/." "$tmp/"
    [[ ! -e "$dest" ]]
    mv "$tmp" "$dest"
    trap - EXIT
fi
[[ "$("$dest/bin/code-server-oss" --version)" == "$expected" ]]
python3 build/bb10_performance.py --git-only "$dest"
echo "Verified $dest"
