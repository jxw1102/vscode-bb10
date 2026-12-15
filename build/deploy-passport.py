#!/usr/bin/env python3
"""Install and start a locally built Electron or Code - OSS BAR on the Passport."""

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import struct
import subprocess
import sys
import time
import uuid
import zipfile


APPS = {
    "org.codeoss.bb10": "native/runtime/resources/app/package.json",
    "org.codeoss.bb10.legacy": "native/runtime/resources/app/package.json",
    "org.codeoss.bb10.electron28": "native/runtime/resources/default_app.asar",
    "org.codeoss.bb10.electron43": "native/runtime/resources/default_app.asar",
}


def verify_qnx_executable(binary, size, name):
    header = binary.read(52)
    if (
        len(header) != 52
        or header[:6] != b"\x7fELF\x01\x01"
        or struct.unpack_from("<HH", header, 16) not in ((2, 40), (3, 40))
    ):
        raise ValueError(f"{name} must be an ARM ELF executable.")

    program_offset = struct.unpack_from("<I", header, 28)[0]
    entry_size, entry_count = struct.unpack_from("<HH", header, 42)
    if (
        entry_size != 32
        or program_offset < len(header)
        or program_offset + entry_size * entry_count > size
    ):
        raise ValueError(f"{name} has an invalid ELF program header table.")

    binary.seek(program_offset)
    for _ in range(entry_count):
        entry = binary.read(entry_size)
        if len(entry) != entry_size:
            break
        kind, offset = struct.unpack_from("<II", entry)
        if kind != 3:  # PT_INTERP
            continue
        expected = b"/usr/lib/ldqnx.so.2\0"
        length = struct.unpack_from("<I", entry, 16)[0]
        if length == len(expected) and offset + length <= size:
            binary.seek(offset)
            if binary.read(length) == expected:
                return
        break
    raise ValueError(f"{name} must use the BlackBerry 10 QNX program loader.")


def read_package(path):
    with zipfile.ZipFile(path) as archive:
        manifest = archive.read("META-INF/MANIFEST.MF").decode("utf-8")
        fields = {}
        for line in manifest.splitlines():
            if not line:
                if "Package-Name" in fields and "Entry-Point" in fields:
                    break
                continue
            name, separator, value = line.partition(": ")
            if separator:
                fields[name] = value
        app = fields.get("Package-Name", "")
        package = fields.get("Package-Id", "")
        version = fields.get("Package-Version", "")
        if (
            app not in APPS
            or not re.fullmatch(r"testDev_[A-Za-z0-9_]+", package)
            or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){3}", version)
            or fields.get("Application-Id") != package
            or fields.get("Application-Development-Mode") != "true"
            or fields.get("Package-Architecture") != "armle-v7"
            or fields.get("Entry-Point") != "app/native/launcher"
            or fields.get("Entry-Point-Type") != "Qnx/Elf"
        ):
            raise ValueError("Expected a development BAR for Electron or Code - OSS.")
        for name in ("native/launcher", "native/runtime/electron"):
            entry = archive.getinfo(name)
            with archive.open(entry) as binary:
                verify_qnx_executable(binary, entry.file_size, name)
        if archive.getinfo(APPS[app]).file_size == 0:
            raise ValueError("The desktop application payload is empty.")
        if app == "org.codeoss.bb10.legacy":
            app_root = "native/runtime/resources/app/"
            application = json.loads(archive.read(APPS[app]))
            if (
                not isinstance(application, dict)
                or application.get("version") != version.rsplit(".", 1)[0]
                or application.get("name") != "Code - OSS"
                or application.get("main") != "./out/main"
            ):
                raise ValueError("The BAR metadata must match its Code - OSS workbench.")
            for entry in (
                "out/main.js",
                "out/vs/workbench/workbench.desktop.main.js",
                "node_modules.asar",
            ):
                if archive.getinfo(app_root + entry).file_size == 0:
                    raise ValueError(f"The Code - OSS entry is empty: {entry}")
    return app, package, version


WAIT_FOR_INSTALL = r"""
attempt=0
while test "$attempt" -lt 180; do
  if grep -Fqx 'result::success' "$request"; then
    test -x "$app_dir/native/runtime/electron"
    grep -Fqx "actual_version::$version" "$request"
    if test -e "$bar"; then rm "$bar"; fi
    echo "Installed $app_id version $version"
    exit 0
  fi
  if grep -q '^result::' "$request"; then
    cat "$request" >&2
    exit 1
  fi
  attempt=$((attempt + 1))
  sleep 1
done
echo "Installation still pending. Request at $request" >&2
exit 1
"""

