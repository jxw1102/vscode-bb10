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

from host_code188 import electron, extract_app, write_task_fixture, setup_debug_project

def configure_berrycore_task(app, root, profile, folder):
    # Simulate the shared tools directory and a previously accepted prompt in
    # this disposable profile. No system or phone tools are used.
    tools = root/'berrycore'
    (tools/'bin').mkdir(parents=True)
    command = tools/'bin/bb-task-tool'
    command.write_text("""#!/bin/sh
set -eu
test "$NATIVE_TOOLS/bin/bb-task-tool" = "$0"
test "$QCONF_OVERRIDE" = task-setting
exec node "$@"
""")
    command.chmod(0o700)
    extension = app/'extensions/cyberberry.berrycore'
    template = extension/'profile.json'
    template.write_text(template.read_text().replace('/accounts/1000/shared/misc/berrycore',str(tools)))
    js = extension/'extension.cjs'
    code = js.read_text()
    start = 'exports.activate = context => {'
    assert code.count(start) == 1
    js.write_text(code.replace(start, "exports.activate = async context => { await context.globalState.update('trustedSharedTools', true);"))
    (profile/'User').mkdir(parents=True,exist_ok=True)
    (profile/'User/settings.json').write_text(json.dumps({'terminal.integrated.defaultProfile.osx':'BerryCore'}))
    tasks = folder/'.vscode/tasks.json'
    config = json.loads(tasks.read_bytes())
    task = config['tasks'][0]
    task['command'] = command.name
    task['options']['env']['QCONF_OVERRIDE'] = 'task-setting'
    tasks.write_text(json.dumps(config))


