"""Extract the BB10 workbench for tests using the macOS Electron 28 host."""
import json
from pathlib import Path
import shutil
import zipfile

prefix = 'native/runtime/resources/app/'
host = Path('.work/CodeOSS-qnx-app')
electron = Path('.work/host-electron/Electron.app/Contents/MacOS/Electron').resolve()


def extract_app(bar_path, app):
    with zipfile.ZipFile(bar_path) as bar:
        assert json.loads(bar.read(prefix+'package.json'))['version']=='1.88.1'
        launcher = bar.read('native/launcher')
        switches = ['--force-disable-user-env','--no-sandbox','--in-process-gpu']
        assert b'--disable-threaded-compositing' not in launcher
        for switch in switches:
            assert switch.encode()+b'\0' in launcher, switch
        native = []
        for member in bar.infolist():
            if not member.filename.startswith(prefix) or member.is_dir():
                continue
            relative = member.filename[len(prefix):]
            path = app/relative
            assert path.resolve().is_relative_to(app.resolve())
            path.parent.mkdir(parents=True,exist_ok=True)
            data = bar.read(member)
            if data.startswith(b'\x7fELF'):
                assert relative.startswith('node_modules.asar.unpacked/')
                native.append(relative)
                shutil.copy2(host/relative,path)
            else:
                path.write_bytes(data)
        keymap = 'node_modules.asar.unpacked/native-keymap/build/Release/keymapping.node'
        (app/keymap).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(host/keymap,app/keymap)
        helper = 'node_modules.asar.unpacked/node-pty/build/Release/spawn-helper'
        shutil.copy2(host/helper,app/helper)
        print('Loaded Code 1.88.1 from BAR with',len(native),'Mac native replacements and Mac keyboard and PTY helpers',flush=True)
    return switches
