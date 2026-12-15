#!/bin/sh
# Run on BB10 after installation. Restrict removal to this port's staging files.
set -eu
action=${1:---list}
case "$action" in
  --list|--delete) ;;
  *) echo "Use --list or --delete" >&2; exit 2 ;;
esac
cd /var/android
request_dir=/pps/system/installer/upd/current
code=testDev_bb10_legacy9aab3a42
count=0
for bar in .codeoss-1.88.1-barinstall-source.bar .codeoss-1.88.1-build*.bar "$code.bar" \
    testDev_launchprobe8dba4f31.bar testDev_ffmpegprobe1a175db2.bar \
    testDev_screenprobe477347eb.bar testDev_andboxprobe2290f502.bar \
    testDev_hildprocesse931546d.bar testDev_layoutprobe47fae2a6.bar \
    testDev_10_ptyprobe75593214.bar testDev_shpadreader4dc994c8.bar \
    testDev_cationprobed8cc3d8c.bar testDev_entialprobe9cc76f60.bar; do
  test -f "$bar" && test ! -L "$bar" || continue
  case "$bar" in
    .codeoss-1.88.1-barinstall-source.bar) pkg=$code ;;
    .codeoss-1.88.1-build*.bar)
      build=${bar#.codeoss-1.88.1-build}
      case "${build%.bar}" in ''|*[!0-9]*) continue ;; esac
      pkg=$code ;;
    *) pkg=${bar%.bar} ;;
  esac
  request="$request_dir/runtimeInstall.$pkg"
  if test -e "$request" && ! grep -q '^result::success' "$request"; then
    echo "Skipped unconfirmed installation $bar"
    continue
  fi
  manifest=$(unzip -p "$bar" META-INF/MANIFEST.MF 2>/dev/null | sed -n '/^Package-Id:/p; /^Package-Name:/p' | sed 's/\r$//')
  if ! echo "$manifest" | grep -Fxq "Package-Id: $pkg" ||
     ! echo "$manifest" | grep -q '^Package-Name: org\.codeoss\.bb10\.'; then
    echo "Skipped unverified archive $bar"
    continue
  fi
  ls -l "$bar"
  if test "$action" = --delete; then
    rm -f "$bar"
    test ! -e "$bar"
  fi
  count=$((count+1))
done
echo "$action matched $count Code and Electron installers"
