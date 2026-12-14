"""Run Code's packaged JS on Mac Electron 28, denying outbound IP to the test process tree."""
import json
import os
from pathlib import Path
import shutil
import shlex
import subprocess as sp
import sys
import tempfile
import zipfile

prefix = 'native/runtime/resources/app/'
host = Path('.work/CodeOSS-qnx-app')
electron = Path('.work/host-electron/Electron.app/Contents/MacOS/Electron').resolve()
with tempfile.TemporaryDirectory(dir='/tmp',prefix='bb-local-') as name:
    root = Path(name)
    app = root/'app'
    folder = root/'workspace'
    test = app/'extensions/local.bb-local-check'
    for d in (folder, test, root/'home'):
        d.mkdir(parents=True)
    with zipfile.ZipFile(sys.argv[1] if len(sys.argv)>1 else 'out/Code.bar') as bar:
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
    (test/'package.json').write_text(json.dumps(dict(name='bb-local-check',publisher='local',version='0.0.1',
        engines={'vscode':'^1.88.1'})))
    shutil.copy('build/check-offline-188.cjs',test/'check.cjs')
    # Generate a universal local extension. No registry or npm access is needed.
    manifest = dict(name='local-lines', publisher='bbfixture', version='1.0.0',
                    engines={'vscode':'^1.88.1'}, main='./extension.js',
                    contributes={'commands':[{'command':'bbfixture.lines','title':'Count Project Lines'}]})
    with zipfile.ZipFile(root/'Local Lines.vsix','w',zipfile.ZIP_DEFLATED) as vsix:
        vsix.writestr('extension/package.json',json.dumps(manifest))
        vsix.writestr('extension/extension.js',"""const vscode = require('vscode');
exports.activate = context => {
  context.subscriptions.push(vscode.commands.registerCommand('bbfixture.lines', async uri => {
    const doc = await vscode.workspace.openTextDocument(uri);
    return doc.getText().split(/\\r?\\n/).filter(line=>line.trim()).length;
  }));
};
""")
        vsix.writestr('extension.vsixmanifest', """<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
<Metadata><Identity Id="local-lines" Version="1.0.0" Publisher="bbfixture"/>
<DisplayName>Local Lines</DisplayName><Description>Count nonempty lines</Description></Metadata>
<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
<Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json"/></Assets>
</PackageManifest>""")
        vsix.writestr('[Content_Types].xml', """<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="json" ContentType="application/json"/><Default Extension="js" ContentType="application/javascript"/>
<Default Extension="vsixmanifest" ContentType="text/xml"/></Types>""")
    (folder/'calculate.js').write_text('''function calculate(input) {
  const subtotal = input * 2;
  const total = subtotal + 2;
  return total;
}
require('fs').writeFileSync('result.json',JSON.stringify({total:calculate(20),electron:process.versions.electron,exe:process.execPath,version:process.version}));
''')
    (folder/'tsconfig.json').write_text('{"compilerOptions":{"strict":true,"noEmit":true}}')
    (folder/'math.ts').write_text('export function double(n: number) { return n * 2; }\n')
    (folder/'main.ts').write_text('import { double } from "./math";\nconst result = double("2");\n')
    for args in [['init','-q'],['add','.'],['-c','user.name=Test','-c','user.email=test@localhost',
        '-c','commit.gpgsign=false','commit','-qm','Initial']]:
        sp.run(['git',*args],check=True,cwd=folder)
    env = {k:v for k,v in os.environ.items() if k in ('PATH','USER','LANG','TMPDIR','LOGNAME')}
    env.update(HOME=str(root/'home'), BB10_LOCAL_FOLDER=str(folder))
    # Match the BB10 node launcher with the host build of the same Electron.
    (root/'bin').mkdir()
    node = root/'bin/node'
    node.write_text('#!/bin/sh\nexport ELECTRON_RUN_AS_NODE=1\nexec '+shlex.quote(str(electron))+' "$@"\n')
    node.chmod(0o700)
    env['PATH']=str(root/'bin')+':'+env['PATH']
    for phase in ('edit','reopen','debug'):
        rules = '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))'
        if phase=='debug':
            # The Node inspector communicates with the adapter over loopback.
            rules += '(allow network-outbound (remote tcp "localhost:*"))'
            shutil.copy('build/check-debug-workbench.cjs',test/'check.cjs')
        env['BB10_LOCAL_PHASE']=phase
        profile = root/('user-'+phase)
        result=sp.run(['sandbox-exec','-p',rules,
            electron,app,*switches,'--user-data-dir='+str(profile),'--extensions-dir='+str(root/'extensions'),
            '--extensionDevelopmentPath='+str(test),'--extensionTestsPath='+str(test/'check.cjs'),
            '--skip-welcome','--skip-release-notes','--disable-updates','--disable-workspace-trust',
            '--disable-telemetry',folder],env=env,timeout=70,stdout=sp.PIPE,
            stderr=sp.STDOUT,text=True,errors='replace')
        print(result.stdout,end='')
        assert 'syncInstalledExtensionWithGallery' not in result.stdout, 'Duplicate VSIX gallery lookup'
        result.check_returncode()
        assert (root/phase).read_text()=='passed'
        if phase=='debug':
            result_data=json.loads((folder/'result.json').read_text())
            assert Path(result_data['exe']).samefile(electron)
            assert result_data['version']=='v18.18.2'
        assert 'twice(2)' in (folder/'main.ts').read_text()
        assert 'function twice' in (folder/'math.ts').read_text()
        assert sp.check_output(['git','diff','--cached','--name-only'],cwd=folder,text=True).splitlines()==['main.ts','math.ts']
    print('Offline edit, reopen and debug passed across three launches')
