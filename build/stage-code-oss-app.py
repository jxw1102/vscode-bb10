#!/usr/bin/env python3
"""Install the BB10 native components in a packaged Code - OSS app."""

import argparse
import base64
import hashlib
import re
import json
from pathlib import Path
import shutil
import tempfile


LEGACY_NATIVE_FILES = {
    "@parcel/watcher/build/Release/watcher.node": "watcher-legacy.node",
    "@vscode/ripgrep/bin/rg": "rg-bb10-13.0.0",
    "@vscode/spdlog/build/Release/spdlog.node": "spdlog-legacy.node",
    "@vscode/sqlite3/build/Release/vscode-sqlite3.node": "sqlite3-legacy.node",
    "native-watchdog/build/Release/watchdog.node": "watchdog-legacy.node",
    "node-pty/build/Release/pty.node": "pty-legacy.node",
}

MODERN_NATIVE_FILES = {
    "@parcel/watcher/build/Release/watcher.node": "watcher-modern.node",
    "@vscode/native-watchdog/build/Release/watchdog.node": "watchdog-modern.node",
    "@vscode/spdlog/build/Release/spdlog.node": "spdlog-modern.node",
    "@vscode/sqlite3/build/Release/vscode-sqlite3.node": "sqlite3-modern.node",
    "node-pty/build/Release/pty.node": "pty-modern.node",
}
NATIVE_FILES = {"1.88.1": LEGACY_NATIVE_FILES, "1.150.0": MODERN_NATIVE_FILES}
MODERN_RIPGREP = Path("@vscode/ripgrep-universal/bin/qnx-arm/rg")
PACKAGING_METADATA = (".gitignore", ".gitattributes", ".eslintignore", ".vscode")
KERBEROS_ADDON = "kerberos/build/Release/kerberos.node"
MODERN_HOST_ASSETS = {
    "extensions/microsoft-authentication/dist/libmsalruntime.dylib": "Microsoft authentication broker",
    "extensions/microsoft-authentication/dist/msal-node-runtime.node": "Microsoft authentication broker",
    "node_modules/@vscode/sandbox-runtime/vendor/seccomp/x64/apply-seccomp": "@vscode/sandbox-runtime",
    "node_modules.asar.unpacked/node-pty/build/Release/spawn-helper": None,
}

PLATFORM_PACKAGES = {
    "@vscode/deviceid", "@vscode/fs-copyfile",
    "@vscode/policy-watcher", "@vscode/windows-mutex", "@vscode/windows-process-tree",
    "@vscode/windows-registry", "fsevents", "native-is-elevated",
    "windows-foreground-love",
}

# The keymap loader can use the workbench's event-based mapper. Kerberos is
# loaded when a proxy requests Negotiate. Both native modules need QNX ports.
UNPORTED_PACKAGES = {"kerberos", "native-keymap"}


def package_name(parts):
    if not parts:
        return None
    if parts[0].startswith("@"):
        return "/".join(parts[:2])
    return parts[0]


def module_path(path, app):
    parts = path.relative_to(app).parts
    for index in range(len(parts) - 1, -1, -1):
        if parts[index] in {"node_modules.asar.unpacked", "node_modules"}:
            return parts[index + 1:]
    return ()


def is_windows_debugger_helper(path, app):
    parts = path.relative_to(app).parts
    if parts[:3] != ("extensions", "ms-vscode.js-debug", "src"):
        return False
    if not path.name.startswith(("w32appcontainertokens-", "win32-app-container-tokens.win32-")):
        return False
    with path.open("rb") as binary:
        return binary.read(2) == b"MZ"


def is_arm_elf(path):
    with path.open("rb") as binary:
        header = binary.read(20)
    return (
        len(header) == 20
        and header[:6] == b"\x7fELF\x01\x01"
        and int.from_bytes(header[18:20], "little") == 40
    )


def adapt_bb10_typescript(app):
    # TypeScript 5.4.5 enumerates supported systems before choosing the
    # per-user typings cache. QNX uses the same HOME/XDG paths as Linux.
    server = app / "extensions/node_modules/typescript/lib/tsserver.js"
    source = server.read_text()
    marker = '      case "android": {\n        const cacheLocation = getNonWindowsCacheLocation('
    adapted = '      case "qnx":\n' + marker
    if adapted in source:
        return
    if source.count(marker) != 1:
        raise ValueError("Unexpected TypeScript cache location switch")
    server.write_text(source.replace(marker, adapted))


