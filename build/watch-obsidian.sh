#!/bin/bash
# Sample Passport input and presentation without reading note text or key values.
set -eu
cd "$(dirname "$0")/.."
"${BB10_OBSIDIAN_SSH:-out/passport-ssh.sh}" 'sh -s' <<'PHONE'
app=org.cyberberry.obsidian.testDev_ry_obsidian9455e8c2
log=/accounts/1000/appdata/$app/logs/log
pid=$(sed -n 's/.*fullscreen:://p' /pps/services/navigator/state)
case "$pid" in ''|*[!0-9]*) exit 1 ;; esac
test -r "/proc/$pid/exefile" && grep -q "$app" "/proc/$pid/exefile" || { echo "Bring Obsidian to the foreground"; exit 1; }
n=0
while test "$n" -lt 30 && test -d "/dev/screen/$pid"; do
  date '+%H:%M:%S'
  grep -E "fullscreen::|idleMode::" /pps/services/navigator/state
  grep -E "visible:b:|size:n:" /pps/system/keyboard/status
  for w in /dev/screen/$pid/win-*; do
    awk '/^flags = / {visible=($0 ~ /WIN_FLAG_VISIBLE/)} /^metrics.total.updates.count = / {print FILENAME,visible,$3}' "$w/${w##*/}"
  done
  grep -E 'QNX:(keyboard|cancel interrupted touch|input presses=|paint presses=|IPC stalled|MT stall|sink lost|drain pending|compositor commit| RFI DidCommitNav)' "$log" | tail -5
  for p in "$pid" $(sed -n 's/^QNX: RFI DidCommitNav pid=\([0-9]*\)$/\1/p' "$log" | sort -u); do
    test -r "/proc/$p/exefile" && grep -q "$app" "/proc/$p/exefile" || continue
    pidin -p "$p" threads |grep -E 'CrBrowserMain|CrRendererMain|Compositor |Chrome_IOThread'
  done
  n=$((n+1))
  sleep 2
done
PHONE
