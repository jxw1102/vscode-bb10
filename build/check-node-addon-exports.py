#!/usr/bin/env python3
"""Check that Electron provides the Node APIs used by the bundled ARM addons."""

import argparse
from pathlib import Path
import subprocess


NODE_API_PREFIXES = ("napi_", "node_api_", "uv_")


def node_symbols(readelf, binary, *, imported):
    output = subprocess.check_output([readelf, "--wide", "--dyn-syms", binary], text=True)
    symbols = set()
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 8 or not fields[0].removesuffix(":").isdigit():
            continue
        binding, visibility, section, name = fields[4:8]
        if not name.startswith(NODE_API_PREFIXES):
            continue
        if imported and section == "UND" and binding == "GLOBAL":
            symbols.add(name)
        if (not imported and section != "UND" and binding in {"GLOBAL", "WEAK", "UNIQUE"}
                and visibility in {"DEFAULT", "PROTECTED"}):
            symbols.add(name)
            if "@@" in name:
                symbols.update((name.replace("@@", "@"), name.split("@@", 1)[0]))
    return symbols


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("readelf", type=Path)
    parser.add_argument("electron", type=Path)
    parser.add_argument("addon_dir", type=Path)
    args = parser.parse_args()
    required = set()
    for addon in args.addon_dir.rglob("*.node"):
        required.update(node_symbols(args.readelf, addon, imported=True))
    if not required:
        parser.error("The bundled native addons have no Node API imports to verify.")
    missing = required - node_symbols(args.readelf, args.electron, imported=False)
    if missing:
        parser.error("Electron lacks native addon exports: " + ", ".join(sorted(missing)))
    print(f"Verified {len(required)} Node API and libuv exports in Electron")


if __name__ == "__main__":
    main()
