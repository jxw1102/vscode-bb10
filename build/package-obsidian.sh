#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
runtime=${BB10_OBSIDIAN_RUNTIME:-"$root/out/electron-28.2.0-bb10-armv7.tar.gz"}
runtime=$(python3 -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).resolve())' "$runtime")
test -f "$runtime" || { echo "Run build/package-electron28.sh --runtime-only first" >&2; exit 1; }
mkdir -p .work/obsidian
cd .work/obsidian
if [[ ! -f upstream.tar.gz ]]; then
    curl -fL --retry 3 -o upstream.tar.gz.part \
        https://github.com/obsidianmd/obsidian-releases/releases/download/v1.5.12/obsidian-1.5.12.tar.gz
    mv upstream.tar.gz.part upstream.tar.gz
fi
echo '5102e58cfede6442d3b87c17f8eca55d8f96cb660ad591095f52107c8bc12def  upstream.tar.gz' | shasum -a 256 -c -
npm install --prefix "$PWD" --ignore-scripts --no-audit --no-fund --no-save @electron/asar@3.2.10
asar="$PWD/node_modules/.bin/asar"
stage=$(mktemp -d "$PWD/stage.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
tar -xzf upstream.tar.gz -C "$stage" obsidian-1.5.12/resources
tar -xzf "$runtime" -C "$stage"
cd "$stage/electron-28.2.0-bb10-armv7"
if ! LC_ALL=C grep -aq 'QNX:keyboard retry' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'BB10_CODE_NATIVE_PANEL' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'BB10_CODE_PANEL_2X' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'BB10_OBSIDIAN_INPUT' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'BB10_PORTRAIT_ONLY' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'QNX:IPC stalled read' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'recoverQnxFrame' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'QNX:partial copy' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'QNX:surface activation ack' native/runtime/electron ||
   ! LC_ALL=C grep -aq 'QNX:activation ack' native/runtime/electron; then
    echo "Rebuild Electron with the BB10 native panel, portrait, keypad, input health, confirmed keyboard visibility and frame recovery patches, then run build/package-electron28.sh --runtime-only" >&2
    exit 1
fi
toolchain=${BB10_TOOLCHAIN:-"$root/../cloud-projects/bb10-toolchain-arm64"}
"$toolchain/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi-gcc" \
    -std=c11 -D_QNX_SOURCE -DBB10_OBSIDIAN_INPUT -DBB10_DESKTOP_CONTROLS -DBB10_PORTRAIT_ONLY -Wall -Wextra -Werror -O2 \
    "$root/packaging/electron-launcher.c" -o native/launcher
src="$stage/obsidian-1.5.12/resources"
app=native/runtime/resources/app
rm -f native/runtime/resources/default_app.asar
"$asar" extract "$src/app.asar" "$app"
# Keep the portable remote bridge. Obsidian handles missing optional bindings.
mv "$app/node_modules/@electron" "$stage/remote"
rm -rf "$app/node_modules"
mkdir "$app/node_modules"
mv "$stage/remote" "$app/node_modules/@electron"
"$asar" extract "$src/obsidian.asar" "$stage/editor"
(cd native && "$asar" extract-file "$src/obsidian.asar" icon.png)
swift "$root/build/obsidian-splash.swift" "$root/ports/obsidian-1.5.12/splash.png" native/icon.png native
sips -z 86 86 native/icon.png
python3 - "$app/main.js" <<'PY'
from pathlib import Path
import sys
entry = Path(sys.argv[1])
entry.write_text(entry.read_text(encoding="utf8"), encoding="utf8")
PY
patch -d "$app" -p1 < "$root/patches/obsidian/1.5.12-bb10.patch"
python3 "$root/build/remove-obsidian-updater.py" "$app" "$stage/editor"
python3 "$root/build/stage-obsidian-controls.py" "$app" "$stage/editor"
node --check "$stage/editor/main.js"
node --check "$stage/editor/app.js"
"$asar" pack "$stage/editor" "$app/obsidian.asar"
for script in main.js keyboard-status.cjs bb10-controls.cjs bb10-key-bridge.cjs bb10-preload.cjs; do
    node --check "$app/$script"
done
python3 "$root/build/package-bb10.py" native "$root/out/Obsidian.bar" --id org.cyberberry.obsidian \
    --name Obsidian --author CyberBerry --version 1.5.12 --build-id "${BUILD_ID:-23}" \
    --description 'Write Markdown notes, link ideas, and explore connections in graph view. Store notes locally on BlackBerry 10 and work offline. This is an unofficial port of Obsidian.' --permission access_shared --permission access_internet --orientation portrait
cd "$root"
shasum -a 256 out/Obsidian.bar > out/Obsidian.bar.sha256
