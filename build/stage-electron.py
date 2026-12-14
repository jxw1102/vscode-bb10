#!/usr/bin/env python3
"""Stage one ARMv7 Electron runtime and its local application for BB10."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

KERBEROS_LIBRARIES = (
    "libcom_err.so.3",
    "libgssapi_krb5.so.2",
    "libk5crypto.so.3",
    "libkrb5.so.3",
    "libkrb5support.so.0",
)
KERBEROS_TOOLS = ("kinit", "klist", "kdestroy", "kpasswd", "kswitch", "kvno")
KERBEROS_PLUGINS = ("preauth/pkinit.so", "tls/k5tls.so")
KERBEROS_LICENSES = ("NOTICE", "OPENSSL-LICENSE.txt")


def runtime_assets(manifest):
    for line in manifest.read_text().splitlines():
        path = Path(line.strip())
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Unexpected path in Electron runtime manifest: {path}")
        # GN includes DevTools build inputs and Python protobuf build helpers.
        if path.parts and path.parts[0] not in {"gen", "pyproto"}:
            yield path


def verify_arm_binaries(directory):
    for path in directory.rglob("*"):
        if not path.is_file():
            continue
        with path.open("rb") as binary:
            header = binary.read(20)
        if path.suffix == ".node" or header.startswith(b"\x7fELF"):
            if (
                len(header) != 20
                or header[:6] != b"\x7fELF\x01\x01"
                or int.from_bytes(header[18:20], "little") != 40
            ):
                raise ValueError(f"Expected an ARMv7 ELF binary: {path}")


def copy_runtime_tool(source, destination):
    if Path(destination).exists():
        raise FileExistsError(f"Tool would overwrite a runtime asset: {destination}")
    return shutil.copy2(source, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_dir", type=Path)
    parser.add_argument("runtime_manifest", type=Path)
    parser.add_argument("launcher", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--library", action="append", type=Path, default=[])
    parser.add_argument("--app", type=Path, help="Local Electron application directory or app.asar")
    parser.add_argument("--tools", type=Path, help="ARMv7 tools staged under bin, libexec, and share")
    parser.add_argument("--file-picker", type=Path, help="ARMv7 helper from build/build-file-picker.sh")
    parser.add_argument("--speech-helper", type=Path, help="ARMv7 Flite helper from build/build-flite.sh")
    parser.add_argument("--spawn-helper", type=Path, help="Compiled ARMv7 bb10-spawn-helper")
    parser.add_argument("--process-list", type=Path, help="ARMv7 process reader for Code - OSS")
    parser.add_argument("--node-cli", type=Path, help="ARMv7 launcher for Node, Code - OSS, and Git askpass")
    parser.add_argument("--kerberos", type=Path, help="MIT Kerberos client from build/build-krb5.sh")
    parser.add_argument("--crashpad-ca", type=Path, help="PEM trust bundle for crash report uploads")
    parser.add_argument("--uri-scheme", help="Application URI scheme registered with BB10 Navigator")
    parser.add_argument("--uri-target", help="BB10 invocation target for application links")
    parser.add_argument("--icon", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error(f"The output directory already exists: {output}")
    if args.app and not (
        (args.app.is_dir() and (args.app / "package.json").is_file())
        or (args.app.is_file() and args.app.name == "app.asar")
    ):
        parser.error("--app must point to an app directory with package.json or to app.asar.")
    if args.app and args.app.is_dir() and output.is_relative_to(args.app.resolve()):
        parser.error("Choose an output path outside the app directory.")
    if args.tools and not (args.tools / "bin").is_dir():
        parser.error("--tools must point to a staging directory with a bin subdirectory.")
    if args.uri_scheme and not re.fullmatch(r"[a-z][a-z0-9+.-]{0,62}", args.uri_scheme):
        parser.error("Choose a lowercase application URI scheme of at most 63 characters.")
    if args.uri_target and (
        not args.uri_scheme or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}", args.uri_target)
    ):
        parser.error("--uri-target requires --uri-scheme and a valid BB10 invocation target.")
    helpers = {
        "bb10-file-picker": args.file_picker,
        "bb10-flite": args.speech_helper,
        "bb10-spawn-helper": args.spawn_helper,
        "bb10-process-list": args.process_list,
        "node": args.node_cli,
        "code-oss": args.node_cli,
        "git-askpass": args.node_cli,
        "ssh-askpass": args.node_cli,
    }
    for name, executable in helpers.items():
        if executable and not (
            executable.is_file() and os.access(executable, os.X_OK)
        ):
            parser.error(f"Expected an executable for {name}: {executable}")

    assets = set(runtime_assets(args.runtime_manifest))
    crashpad_ca = args.crashpad_ca
    if crashpad_ca is None and Path("bin/crashpad_handler_qnx") in assets and args.tools:
        crashpad_ca = args.tools / "share" / "git-core" / "cacert.pem"
    if Path("bin/crashpad_handler_qnx") in assets and crashpad_ca is None:
        parser.error("Pass --crashpad-ca with the PEM trust bundle for Crashpad.")
    if crashpad_ca and (
        not crashpad_ca.is_file() or b"-----BEGIN CERTIFICATE-----" not in crashpad_ca.read_bytes()
    ):
        parser.error(f"Expected a PEM certificate bundle at {crashpad_ca}")
    required = {Path("electron"), Path("resources.pak"), Path("icudtl.dat")}
    missing = (required - assets) | {path for path in assets if not (args.build_dir / path).is_file()}
    if missing:
        formatted = ", ".join(str(path) for path in sorted(missing))
        parser.error(f"Runtime build is missing files: {formatted}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "stage"
        runtime = stage / "runtime"
        runtime.mkdir(parents=True)

        shutil.copy2(args.launcher, stage / "launcher")
        for path in sorted(assets):
            destination = runtime / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            source = args.build_dir / path
            if sys.platform == "darwin" and source.stat().st_size >= 1024 * 1024:
                # Clone large assets on APFS so staging can modify the copy independently.
                if subprocess.run(["cp", "-cp", source, destination]).returncode == 0:
                    continue
            shutil.copy2(source, destination)
        for library in args.library:
            destination = runtime / library.name
            if destination.exists():
                raise ValueError(f"Duplicate library name: {destination.name}")
            shutil.copy2(library, destination)
        if crashpad_ca:
            shutil.copy2(crashpad_ca, runtime / "crashpad-ca.pem")
        if args.uri_scheme:
            (runtime / "protocol-scheme").write_text(args.uri_scheme, encoding="ascii")
        if args.uri_target:
            (runtime / "protocol-target").write_text(args.uri_target, encoding="ascii")

        if args.tools:
            for name in ("bin", "libexec", "share"):
                directory = args.tools / name
                if directory.is_dir():
                    shutil.copytree(
                        directory, runtime / name, dirs_exist_ok=True, copy_function=copy_runtime_tool
                    )

        for name, executable in helpers.items():
            if executable:
                target = runtime / "bin" / name
                if target.exists():
                    raise ValueError(f"Duplicate runtime asset: {target.relative_to(runtime)}")
                target.parent.mkdir(exist_ok=True)
                shutil.copy2(executable, target)

        if args.kerberos:
            files = {
                **{f"lib/{name}": name for name in KERBEROS_LIBRARIES},
                **{f"bin/{name}": f"bin/{name}" for name in KERBEROS_TOOLS},
                **{f"lib/krb5/plugins/{name}": f"krb5/plugins/{name}" for name in KERBEROS_PLUGINS},
                **{f"share/licenses/krb5/{name}": f"share/licenses/krb5/{name}" for name in KERBEROS_LICENSES},
            }
            for source, target in files.items():
                destination = runtime / target
                if destination.exists():
                    raise ValueError(f"Duplicate runtime asset: {target}")
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(args.kerberos / source, destination)

        if args.app:
            resources = runtime / "resources"
            resources.mkdir(exist_ok=True)
            if args.app.is_dir():
                shutil.copytree(args.app, resources / "app")
            else:
                shutil.copy2(args.app, resources / "app.asar")
                unpacked = args.app.with_name("app.asar.unpacked")
                if unpacked.is_dir():
                    shutil.copytree(unpacked, resources / unpacked.name)

        if args.icon:
            shutil.copy2(args.icon, stage / "icon.png")

        verify_arm_binaries(stage)
        stage.rename(output)

    print(output)


if __name__ == "__main__":
    main()
