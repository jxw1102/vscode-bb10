#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
shasum -a 256 -c out/Obsidian.bar.sha256
home=$(mktemp -d)
trap 'rm -rf "$home"' EXIT
mkdir -p "$home/shared/documents"
unzip -q out/Obsidian.bar native/launcher native/runtime/electron 'native/runtime/resources/app/*' 'META-INF/MANIFEST.MF' -d "$home"
app="$home/native/runtime/resources/app"
LC_ALL=C grep -aq 'BB10_CODE_NATIVE_PANEL' "$home/native/launcher"
LC_ALL=C grep -aq 'BB10_CODE_NATIVE_PANEL' "$home/native/runtime/electron"
LC_ALL=C grep -aq 'BB10_CODE_PANEL_2X' "$home/native/runtime/electron"
grep -q 'Package-Architecture: armle-v7' "$home/META-INF/MANIFEST.MF"
grep -Fxq 'Entry-Point-Orientation: portrait' "$home/META-INF/MANIFEST.MF"
grep -Eq '^Entry-Point-User-Actions: .*access_internet' "$home/META-INF/MANIFEST.MF"
for size in 720 1440; do
    grep -Fq "{${size}x${size}}native/splash-${size}x${size}.png" "$home/META-INF/MANIFEST.MF"
done
test -z "$(find "$app" -name '*.node')"
LC_ALL=C grep -aq 'QNX:surface activation ack' "$home/native/runtime/electron"
LC_ALL=C grep -aq 'QNX:partial copy' "$home/native/runtime/electron"
node build/check-frame-recovery.cjs
node build/check-obsidian-recovery.cjs "$app/bb10-preload.cjs"
node build/check-obsidian-keyboard.cjs "$app/keyboard-status.cjs"
# Exercise the packaged bridge on desktop Electron with synthetic input.
printf "\nrequire('./bb10-controls.cjs')(require('electron').app);\n" >> "$app/main.js"
cp build/check-obsidian.cjs "$app/"
printf "\nrequire('./check-obsidian.cjs');\n" >> "$app/main.js"
for phase in write reopen light system picker; do
    if [[ $phase == light || $phase == system ]]; then
        theme=moonstone
        if [[ $phase == system ]]; then theme=system; fi
        printf '{"theme":"%s"}\n' "$theme" > "$home/shared/documents/Obsidian/.obsidian/appearance.json"
    fi
    if [[ $phase == picker ]]; then
        mv "$home/data" "$home/previous-profile"
        cp "$home/shared/documents/Obsidian/Passport.md" "$home/before.md"
    fi
    HOME="$home" PHASE="$phase" .work/host-electron/Electron.app/Contents/MacOS/Electron "$app" --no-sandbox --in-process-gpu
    if [[ $phase == light || $phase == system ]]; then
        python3 - "$home/shared/documents/Obsidian/.obsidian/appearance.json" "$theme" <<'PYTHON'
import json, sys
from pathlib import Path
assert json.loads(Path(sys.argv[1]).read_text())['theme'] == sys.argv[2]
PYTHON
    fi
    grep -Fxq '[[BlackBerry]]' "$home/shared/documents/Obsidian/Passport.md"
done
cmp "$home/before.md" "$home/shared/documents/Obsidian/Passport.md"
