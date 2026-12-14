#!/bin/bash
set -eu
d=$(mktemp -d /tmp/bbscroll.XXXXXX)
trap 'rm -rf "$d"' EXIT
c++ -std=c++17 -I.work/chromium-build/src build/check-scroll-editor.cc -o "$d/gestures"
"$d/gestures" >"$d/deltas"
PYTHONPATH=build python3 - "${1:-out/Code.bar}" "$d/app" <<'PYTHON'
import sys, json, base64, hashlib
from pathlib import Path
from host_code188 import extract_app
app=Path(sys.argv[2])
extract_app(sys.argv[1],app)
# Exercise the packaged QNX-only input listeners under the Mac host.
for file,key in [('base/parts/sandbox/electron-sandbox/preload.js',"String(process.platform) === 'qnx' && window === window.top"),
                 ('code/electron-main/main.js',"String(process.platform)==='qnx')installBlackBerryKeys")]:
    p=app/'out/vs'/file
    s=p.read_text()
    assert s.count(key)==1
    p.write_text(s.replace(key,key.replace("'qnx'","'darwin'")))
# Only the preload is integrity-checked among the two files changed above.
product=app/'product.json'
metadata=json.loads(product.read_bytes())
name='vs/base/parts/sandbox/electron-sandbox/preload.js'
metadata['checksums'][name]=base64.b64encode(hashlib.sha256((app/'out'/name).read_bytes()).digest()).decode().rstrip('=')
product.write_text(json.dumps(metadata))
PYTHON
mkdir -p "$d/user/User"
# Use the BB10 shortcut instead of the Mac Command key.
echo '[{"key":"ctrl+/","command":"editor.action.commentLine","when":"editorTextFocus"}]' >"$d/user/User/keybindings.json"
mkdir "$d/test"
echo '{"name":"bb10-scroll-test","publisher":"local","engines":{"vscode":"^1.88.1"},"version":"0.0.1"}' >"$d/test/package.json"
node -e 'const fs=require("fs"), file=process.argv[1], pkg=require(file); pkg.main="./scroll.cjs"; fs.writeFileSync(file, JSON.stringify(pkg))' "$d/app/package.json"
cat >"$d/app/scroll.cjs" <<'JS'
const {app} = require('electron');
const fs = require('fs');
const wait = ms=>new Promise(resolve=>setTimeout(resolve,ms));
app.once('browser-window-created',async (_,win)=>{
  const page=win.webContents;
  win.setSize(720,720);
  const values=fs.readFileSync(__dirname+'/../deltas','utf8').trim().split(/\s+/).map(Number);
  for (const step of [0,2,1,3]) {
    const file=__dirname+'/../send'+step;
    while(!fs.existsSync(file)) await wait(50);
    win.focus();
    const point=await page.executeJavaScript(`(()=>{
      if (!window.wheels) {
        window.wheels=[];
        window.addEventListener('wheel',e=>window.wheels.push([e.deltaY,e.wheelDeltaY]),true);
      }
      const view=Array.from(document.querySelectorAll('.monaco-editor .overflow-guard')).find(e=>e.clientHeight>100);
      const r=view.getBoundingClientRect();
      return {x:Math.round(r.left+r.width/2),y:Math.round(r.top+r.height/2)};
    })()`);
    page.sendInputEvent({type:'mouseMove',...point});
    await wait(60);
    page.sendInputEvent({type:'mouseWheel',...point,deltaX:0,deltaY:values[step],hasPreciseScrollingDeltas:true});
    await wait(350);
    const received = await page.executeJavaScript('window.wheels.shift()');
    if (!received || received[0] !== -values[step] || received[1] !== 0) {
      console.error('Expected pixel movement with zero legacy ticks', received);
      app.exit(1);
    }
  }
  while(!fs.existsSync(__dirname+'/../shortcut')) await wait(50);
  win.focus();
  for(const [zoom,height] of [[1,180],[1.2,180],[1,0]]) {
    page.setZoomFactor(zoom);
    if(zoom===1) app.emit('bb10-keyboard-height',height);
    await wait(350);
    const layout=await page.executeJavaScript(`(()=>{
      const bar=document.querySelector('#bb10-keybar');
      const status=document.querySelector('.part.statusbar').getBoundingClientRect();
      const last=bar.lastElementChild.getBoundingClientRect();
      return {width:innerWidth,gap:bar.getBoundingClientRect().top-status.bottom,
        clearance:innerHeight-last.bottom,overflow:bar.scrollWidth-bar.clientWidth};
    })()`);
    console.log('Workbench layout',JSON.stringify(layout));
    if(Math.abs(layout.gap)>2 || Math.abs(layout.clearance*zoom-height)>2 ||
       (layout.width>=600 && layout.overflow>0)) {
      console.error('Status bar, control strip or keyboard misaligned');
      app.exit(1);
      return;
    }
  }
  const ctrl=await page.executeJavaScript(`(()=>{
    const r=document.querySelector('#bb10-keybar button').getBoundingClientRect();
    return {x:Math.floor(r.x+r.width/2),y:Math.floor(r.y+r.height/2)};
  })()`);
  for(const type of ['mouseDown','mouseUp']) page.sendInputEvent({type,...ctrl,button:'left',clickCount:1});
  await wait(100);
  for(const type of ['keyDown','keyUp']) page.sendInputEvent({type,keyCode:'/'});
});
setTimeout(()=>app.exit(2),25000);
require('./out/main');
JS
cat >"$d/test/check.cjs" <<'JS'
const vscode=require('vscode'), fs=require('fs'), assert=require('assert/strict');
exports.run=async()=>{
  const doc=await vscode.workspace.openTextDocument({language:'javascript',content:Array.from({length:500},(_,i)=>'line '+i).join('\n')});
  const editor=await vscode.window.showTextDocument(doc);
  const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  await wait(700);
  const top=()=>editor.visibleRanges[0].start.line;
  const lines=[top()];
  for(const step of [0,2,1,3]){
    fs.writeFileSync(__dirname+'/../send'+step,'');
    await wait(850);
    lines.push(top());
  }
  console.log('Editor first visible lines',JSON.stringify(lines));
  assert(lines[1]>lines[0] && lines[2]<lines[1] && lines[3]>lines[2] && lines[4]<lines[3]);
  assert.equal(editor.selection.active.line,0);
  fs.writeFileSync(__dirname+'/../shortcut','');
  for(let i=0;i<60 && doc.lineAt(0).text==='line 0';i++) await wait(100);
  assert.equal(doc.lineAt(0).text,'// line 0');
  console.log('Control strip Ctrl+/ toggled a JavaScript comment');
  fs.writeFileSync(__dirname+'/../passed','');
};
JS
.work/host-electron/Electron.app/Contents/MacOS/Electron --app="$d/app" --user-data-dir="$d/user" --extensions-dir="$d/extensions" --extensionDevelopmentPath="$d/test" --extensionTestsPath="$d/test/check.cjs" --skip-welcome --skip-release-notes --disable-updates --disable-workspace-trust --disable-telemetry
test -e "$d/passed"