with tempfile.TemporaryDirectory(dir='/tmp',prefix='bb-local-') as name:
    root = Path(name)
    app = root/'app'
    folder = root/'workspace'
    test = app/'extensions/local.bb-local-check'
    for d in (folder, test, root/'home'):
        d.mkdir(parents=True)
    switches = extract_app(sys.argv[1] if len(sys.argv)>1 else 'out/Code.bar', app)
    if os.getenv('BB10_TEST_PREVIEW_RETRY'):
        from bb10_preview import PRE, adapt_preview, replace_script
        adapt_preview(app)
        def drop_events(html):
            assert html.count("controller.postMessage({ channel: 'version' });") == 1
            start = html.index('const retryWorkerVersion =')
            html = html[:start] + 'let dropped = false;' + html[start:]
            html = html[:start] + html[start:].replace("controller.postMessage({ channel: 'version' });", 'if (dropped) controller.postMessage({ channel: "version" }); else dropped = true;', 1)
            html = html.replace('setInterval(retryWorkerVersion, 2000)', 'setInterval(retryWorkerVersion, 4000)')
            return html.replace("newFrame.addEventListener('load', finishPlaceholder);", '').replace(
                "assertIsDefined(newFrame.contentWindow).addEventListener('DOMContentLoaded', finishPlaceholder, {once:true});", '')
        replace_script(app / PRE, drop_events)
    # Check rendered preview content independently of the extension command.
    package = json.loads((app/'package.json').read_text())
    package['main'] = './preview.cjs'
    (app/'package.json').write_text(json.dumps(package))
    (app/'preview.cjs').write_text(r'''const {app}=require('electron');
const fs=require('node:fs');
if(process.env.BB10_LOCAL_PHASE==='edit') app.once('browser-window-created',(_,win)=>{
  const page=win.webContents;
  const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  (async()=>{
    const loading=process.env.BB10_TEST_PREVIEW_RETRY ? ['Loading text'] : [];
    for(const title of [...loading,'Offline preview','Updated preview','Detached','Reopened preview']){

      while(!page.isDestroyed()){
        const previews=page.mainFrame.frames.filter(frame=>frame.url.startsWith('vscode-webview:'));
        let rendered=title==='Detached' && previews.length===0;
        for(const frame of previews){
          try {
            if(title==='Loading text'){
              // Inspect the sandbox's source from the host, without running scripts inside it.
              if(frame.frames.some(child=>child.url==='about:srcdoc') && await frame.executeJavaScript(`(()=>{
                const loading=document.querySelector('#bb10-markdown-text');
                if(!loading || loading.getAttribute('sandbox')!=='' || !loading.clientHeight)return false;
                const doc=new DOMParser().parseFromString(loading.srcdoc,'text/html');
                return doc.querySelector('h1')?.textContent.trim()==='Offline preview' && !doc.querySelector('img,script,link');
              })()`)){
                console.log('Read-only Markdown heading visible before delayed worker reply');
                rendered=true;
              }
              continue;
            }
            const result=await frame.executeJavaScript(`(()=>{
              if(document.querySelector('#bb10-markdown-text')) return [];
              const doc=document.querySelector('iframe#active-frame')?.contentDocument;
              return [doc?.querySelector('h1')?.textContent,doc?.querySelector('img')?.naturalWidth];
            })()`);
            const expected=title==='Reopened preview'?'Offline preview':title;
            if(result[0]?.trim()===expected && result[1]>0)rendered=true;
          } catch { /* The preview frame is replaced while loading. */ }
        }
        if(rendered){
          fs.writeFileSync(__dirname+'/../'+title,'passed');
          break;
        }
        await wait(100);
      }
    }
  })().catch(error=>{console.error(error);app.exit(1);});
});
require('./out/main');
''')
    (folder/'notes.md').write_text('# Offline preview\n\n![Code](./local%20image.png)\n')
    shutil.copy('packaging/Code-titlebar.png',folder/'local image.png')
    (test/'package.json').write_text(json.dumps(dict(name='bb-local-check',publisher='local',version='0.0.1',
        engines={'vscode':'^1.88.1'})))
    shutil.copy('build/check-offline-188.cjs',test/'check.cjs')
    shutil.copy('build/check-search-editor.cjs',test/'search.cjs')
    shutil.copy('build/check-workspace-task.cjs',test/'task.cjs')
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
require('fs').writeFileSync('result.json',JSON.stringify({total:calculate(20),platform:process.env.BB_DEBUG_PLATFORM,electron:process.versions.electron,exe:process.execPath,version:process.version}));
''')
    (folder/'tsconfig.json').write_text('{"compilerOptions":{"strict":true,"noEmit":true}}')
    (folder/'math.ts').write_text('export function double(n: number) { return n * 2; }\n')
    (folder/'main.ts').write_text('import { double } from "./math";\nconst result = double("2");\n')
    write_task_fixture(folder)
    (folder/".gitignore").write_text("/build input.txt\n/.vscode/tasks.json\n")
    for args in [['init','-q'],['add','.'],['-c','user.name=Test','-c','user.email=test@localhost',
        '-c','commit.gpgsign=false','commit','-qm','Initial']]:
        sp.run(['git',*args],check=True,cwd=folder)
    env = {k:v for k,v in os.environ.items() if k in ('PATH','USER','LANG','TMPDIR','LOGNAME')}
    if os.getenv('BB10_TEST_PREVIEW_RETRY'):
        env['BB10_TEST_PREVIEW_RETRY'] = '1'
    env.update(HOME=str(root/'home'), BB10_LOCAL_FOLDER=str(folder))
    # Match the BB10 node launcher with the host build of the same Electron.
    (root/'bin').mkdir()
    node = root/'bin/node'
    node.write_text('#!/bin/sh\nexport ELECTRON_RUN_AS_NODE=1\nexec '+shlex.quote(str(electron))+' "$@"\n')
    node.chmod(0o700)
    env['PATH']=str(root/'bin')+':'+env['PATH']
    for phase in ('edit','reopen','debug'):
        rules = '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))'
        profile = root/('user-'+phase)
        if phase=='reopen':
            # Exercise QNX task selection in the temporary Mac app. Leave the shell
            # command builder, platform lookup and quoting tables from the BAR intact.
            workbench = app/'out/vs/workbench/workbench.desktop.main.js'
            data = workbench.read_bytes()
            registration = b'case"darwin":P=1;break;case"linux":P=2;break;default:P=D.platform}this._taskService.registerTaskSystem'
            assert data.count(registration) == 1
            workbench.write_bytes(data.replace(registration, registration.replace(b'P=1', b'P=4')))
            write_task_fixture(folder, kind='shell')
            configure_berrycore_task(app, root, profile, folder)
        if phase=='debug':
            workbench.write_bytes(data)
            write_task_fixture(folder)
            (folder/'build input.txt').write_text('status\n  ready\n')
            setup_debug_project(app, folder)
            # The Node inspector communicates with the adapter over loopback.
            rules += '(allow network-outbound (remote tcp "localhost:*"))'
            shutil.copy('build/check-debug-workbench.cjs',test/'check.cjs')
        env['BB10_LOCAL_PHASE']=phase
        result=sp.run(['sandbox-exec','-p',rules,
            electron,*switches,'--user-data-dir='+str(profile),'--extensions-dir='+str(root/'extensions'),
            '--extensionDevelopmentPath='+str(test),'--extensionTestsPath='+str(test/'check.cjs'),
            '--skip-welcome','--skip-release-notes','--disable-updates','--disable-workspace-trust',
            '--disable-telemetry',folder],env=env,timeout=70,stdout=sp.PIPE,
            stderr=sp.STDOUT,text=True,errors='replace')
        print(result.stdout,end='')
        assert 'syncInstalledExtensionWithGallery' not in result.stdout, 'Duplicate VSIX gallery lookup'
        result.check_returncode()
        assert (root/phase).read_text()=='passed'
        if phase in ('edit','reopen'):
            assert (folder/'build input.txt').read_text()=='status\n  ready\n'
        if phase=='debug':
            result_data=json.loads((folder/'result.json').read_text())
            assert Path(result_data['exe']).samefile(electron)
            assert result_data['version']=='v18.18.2'
        assert 'twice(2)' in (folder/'main.ts').read_text()
        assert 'function twice' in (folder/'math.ts').read_text()
        assert sp.check_output(['git','diff','--cached','--name-only'],cwd=folder,text=True).splitlines()==['main.ts','math.ts']
    print('Offline edit, reopen and debug passed across three launches')
