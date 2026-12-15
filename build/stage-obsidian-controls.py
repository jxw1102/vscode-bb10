#!/usr/bin/env python3
"""Stage the Code - OSS BB10 input handlers with Obsidian's window and layout hooks."""

from pathlib import Path
import shutil
import sys

from bb10_controls import add_mouse_hold, add_mouse_hold_main

ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / "ports/obsidian-1.5.12"


def added_lines(section):
    return "\n".join(line[1:] for line in section.splitlines()
                     if line.startswith("+") and not line.startswith("+++"))


def stage_renderer(renderer):
    # Resolve a saved desktop "system" choice locally without changing the
    # shared vault's preference on devices that support system themes.
    source = renderer.read_text()
    for before, after in (
        ('theme:"system",accentColor:', 'theme:"obsidian",accentColor:'),
        (',{id:"system",nameI18n:"system-theme"}', ''),
        ('getConfig=function(e){var t=this.config[e];return void 0===t?wb[e]:t}',
         'getConfig=function(e){var t=this.config[e];return '
         'void 0===t||("theme"===e&&"system"===t)?wb[e]:t}'),
    ):
        if source.count(before) != 1:
            raise ValueError(f"Unexpected Obsidian theme code: {before}")
        source = source.replace(before, after)
    # Limit catalog DOM work to one page, keeping the native search, sort,
    # plugin details, install flow and count across the full directory.
    start = source.index('t.prototype.loadItems=function()', source.index('IY=function('))
    end = source.index('t.prototype.updateItems=function()', start)
    if '[4,vX()]' not in source[start:end] or '[4,bX()]' not in source[start:end]:
        raise ValueError("Unexpected community plugin directory loaders")
    stop = source.index('t.prototype.showItem=function(', end)
    update = source[end:stop]
    for before, after in (
        ('this.sortItems(o),this.renderQueue.clear()', 'this.sortItems(o),o=this.bb10Page(o),this.renderQueue.clear()'),
        ('pluginWithCount({count:o.length})', 'pluginWithCount({count:this.bb10Count})'),
    ):
        if update.count(before) != 1:
            raise ValueError("Unexpected catalog renderer")
        update = update.replace(before, after)
    source = source[:start] + '(()=>{\n' + (PORT / 'catalog.js').read_text() + '})(),' + update + source[stop:]
    # The desktop Help window loads behind the active BB10 Screen window.
    original = ('prototype.openHelp=function(){zt.isDesktopApp?jt((function(e){'
                'e.ipcRenderer.sendSync("help")})):window.open("https://help.obsidian.md/","_blank")}')
    if source.count(original) != 1:
        raise ValueError("Unexpected Obsidian Help command")
    help_fn = (PORT / "help.js").read_text().strip()
    renderer.write_text(source.replace(original, 'prototype.openHelp=' + help_fn))


def main():
    app = Path(sys.argv[1])
    stage_renderer(Path(sys.argv[2]) / "app.js")
    patch = (ROOT / "patches/code-oss/1.88.1-bb10-keybar.patch").read_text()
    _, preload_patch, main_patch, _layout_patch = patch.split("--- a/")
    preload = added_lines(preload_patch)
    start = preload.index("function installBlackBerryBar(send) {")
    end = preload.index("// Let Chromium handle taps.", start)
    strip = add_mouse_hold(preload[start:end].encode())
    resize = b"    window.dispatchEvent(new Event('resize'));\n"
    if strip.count(resize) != 1:
        raise ValueError("Unexpected Code strip layout hook")
    strip = strip.replace(resize, b"")
    health = (ROOT / "ports/code-oss-1.88.1/input-health.js").read_bytes()
    (app / "bb10-preload.cjs").write_bytes(health + b"\n" + strip + b"\n" + (PORT / "controls-preload.cjs").read_bytes())

    bridge = added_lines(main_patch)
    bridge = bridge[bridge.index("function installBlackBerryKeys("):].encode()
    bridge = add_mouse_hold_main(bridge)
    # The Code patch is TypeScript. Remove its type annotations and scope the
    # IPC to the first-party Obsidian pages before writing the CommonJS module.
    for source, target in (
        ("contents: Electron.WebContents): void", "contents, app, isAppPage)"),
        ("(height: number)", "(height)"),
        ("const appEvents: NodeJS.EventEmitter = app;", "const appEvents = app;"),
        ("const modifiers: NonNullable<Electron.KeyboardInputEvent['modifiers']>", "const modifiers"),
        ("event.senderFrame === contents.mainFrame &&", "event.senderFrame === contents.mainFrame && isAppPage(event.senderFrame.url) &&"),
    ):
        if bridge.count(source.encode()) != 1:
            raise ValueError(f"Unexpected Code input handler: {source}")
        bridge = bridge.replace(source.encode(), target.encode())
    guard = b"event.senderFrame !== contents.mainFrame ||"
    if bridge.count(guard) != 2:
        raise ValueError("Unexpected Code key and wheel IPC handlers")
    bridge = bridge.replace(guard, guard + b" !isAppPage(event.senderFrame.url) ||")
    (app / "bb10-key-bridge.cjs").write_bytes(bridge + b"\nmodule.exports = installBlackBerryKeys;\n")
    shutil.copyfile(PORT / "keyboard-status.cjs", app / "keyboard-status.cjs")
    shutil.copyfile(PORT / "controls-main.cjs", app / "bb10-controls.cjs")


if __name__ == "__main__":
    main()
