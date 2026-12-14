#!/bin/bash
set -euo pipefail
d=$(mktemp -d /tmp/bbremote.XXXXXX)
trap 'rm -rf "$d"' EXIT
cp -cR .work/CodeOSS-qnx-app "$d/app"
resolver="$d/app/extensions/bbtest"
mkdir "$resolver" "$d/test" "$d/folder"
echo '{"name":"bbtest","publisher":"local","engines":{"vscode":"^1.88.1"},"version":"0.0.1","main":"./check.cjs","extensionKind":["ui"],"enabledApiProposals":["resolvers"],"activationEvents":["onResolveRemoteAuthority:bbtest"]}' >"$resolver/package.json"
echo '{"name":"bb10-remote-test","publisher":"local","engines":{"vscode":"^1.88.1"},"version":"0.0.1","extensionKind":["ui"]}' >"$d/test/package.json"
cp build/check-remote-folder.cjs "$resolver/check.cjs"
cp build/check-remote-folder.cjs "$d/test/check.cjs"
echo '// Mac fixture' >"$d/folder/example.js"
git -C "$d/folder" init -q
git -C "$d/folder" add example.js
git -C "$d/folder" -c user.name=Test -c user.email=test@localhost -c commit.gpgsign=false commit -qm Initial
.work/host-electron/Electron.app/Contents/MacOS/Electron "$d/app" --user-data-dir="$d/user" --extensions-dir="$d/extensions" --extensionDevelopmentPath="$d/test" --extensionTestsPath="$d/test/check.cjs" --skip-welcome --skip-release-notes --disable-updates --disable-workspace-trust --disable-telemetry --remote=bbtest+mac "$d/folder"
grep -q 'Saved remotely' "$d/folder/example.js"
grep -q 'M example.js' "$d/folder/result.txt"
