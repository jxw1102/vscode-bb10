// Run the packaged input path against a stalled animation callback in Electron 28.
const {app, BrowserWindow} = require('electron');
const {execFileSync} = require('node:child_process');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'bb10-frame-'));
app.setPath('userData', dir);
const bar = process.argv[2] || path.resolve(__dirname, '../out/Code.bar');
const src = execFileSync('unzip', ['-p',bar,'native/runtime/resources/app/out/vs/base/parts/sandbox/electron-sandbox/preload.js'], {encoding:'utf8'});
const start = src.indexOf('function observeWorkbenchInput(');
const end = src.indexOf('let keyboardHeight = 0;', start);
assert(start > 0 && end > start);
const preload = path.join(dir,'preload.js');
// Hold a single callback. A native recovery request releases it to the real
// animation loop. The QNX compositor itself is exercised only on the phone.
fs.writeFileSync(preload, `
const {ipcRenderer:o} = require('electron');
const animate = window.requestAnimationFrame.bind(window);
let pending;
const requestAnimationFrame = callback => { pending = callback; };
const t = {recoverQnxFrame() {
    o.send('test:recovery');
    animate(pending);
    return true;
}};
` + src.slice(start,end));
app.whenReady().then(async () => {
    assert.equal(process.versions.electron, '28.2.0');
    const win = new BrowserWindow({width:720,height:720,show:false,webPreferences:{preload,backgroundThrottling:false}});
    const wc = win.webContents;
    const reports = [];
    wc.on('ipc-message', (event, name, ...args) => reports.push([name,...args]));
    await win.loadURL('data:text/html,<textarea>unsaved</textarea>');
    const pid = wc.getOSProcessId();
    await wc.executeJavaScript('document.querySelector("textarea").value="local draft";true');
    for (const type of ['mouseDown','mouseUp']) wc.sendInputEvent({type,button:'left',x:200,y:90,clickCount:1});
    for (let n=0; n<65 && reports.length<3; ++n) await new Promise(resolve=>setTimeout(resolve,100));
    assert.deepEqual(reports[0],['bb10:paint',1,0,-1]);
    assert.deepEqual(reports[1],['test:recovery']);
    assert.deepEqual(reports[2].slice(0,3),['bb10:paint',1,1]);
    assert.equal(wc.getOSProcessId(),pid);
    assert.equal(await wc.executeJavaScript('document.querySelector("textarea").value'),'local draft');
    console.log('Packaged renderer requested recovery and resumed animation with the same renderer and draft');
    win.destroy();
    app.quit();
}).catch(e=>{console.error(e);app.exit(1);});
app.on('quit',()=>fs.rmSync(dir,{recursive:true,force:true}));
