#!/bin/bash
set -eu
d=$(mktemp -d /tmp/bbscroll.XXXXXX)
trap 'rm -rf "$d"' EXIT
c++ -std=c++17 -I.work/chromium-build/src build/check-scroll-editor.cc -o "$d/gestures"
"$d/gestures" >"$d/deltas"
cp -cR .work/CodeOSS-qnx-app "$d/app"
unzip -p "${1:-out/Code.bar}" native/runtime/resources/app/out/vs/workbench/workbench.desktop.main.js >"$d/app/out/vs/workbench/workbench.desktop.main.js"
node -e 'const fs=require("fs"), file=process.argv[1]+"/product.json", pkg=require(file), name="vs/workbench/workbench.desktop.main.js"; pkg.checksums[name]=require("crypto").createHash("sha256").update(fs.readFileSync(process.argv[1]+"/out/"+name)).digest("base64").replace(/=+$/,""); fs.writeFileSync(file, JSON.stringify(pkg))' "$d/app"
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
});
setTimeout(()=>app.exit(2),25000);
require('./out/main');
JS
cat >"$d/test/check.cjs" <<'JS'
const vscode=require('vscode'), fs=require('fs'), assert=require('assert/strict');
exports.run=async()=>{
  const doc=await vscode.workspace.openTextDocument({content:Array.from({length:500},(_,i)=>'line '+i).join('\n')});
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
  fs.writeFileSync(__dirname+'/../passed','');
};
JS
.work/host-electron/Electron.app/Contents/MacOS/Electron "$d/app" --user-data-dir="$d/user" --extensions-dir="$d/extensions" --extensionDevelopmentPath="$d/test" --extensionTestsPath="$d/test/check.cjs" --skip-welcome --skip-release-notes --disable-updates --disable-workspace-trust --disable-telemetry
test -e "$d/passed"
