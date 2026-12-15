"""Remove the desktop updater from the pinned 1.5.12 sources during staging."""
from pathlib import Path
import sys

app, editor = map(Path, sys.argv[1:])


def cut(source, start, end, replacement=''):
    # Match exactly one start and the next boundary in the pinned bundle.
    if source.count(start) != 1:
        raise ValueError(f'Unexpected Obsidian source at {start!r}')
    first = source.index(start)
    last = source.index(end, first + len(start))
    return source[:first] + replacement + source[last:]


# Drop the bootstrap's update ID, downloader, and version selection helpers.
entry = app / 'main.js'
s = entry.read_text()
s = cut(s, 'let zlib =', 'let electron =')
s = cut(s, 'let updateEvents =', 'let APP_PATH =')
s = cut(s, 'let currentBaseVersion =', 'let dataPath =')
s = cut(s, 'let idFile =', 'function loadApp(')
s = cut(s, 'function extractVersion(', '// Source: https://github.com/electron/')
s = cut(s, "// Don't emit errors for updater", 'console.error(')
s = s.replace('protocol, net, remote', 'protocol, remote').replace('fn(asarPath, updateEvents)', 'fn(asarPath)')
entry.write_text(s)

# Remove update event listeners and IPC endpoints inside the desktop app.
main = editor / 'main.js'
s = main.read_text()
s = cut(s, 'let C="",A=!1;f.on("update-manual-required"', 'let F=o.app.getPath')
s = cut(s, ',b.insider&&f.emit(', ';let Q=b.frame')
s = cut(s, 'b.updateDisabled&&(f.emit("disable",!0),console.log("Updates disabled.")),', 'b.disableGpu')
s = cut(s, 'o.ipcMain.on("update",', 'o.ipcMain.on("disable-gpu"')
s = cut(s, 'o.ipcMain.on("insider-build",', 'o.ipcMain.on("frame"')
main.write_text(s)

# Keep the localized version row and all unrelated settings. Strip the
# insider diagnostic and startup notice timer as well as manual checks.
renderer = editor / 'app.js'
s = renderer.read_text()
s = cut(s, 'zt.isDesktopApp&&(l="",jt((function(e){l=e.ipcRenderer.sendSync("insider-build"', '[2,t]')
s = cut(s, 't=function(){var e=zf.setting.about.labelUnknownVersion()', '[3,3]):[3,1];case 1:return $I?',
        's=this.app,l=s.setting,c=s.account,zt.isDesktopApp?('
        'new HF(e).setName(x1.labelApp()).setHeading(),'
        'new HF(e).setName(x1.labelCurrentVersion()+"v"+g6),')
s = cut(s, 'c=!1,u=function(){c||(c=!0,new hF(createFragment', 'kR(null!==(n=localStorage.getItem("most-recently-installed-version")')
renderer.write_text(s)

for path in (entry, main, renderer):
    source = path.read_text()
    for marker in ('queueUpdate', 'updateEvents', '"check-update"', '"disable-update"',
                   '"insider-build"', '"update-manual-required"', '"update-downloaded"'):
        if marker in source:
            raise ValueError(f'Unexpected updater reference {marker} in {path}')
