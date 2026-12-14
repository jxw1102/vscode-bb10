"""Verify Code keeps tabs, splits and workspace replacement in one Electron window."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from host_code188 import electron, extract_app
from bb10_window import adapt_window

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('bar', nargs='?', default='out/Code.bar')
parser.add_argument('--stage', action='store_true')
args = parser.parse_args()
with tempfile.TemporaryDirectory(dir='/tmp',prefix='bb-window-') as name:
    root = Path(name)
    app = root/'app'
    switches = extract_app(args.bar,app)
    if args.stage:
        adapt_window(app)
        adapt_window(app)
    for suffix in ('.js', '.nls.js'):
        data = (app / ('out/vs/workbench/workbench.desktop.main'+suffix)).read_bytes()
        assert b'Copy Editor into New Split' in data
        assert b'Move Editor Group into New Window' not in data
    for folder in ('first','second'):
        (root/folder).mkdir()
        for filename in ('one.txt','two.txt'):
            (root/folder/filename).write_text(folder)
    profile = root/'profile/User'
    profile.mkdir(parents=True)
    (profile/'settings.json').write_text(json.dumps({'window.openFoldersInNewWindow':'on',
        'window.openFilesInNewWindow':'on','window.restoreWindows':'preserve'}))
    (app/'single.cjs').write_text(r'''const {app}=require('electron');
const fs=require('node:fs');
app.on('browser-window-created',(_,win)=>{
  fs.appendFileSync(__dirname+'/../windows',String(win.id)+'\n');
});
require('./out/main');
''')
    package=json.loads((app/'package.json').read_text())
    package['main']='./single.cjs'
    (app/'package.json').write_text(json.dumps(package))
    ext=app/'extensions/local.bb10-single'
    ext.mkdir()
    (ext/'package.json').write_text(json.dumps(dict(name='bb10-single',publisher='local',version='0.0.1',
        engines={'vscode':'^1.88.1'},extensionKind=['ui'],main='./startup.cjs',
        activationEvents=['onStartupFinished'])))
    (ext/'startup.cjs').write_text(r'''const vscode=require('vscode');
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
exports.activate=()=>setImmediate(async()=>{
  const command=vscode.commands.executeCommand;
  const root=path.dirname(vscode.env.appRoot);
  const marker=path.join(root,'passed');
  try{
    const folder=vscode.workspace.workspaceFolders[0].uri;
    if(path.basename(folder.fsPath)==='first'){
      assert(!fs.existsSync(marker));
      for(const file of ['one.txt','two.txt']){
        const doc=await vscode.workspace.openTextDocument(vscode.Uri.joinPath(folder,file));
        await vscode.window.showTextDocument(doc,{preview:false});
      }
      const groups=vscode.window.tabGroups;
      assert.equal(groups.activeTabGroup.tabs.length,2);
      await command('workbench.action.copyEditorToNewWindow');
      for(let i=0;i<50&&groups.all.length!==2;i++)await new Promise(r=>setTimeout(r,50));
      assert.equal(groups.all.length,2);
      assert.equal(groups.all.reduce((sum,g)=>sum+g.tabs.length,0),3);
      fs.writeFileSync(marker,'split');
      await command('vscode.openFolder',vscode.Uri.file(path.join(root,'second')),true);
      return;
    }
    assert.equal(path.basename(folder.fsPath),'second');
    const before=fs.readFileSync(marker,'utf8');
    assert(['split','switched'].includes(before));
    fs.writeFileSync(marker,before==='split'?'switched':'restored');
  }catch(e){fs.writeFileSync(marker,String(e.stack||e));}
  await command('workbench.action.quit');
});
''')
    for count,phase in enumerate(['switched','restored'],1):
        subprocess.run([electron,*switches,'--user-data-dir='+str(root/'profile'),
            '--extensions-dir='+str(root/'extensions'),'--disable-updates','--disable-telemetry',
            '--skip-welcome','--skip-release-notes','--disable-workspace-trust',
            *([root/'first'] if count==1 else [])],check=True,timeout=45)
        result=(root/'passed').read_text()
        assert result==phase,result
        windows=(root/'windows').read_text().splitlines()
        assert len(windows)==count,windows
        print(phase,'with one Electron window per launch',flush=True)