INSTALL = r"""
set -eu
if test -e "$app_dir" || test -e "$bar" || test -e "$request"; then
  echo "Existing application or installer state for $app_id." >&2
  exit 1
fi
umask 077
mkdir "$scratch"
trap 'rm -rf "$scratch"' EXIT
cat > "$scratch/upload"
set -- $(cksum "$scratch/upload")
if test "$1" != "$checksum" || test "$2" != "$length"; then
  echo "The uploaded BAR checksum or size did not match." >&2
  exit 1
fi
chmod 644 "$scratch/upload"
ln "$scratch/upload" "$bar"

: >> "$request"
chown upd:upd "$request"
chmod 660 "$request"
echo "@$pkg
action::install
package_location::$bar
extras::" > "$scratch/request"
echo "cat $scratch/request >> $request" | /bin/__root
""" + WAIT_FOR_INSTALL

RESUME_INSTALL = r"""
set -eu
grep -Fqx 'action::install' "$request"
grep -Fqx "package_location::$bar" "$request"
if test -r "$bar"; then
  set -- $(cksum "$bar")
  if test "$1" != "$checksum" || test "$2" != "$length"; then
    echo "The uploaded BAR checksum or size did not match." >&2
    exit 1
  fi
elif ! grep -Fqx 'result::success' "$request"; then
  echo "The previously uploaded BAR is missing." >&2
  exit 1
fi
""" + WAIT_FOR_INSTALL

VERIFY_LAUNCH = r"""
set -eu
find_visible_window() {
  for directory in "/dev/screen/$1"/win-*; do
    name=${directory##*/}
    metadata="$directory/$name"
    test -r "$metadata" || continue
    if awk '
      /^flags = / {
        for (i = 3; i <= NF; i++)
          if ($i == "WIN_FLAG_VISIBLE") visible = 1
      }
      /^metrics.total.updates.count = / { posted = $3 > 0 }
      END { exit !(visible && posted) }
    ' "$metadata" 2>/dev/null; then
      echo "$name"
      return 0
    fi
  done
  return 1
}

test -x "$app_dir/native/runtime/electron"
grep -Fqx "actual_version::$version" "$request"
attempt=0
previous=
observations=0
seen_electron=false
while test "$attempt" -lt 100; do
  running=
  for pid in $(pidin -F '%a %N' | awk '$2 ~ /(^|\/)electron$/ { print $1 }'); do
    executable=
    { IFS= read -r executable < "/proc/$pid/exefile"; } 2>/dev/null || :
    if test "$executable" = "$app_dir/native/runtime/electron" ||
       test "$executable" = "/accounts/1000/appdata/$app_id/app/native/runtime/electron"; then
      seen_electron=true
      if window=$(find_visible_window "$pid"); then
        running="$pid/$window"
        break
      fi
    fi
  done
  if test -n "$running" && test "$running" = "$previous"; then
    observations=$((observations + 1))
    if test "$observations" -ge 3; then
      echo "Electron presented visible Screen window $running for $app_id"
      exit 0
    fi
  else
    observations=1
  fi
  previous=$running
  attempt=$((attempt + 1))
  sleep 1
done
if "$seen_electron"; then
  echo "Electron started for $app_id without a stable visible Screen window that posted a frame." >&2
else
  echo "No matching Electron process was observed for $app_id." >&2
fi
if test -r /pps/services/navigator/state; then
  grep -E 'idleMode::|fullscreen::' /pps/services/navigator/state >&2 || true
fi
for status in "/accounts/1000/appdata/$app_id/tmp/electron-launcher.status" \
              "/accounts/1000/appdata/$app_id/data/tmp/electron-launcher.status"; do
  if test -f "$status" && IFS= read -r message < "$status"; then
    echo "Last launcher status: $message" >&2
    break
  fi
done
for log in "/accounts/1000/appdata/$app_id/tmp/electron-launcher.stderr" \
           "/accounts/1000/appdata/$app_id/data/tmp/electron-launcher.stderr" \
           "/accounts/1000/appdata/$app_id/logs/log"; do
  if test -s "$log"; then
    echo "Recent Electron startup errors" >&2
    awk '
      { recent[NR % 12] = substr($0, 1, 512) }
      /WARNING:|ERROR:|FATAL:|terminated SIG|^QNX:CRASH / {
        diagnostic[++count % 12] = substr($0, 1, 512)
      }
      END {
        if (count) {
          for (i = count > 12 ? count - 11 : 1; i <= count; i++) print diagnostic[i % 12]
        } else {
          for (i = NR > 12 ? NR - 11 : 1; i <= NR; i++) print recent[i % 12]
        }
      }' "$log" >&2
    break
  fi
done
exit 1
"""

