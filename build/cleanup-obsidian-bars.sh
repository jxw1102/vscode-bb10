#!/bin/sh
# Run on the Passport. Keep the installer's canonical BAR and all newer uploads.
set -eu
cd /var/android
pkg=testDev_ry_obsidian9455e8c2
request=/pps/system/installer/upd/current/runtimeInstall.$pkg
build=$1
case "$build" in ''|*[!0-9]*) exit 2 ;; esac
confirmed() {
    grep -Fxq 'result::success' "$request" &&
    grep -Fxq 'actual_name::org.cyberberry.obsidian' "$request" &&
    grep -Fxq "actual_version::1.5.12.$build" "$request" &&
    test -s "$pkg.bar"
}
confirmed || { echo "Obsidian installation unconfirmed" >&2; exit 1; }
for bar in .obsidian-1.5.12-build*.bar; do
    test -f "$bar" && test ! -L "$bar" || continue
    number=${bar#.obsidian-1.5.12-build}
    number=${number%.bar}
    case "$number" in ''|*[!0-9]*) continue ;; esac
    test "$number" -le "$build" || continue
    manifest=$(unzip -p "$bar" META-INF/MANIFEST.MF | sed 's/\r$//')
    echo "$manifest" | grep -Fxq "Package-Id: $pkg" || continue
    echo "$manifest" | grep -Fxq 'Package-Name: org.cyberberry.obsidian' || continue
    echo "$manifest" | grep -Fxq "Package-Version: 1.5.12.$number" || continue
    confirmed || exit 1
    rm "$bar"
    echo "Removed $bar"
done
