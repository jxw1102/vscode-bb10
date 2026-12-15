#!/bin/bash
# Install the packaged port using the rooted Passport's BAR installer.
set -euo pipefail
cd "$(dirname "$0")/.."
transport=${BB10_OBSIDIAN_SSH:-out/passport-ssh.sh}
installer=../cloud-projects/bb10-dev-guide/barinstall.sh
test -r "$installer"
shasum -a 256 -c out/Obsidian.bar.sha256
launch() {
    python3 - out/Obsidian.bar --ssh "$transport" "$@" <<'PY'
import runpy
deploy = runpy.run_path('build/deploy-passport.py')
deploy['APPS']['org.cyberberry.obsidian'] = 'native/runtime/resources/app/obsidian.asar'
deploy['main']()
PY
}
identity=$(launch --check)
[[ $identity =~ ^org\.cyberberry\.obsidian\.testDev_ry_obsidian9455e8c2\ version\ 1\.5\.12\.([0-9]+)$ ]] || exit 1
build=${BASH_REMATCH[1]}
file="/var/android/.obsidian-1.5.12-build$build.bar"
echo "Uploading $identity"
"$transport" "cat > $file" <out/Obsidian.bar
local_sum=$(cksum <out/Obsidian.bar | awk '{print $1,$2}')
remote_sum=$("$transport" "cksum $file" | awk '{print $1,$2}')
[[ "$local_sum" == "$remote_sum" ]] || { echo "Upload checksum failed" >&2; exit 1; }
"$transport" "sh -s $file" < "$installer"
"$transport" "sh -s $build" < build/cleanup-obsidian-bars.sh
launch --launch-only