LAUNCH = r"""
set -eu
test -x "$app_dir/native/runtime/electron"
grep -Fqx "actual_version::$version" "$request"
echo "echo 'msg::launchApp
dat::$app_id
id::$launch_id' >> /pps/system/navigator/control" | /bin/__root
""" + VERIFY_LAUNCH


def remote_command(variables, script):
    return "\n".join(f"{key}={shlex.quote(value)}" for key, value in variables.items()) + "\n" + script


def wait_for_passport(transport):
    # Retry the handshake before sending the BAR or requesting an install.
    for attempt in range(4):
        try:
            result = subprocess.run(
                [transport, ":"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE, text=True, timeout=20,
            )
        except subprocess.TimeoutExpired:
            detail = "SSH check timed out"
        else:
            if result.returncode == 0:
                return
            detail = result.stderr.strip() or f"SSH exited with status {result.returncode}"
            if result.returncode != 255 or not any(
                message in detail.lower() for message in (
                    "timed out", "connection refused", "connection reset", "connection closed",
                )
            ):
                raise OSError(detail)
        if attempt < 3:
            print(f"Waiting for the Passport SSH connection ({attempt + 1}/4)", flush=True)
            time.sleep(5)
    raise OSError(f"Could not connect to the Passport. {detail}")


def upload_bar(transport, variables, package):
    checksum = subprocess.check_output(["cksum"], stdin=package, text=True)
    variables["checksum"], variables["length"] = checksum.split()
    total = int(variables["length"])
    package.seek(0)
    command = [transport, remote_command(variables, INSTALL)]
    print(f"Uploading {total / 1024**2:.1f} MiB to the Passport", flush=True)
    with subprocess.Popen(command, stdin=package) as job:
        sent = 0
        while True:
            try:
                result = job.wait(timeout=15)
                break
            except subprocess.TimeoutExpired:
                position = os.lseek(package.fileno(), 0, os.SEEK_CUR)
                if position != sent:
                    sent = position
                    print(f"SSH read {sent / 1024**2:.1f} of {total / 1024**2:.1f} MiB", flush=True)
        if result:
            raise subprocess.CalledProcessError(result, command)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bar", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true", help="Validate the BAR locally")
    modes.add_argument("--launch-only", action="store_true", help="Launch an already installed matching version")
    modes.add_argument("--resume-install", action="store_true", help="Wait for an already uploaded install and launch it")
    modes.add_argument("--verify-only", action="store_true", help="Check the screen window after launching separately")
    project = Path(__file__).resolve().parent.parent
    parser.add_argument("--ssh", type=Path, default=project / "out" / "passport-ssh.sh")
    args = parser.parse_args()
    try:
        app, pkg, version = read_package(args.bar)
        app_id = f"{app}.{pkg}"
        if args.check:
            print(f"{app_id} version {version}")
            return
        variables = {
            "pkg": pkg,
            "app_id": app_id,
            "version": version,
            "app_dir": f"/apps/{app_id}",
            "bar": f"/var/android/{pkg}.bar",
            "request": f"/pps/system/installer/upd/current/runtimeInstall.{pkg}",
            "scratch": f"/var/android/.codeoss-{uuid.uuid4().hex}",
            "launch_id": f"codeoss-{uuid.uuid4().hex}",
        }
        transport = str(args.ssh.resolve())
        wait_for_passport(transport)
        if args.resume_install:
            with args.bar.open("rb") as package:
                checksum = subprocess.check_output(["cksum"], stdin=package, text=True)
            variables["checksum"], variables["length"] = checksum.split()
            subprocess.run([transport, remote_command(variables, RESUME_INSTALL)], stdin=subprocess.DEVNULL, check=True)
        elif not args.launch_only and not args.verify_only:
            with args.bar.open("rb") as package:
                upload_bar(transport, variables, package)
        if not args.launch_only and not args.verify_only:
            subprocess.run([sys.executable, project / "build/cleanup-passport.py", transport], check=True)
        launch_script = VERIFY_LAUNCH if args.verify_only else LAUNCH
        subprocess.run([transport, remote_command(variables, launch_script)], stdin=subprocess.DEVNULL, check=True)
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"Passport deployment or verification command exited with status {error.returncode}.\n")
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
