#!/bin/bash
set -eu
d=$(mktemp -d /tmp/bbterminal.XXXXXX)
trap 'rm -rf "$d"' EXIT
cp -cR .work/CodeOSS-qnx-app "$d/app"
unzip -q "${1:-out/Code.bar}" 'native/runtime/resources/app/extensions/cyberberry.berrycore/*' -d "$d"
provider="$d/native/runtime/resources/app/extensions/cyberberry.berrycore"
cmp "$provider/profile.json" ports/code-oss-1.88.1/berrycore-profile.json
cmp "$provider/extension.cjs" ports/code-oss-1.88.1/berrycore/extension.cjs
cmp "$provider/package.json" ports/code-oss-1.88.1/berrycore/package.json
mv "$provider" "$d/app/extensions/"
unzip -p "${1:-out/Code.bar}" native/runtime/resources/app/out/vs/workbench/workbench.desktop.main.js >"$d/app/out/vs/workbench/workbench.desktop.main.js"
unzip -p "${1:-out/Code.bar}" native/runtime/resources/app/product.json >"$d/app/product.json"
mkdir -p "$d/test" "$d/folder" "$d/user/User"
echo '{"name":"bb10-profile-test","publisher":"local","engines":{"vscode":"^1.88.1"},"version":"0.0.1"}' >"$d/test/package.json"
if [ "${2:-}" = picker ]; then
  cat >"$d/app/select.cjs" <<'JS'
const {app} = require('electron');
app.once('browser-window-created',async (_, win)=>{
  for (let i=0;i<100;i++) {
    await new Promise(resolve=>setTimeout(resolve,100));
    const point = await win.webContents.executeJavaScript(`(() => {
      for (const row of document.querySelectorAll('.quick-input-widget .monaco-list-row')) {
        const rect = row.getBoundingClientRect();
        if (rect.height && row.textContent.includes('BerryCore'))
          return {x:Math.round(rect.left+45),y:Math.round(rect.top+rect.height/2)};
      }
    })()`);
    if (point) {
      win.focus();
      for(const type of ['mouseDown','mouseUp']) win.webContents.sendInputEvent({...point,type,button:'left',clickCount:1});
      return;
    }
  }
  console.error('BerryCore was missing from Select Default Profile');
  app.exit(1);
});
require('./out/main');
JS
  node -e 'const fs=require("fs"), file=process.argv[1], pkg=require(file); pkg.main="./select.cjs"; fs.writeFileSync(file, JSON.stringify(pkg))' "$d/app/package.json"
else
  echo '{"terminal.integrated.defaultProfile.osx":"BerryCore"}' >"$d/user/User/settings.json"
fi
cat >"$d/test/check.cjs" <<'JS'
const vscode = require('vscode');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
exports.run = async () => {
  const berry = vscode.extensions.getExtension('cyberberry.berrycore');
  assert(berry);
  assert(!berry.isActive);
  assert.equal(vscode.workspace.workspaceFolders.length,1);
  if (process.env.BB10_PROFILE_TEST === 'picker') {
    await vscode.commands.executeCommand('workbench.action.terminal.selectDefaultShell');
    for(let i=0;i<50 && vscode.workspace.getConfiguration('terminal.integrated').get('defaultProfile.osx')!=='BerryCore';i++)
      await new Promise(resolve=>setTimeout(resolve,100));
  }
  assert.equal(vscode.workspace.getConfiguration("terminal.integrated").get("defaultProfile.osx"),"BerryCore");

  const marker = path.join(path.dirname(vscode.env.appRoot),'shell-ok');

  await Promise.race([vscode.commands.executeCommand('workbench.action.terminal.new'),new Promise((_,reject)=>setTimeout(()=>reject(new Error('Terminal startup timeout, active='+berry.isActive+', terminals='+vscode.window.terminals.length)),12000))]);
  assert(berry.isActive, 'Code did not activate the profile');
  const shell = vscode.window.terminals.find(t => t.name === 'sh');
  assert(shell,'No fallback shell');
  try {
    shell.sendText('test -z "$NATIVE_TOOLS" && echo ready > "' + marker + '"');
    for(let i=0;i<80 && !fs.existsSync(marker);i++) await new Promise(resolve=>setTimeout(resolve,125));
    assert.equal(fs.readFileSync(marker,'utf8').trim(),'ready');
    console.log('Code 1.88.1 loaded BerryCore on demand and opened sh without shared tools');
  } finally {shell.dispose();}
};
JS
BB10_PROFILE_TEST="${2:-}" .work/host-electron/Electron.app/Contents/MacOS/Electron --app="$d/app" --user-data-dir="$d/user" --extensions-dir="$d/extensions" --extensionDevelopmentPath="$d/test" --extensionTestsPath="$d/test/check.cjs" --skip-welcome --skip-release-notes --disable-updates --disable-workspace-trust --disable-telemetry "$d/folder"
test -e "$d/shell-ok"
