#!/bin/bash
set -eu
d=$(mktemp -d /tmp/bbssh.XXXXXX)
trap 'rm -rf "$d"' EXIT
cp -cR .work/CodeOSS-qnx-app "$d/app"
unzip -q "${1:-out/Code.bar}" 'native/runtime/resources/app/extensions/jeanp413.open-remote-ssh/*' -d "$d"
mv "$d/native/runtime/resources/app/extensions/jeanp413.open-remote-ssh" "$d/app/extensions/"
cp build/check-remote-menu.cjs "$d/app/menu.cjs"
node -e 'const fs=require("fs"), file=process.argv[1], pkg=require(file); pkg.main="./menu.cjs"; fs.writeFileSync(file, JSON.stringify(pkg))' "$d/app/package.json"
mkdir "$d/test" "$d/folder"
echo '{"name":"bb10-remote-test","publisher":"local","engines":{"vscode":"^1.88.1"},"version":"0.0.1"}' >"$d/test/package.json"
cp build/check-remote-workbench.cjs "$d/test/check.cjs"
# Carry over the saved settings and SSH config without reopening unrelated editor windows.
mkdir -p "$d/user-reopen/User"
for phase in add reopen; do
  if [ "$phase" = reopen ]; then
    cp "$d/user-add/User/settings.json" "$d/user-reopen/User/settings.json"
  fi
  BB10_SSH_TEST_PHASE="$phase" .work/host-electron/Electron.app/Contents/MacOS/Electron "$d/app" --user-data-dir="$d/user-$phase" --extensions-dir="$d/extensions" --extensionDevelopmentPath="$d/test" --extensionTestsPath="$d/test/check.cjs" --skip-welcome --skip-release-notes --disable-updates --disable-workspace-trust --disable-telemetry "$d/folder"
done
test -f "$d/verified-picker"
