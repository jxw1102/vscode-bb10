#!/usr/bin/env python3
"""Install the lockfile-pinned x64 build tools used by DevTools under Rosetta."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile
import urllib.request


def install_files(entry, files):
    with urllib.request.urlopen(entry["resolved"], timeout=45) as response:
        archive = response.read()
    digest = "sha512-" + base64.b64encode(hashlib.sha512(archive).digest()).decode()
    if digest != entry["integrity"]:
        raise ValueError(f'Lockfile integrity check failed for {entry["resolved"]}')

    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        for name, destination, mode in files:
            member = package.getmember(f"package/{name}")
            if not member.isfile():
                raise ValueError(f"Expected a regular file for {name}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = destination.with_name(destination.name + ".new")
            with package.extractfile(member) as asset:
                temporary.write_bytes(asset.read())
            temporary.chmod(mode)
            temporary.replace(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("devtools", type=Path)
    parser.add_argument("esbuild", type=Path, help="Destination for the esbuild executable")
    args = parser.parse_args()
    dependencies = json.loads((args.devtools / "package-lock.json").read_text())["packages"]
    rollup = "node_modules/@rollup/rollup-linux-x64-gnu"
    rollup_dir = args.devtools / rollup
    install_files(
        dependencies[rollup],
        [
            ("rollup.linux-x64-gnu.node", rollup_dir / "rollup.linux-x64-gnu.node", 0o644),
            ("package.json", rollup_dir / "package.json", 0o644),
        ],
    )
    install_files(
        dependencies["node_modules/@esbuild/linux-x64"],
        [("bin/esbuild", args.esbuild, 0o755)],
    )


if __name__ == "__main__":
    main()
