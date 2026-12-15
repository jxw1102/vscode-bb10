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
        canvas = '--disable-features=CanvasFreeMemoryWhenHidden'
        if canvas.encode()+b'\0' in launcher:
            switches.append(canvas)
        assert b'--disable-threaded-compositing' not in launcher
        for extra in ['--enable-features=NonBlockingCommit', '--num-raster-threads=2',
                      '--disable-gpu', '--disable-gpu-compositing',
                      '--disable-accelerated-2d-canvas']:
            if extra.encode()+b'\0' in launcher:
                switches.append(extra)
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
    # A positional app path also becomes a Code workspace folder. This breaks
    # SSH on restart when Code restores the extra folder without its authority.
    return ['--app='+str(app), *switches]


def write_task_fixture(folder, command='node', kind='process'):
    """Controlled workspace with paths containing spaces and a repairable error."""
    config = folder/'.vscode'
    config.mkdir(exist_ok=True)
    (folder/'build input.txt').write_text('status\n  wrong\n')
    (config/'project check.js').write_text("""const fs = require('fs');
const path = require('path');
const input = process.argv[2];
const real = fs.realpathSync;
if (real(input) !== real(path.join(process.cwd(), 'build input.txt'))) process.exit(2);
if (real(process.env.BB_TASK_FOLDER) !== real(process.cwd())) process.exit(3);
if (process.env.BB_TASK_REMOTE === 'yes') {
    if (process.env.BB10_TEST_SERVER !== 'loopback' || process.versions.electron) process.exit(4);
} else if (process.versions.electron !== '28.2.0') process.exit(5);
if (fs.readFileSync(input,'utf8').trimEnd().endsWith('  wrong')) {
    console.error('build input.txt:2:3: Expected ready');
    process.exitCode = 1;
}
""")
    matcher = dict(owner='bb-project', source='Project check', fileLocation=['relative', '${workspaceFolder}'],
                   pattern=dict(regexp=r'^(.+):(\d+):(\d+): (.+)$',file=1,line=2,column=3,message=4))
    task = dict(label='Check project',type=kind,command=str(command),
                args=['${workspaceFolder}/.vscode/project check.js','${workspaceFolder}/build input.txt'],
                options=dict(cwd='${workspaceFolder}',env=dict(BB_TASK_FOLDER='${workspaceFolder}',
                        BB_TASK_REMOTE='yes' if command != 'node' else 'no')),
                group='build',problemMatcher=matcher,presentation=dict(reveal='never',panel='dedicated'))
    if kind == 'shell':
        task['options']['shell'] = dict(executable='/bin/sh',args=['-c'])
    (config/'tasks.json').write_text(json.dumps(dict(version='2.0.0',tasks=[task])))


def setup_debug_project(app, folder, runtime=None):
    """Run the same launch.json on a simulated QNX client and a real Mac server."""
    # Override only the local resolver's platform predicates. The remote
    # extension host must select its own settings before the UI resolves inputs.
    for name, platform, obj in [('workbench.desktop.main.js', 'D', 'u'),
                                ('api/node/extensionHostProcess.js', 'R', 'o')]:
        script = app/'out/vs/workbench'/name
        data = script.read_bytes()
        for flag, prop, value in [('isMacintosh', 'osx', 'false'), ('isQNX', 'qnx', 'true')]:
            key = f'{platform}.{flag}&&{obj}.{prop}'.encode()
            assert data.count(key) == 1
            data = data.replace(key, f'{value}&&{obj}.{prop}'.encode())
        script.write_bytes(data)
    config = folder/'.vscode'
    config.mkdir(exist_ok=True)
    launch = dict(type='node', name='Calculation', request='launch',
                  program='${workspaceFolder}/calculate.js', cwd='${workspaceFolder}',
                  console='internalConsole', sourceMaps=False, autoAttachChildProcesses=False,
                  preLaunchTask='Check project',
                  qnx=dict(env=dict(BB_DEBUG_PLATFORM='qnx')),
                  osx=dict(env=dict(BB_DEBUG_PLATFORM='osx')))
    if runtime:
        launch['runtimeExecutable'] = str(runtime)
    (config/'launch.json').write_text(json.dumps(dict(version='0.2.0', configurations=[launch])))