def apply_code_icon(stage):
    """Replace only the small title bar marks in the 1.88.1 desktop CSS."""
    file = "vs/workbench/workbench.desktop.main.css"
    css = stage / "out" / file
    image = Path(__file__).resolve().parents[1] / "packaging/Code-titlebar.png"
    data = base64.b64encode(image.read_bytes()).decode("ascii")
    markup = css.read_text(encoding="utf-8")
    selector = r'(\.window-appicon(?::not\(\.codicon\)|>\.home-bar-icon-badge)\{background-image:)url\("[^"]*"\)'
    updated, count = re.subn(selector, lambda m: m[1] + 'url("data:image/png;base64,' + data + '")', markup)
    if count != 2:
        raise ValueError("Unexpected Code 1.88.1 title bar styles")
    css.write_text(updated, encoding="utf-8")
    path = stage / "product.json"
    product = json.loads(path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(css.read_bytes()).digest()
    product["checksums"][file] = base64.b64encode(digest).decode("ascii").rstrip("=")
    path.write_text(json.dumps(product, indent=2) + "\n", encoding="utf-8")


def configure_open_vsx(stage):
    """Use the public Open VSX adapter for the 1.88.1 desktop build."""
    path = stage / "product.json"
    product = json.loads(path.read_text(encoding="utf-8"))
    gallery = Path(__file__).resolve().parents[1] / "ports/code-oss-1.88.1/open-vsx.json"
    product["extensionsGallery"] = json.loads(gallery.read_text(encoding="utf-8"))
    path.write_text(json.dumps(product, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("native_outputs", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--kerberos-addon", type=Path, help="ARMv7 Kerberos addon for this Code - OSS payload")
    args = parser.parse_args()
    app = args.app.resolve()
    output = args.output.resolve()
    if output.exists() or output.is_relative_to(app):
        parser.error("Choose a new output directory outside the input app.")
    version = json.loads((app / "package.json").read_text())["version"]
    if version not in NATIVE_FILES or not (app / "node_modules.asar").is_file():
        parser.error("Expected a Code - OSS 1.88.1 or 1.150.0 payload from the QNX Gulp task.")

    binaries = {name: args.native_outputs / binary for name, binary in NATIVE_FILES[version].items()}
    if args.kerberos_addon:
        binaries[KERBEROS_ADDON] = args.kerberos_addon
    extra_binaries = {}
    if version == "1.150.0":
        # The QNX package is separate from the host binaries in the npm archive.
        extra_binaries[MODERN_RIPGREP] = args.native_outputs / "rg-bb10-15.0.0"
    for binary in (*binaries.values(), *extra_binaries.values()):
        if not binary.is_file() or not is_arm_elf(binary):
            parser.error(f"Missing ARMv7 component: {binary}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "app"
        # The BB10 native packager skips these development files.
        shutil.copytree(app, stage, ignore=shutil.ignore_patterns(*PACKAGING_METADATA))
        if version == "1.88.1":
            from bb10_xterm import adapt_xterm
            from bb10_js_debug import adapt_js_debug
            from bb10_remote_ssh import stage_remote_ssh
            adapt_xterm(stage)
            adapt_js_debug(stage)
            stage_remote_ssh(stage)
            from bb10_berrycore import stage_berrycore
            stage_berrycore(stage)
            from bb10_wheel import adapt_wheel
            adapt_wheel(stage)
            from bb10_save_all import adapt_save_all
            adapt_save_all(stage)
            from bb10_vsix import adapt_vsix
            adapt_vsix(stage)
            from bb10_gallery import adapt_gallery
            adapt_gallery(stage)
            adapt_bb10_typescript(stage)
            configure_open_vsx(stage)
            apply_code_icon(stage)
        unpacked = stage / "node_modules.asar.unpacked"

        for module, binary in binaries.items():
            destination = unpacked / module
            if not destination.is_file():
                raise RuntimeError(f"The app does not unpack {module}.")
            shutil.copy2(binary, destination)

        for module, binary in extra_binaries.items():
            destination = unpacked / module
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(binary, destination)

        missing_ports = set()
        if version == "1.150.0":
            for relative_path, feature in MODERN_HOST_ASSETS.items():
                path = stage / relative_path
                if path.exists():
                    path.unlink()
                if feature:
                    missing_ports.add(feature)

        for path in stage.rglob("*.node"):
            parts = module_path(path, stage)
            package = package_name(parts)
            module = "/".join(parts)
            if module in binaries:
                if not is_arm_elf(path):
                    shutil.copy2(binaries[module], path)
            elif is_windows_debugger_helper(path, stage) or package in PLATFORM_PACKAGES or (
                package == "@parcel/watcher" and parts[2:3] == ("prebuilds",)
            ):
                path.unlink()
            elif package in UNPORTED_PACKAGES:
                missing_ports.add(package)
                path.unlink()
            elif not is_arm_elf(path):
                raise RuntimeError(f"No BB10 build for {path.relative_to(stage)}.")

        stage.rename(output)

    print(output)
    if missing_ports:
        print("Native ports pending: " + ", ".join(sorted(missing_ports)))


if __name__ == "__main__":
    main()
