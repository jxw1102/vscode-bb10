"""Exercise Welcome and both Help commands in a clean Electron 28 window."""
from pathlib import Path
import argparse
import os
import json
import subprocess
import tempfile
from host_code188 import electron, extract_app
from bb10_help import adapt_help
from bb10_window import adapt_window

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('bar', nargs='?', default='out/Code.bar')
parser.add_argument('--stage-build', type=int, help='Apply packaging changes before testing an earlier archive')
args = parser.parse_args()
with tempfile.TemporaryDirectory(dir='/tmp',prefix='bb-help-') as name:
    root = Path(name)
    app = root/'app'
    switches = extract_app(args.bar,app)
    if args.stage_build:
        adapt_window(app)
        adapt_help(app,args.stage_build)
    build = json.loads((app/'product.json').read_text())['bb10Build']
    package = json.loads((app/'package.json').read_text())
    package['main'] = './help.cjs'
    (app/'package.json').write_text(json.dumps(package))
    profile=root/'profile/User'
    profile.mkdir(parents=True)
    (profile/'keybindings.json').write_text(json.dumps([
        {'key':'f6','command':'workbench.action.showAboutDialog'},
        {'key':'f7','command':'workbench.action.openLicenseUrl'}]))
    (app/'help.cjs').write_text(r'''const {app,shell}=require('electron');
const links=[];
shell.openExternal=async url=>{links.push(url);if(links.length===1)throw Error('Rejected by Navigator')};
const fs=require('node:fs');
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
app.once('browser-window-created',(_,win)=>{
  (async()=>{
    const page=win.webContents;
    await new Promise(resolve=>page.once('did-finish-load',resolve));
    win.setContentSize(720,720);
    win.focus();
    const js=code=>page.executeJavaScript(code);
    async function until(condition){
      for(let i=0;i<100;i++){
        if(await js(condition))return;
        await wait(100);
      }
      console.log(await js('document.body.innerText.slice(0,800)'));
      throw Error('Condition failed: '+condition);
    }
    function key(keyCode){
      for(const type of ['keyDown','keyUp'])page.sendInputEvent({type,keyCode});
    }
    await until(`document.querySelector('#showOnStartup')?.getAttribute('aria-checked')==='true'`);
    console.log('Welcome opened with Show welcome page on startup checked');
    key('F6');
    await until(`document.querySelector('.monaco-dialog-box')?.innerText.includes('1.88.1 (BlackBerry 10, build BUILD_ID)')`);
    await until("document.querySelector('.monaco-dialog-box').innerText.includes('Electron: 28.2.0')");
    console.log('About shows Code version and BB10 build');
    const url='https://www.patreon.com/cw/CyberBerry';
    const credit=`document.querySelector('.monaco-dialog-box a[href="${url}"]')`;
    await until(`${credit}?.querySelector('img')?.naturalWidth===1080 && ${credit}.innerText.includes('CyberBerry')`);
    await wait(150);
    fs.writeFileSync(process.env.BB10_ABOUT_SHOT,(await page.capturePage()).toPNG());
    const [x,y]=await js(`(()=>{const b=${credit}.getBoundingClientRect();return [Math.round(b.x+18),Math.round(b.y+18)]})()`);
    for(const type of ['mouseMove','mouseDown','mouseUp'])page.sendInputEvent({type,x,y,button:'left',clickCount:1});
    await until("document.querySelector('.monaco-dialog-box').innerText.includes('Could not open BlackBerry Browser')");
    await js(credit+'.click()');
    await wait(300);
    require('node:assert/strict').deepEqual(links,[url,url]);
    console.log('Offline CyberBerry icon, Patreon target, rejection feedback and retry passed');
    key('Escape');
    await until("!document.querySelector('.monaco-dialog-box')");
    key('F7');
    await until(`document.querySelector('.tab.active')?.innerText.includes('Code-Licenses.txt')`);
    await until(`document.querySelector('.monaco-editor .view-lines')?.textContent.replaceAll('\\u00a0',' ').includes('Microsoft Corporation')`);
    key('F7');
    await wait(500);
    await until(`[...document.querySelectorAll('.tab')].filter(e=>e.innerText.includes('Code-Licenses.txt')).length===1`);
    console.log('View License opened a single local editor');
    fs.writeFileSync(__dirname+'/../passed','passed');
    app.quit();
  })().catch(error=>{console.error(error);app.exit(1);});
});
setTimeout(()=>app.exit(2),45000);
require('./out/main');
'''.replace('BUILD_ID',str(build)))
    subprocess.run([electron,*switches,'--user-data-dir='+str(root/'profile'),
        '--extensions-dir='+str(root/'extensions'),'--disable-updates','--disable-telemetry',
        '--skip-release-notes','--disable-workspace-trust'],env={**os.environ,'BB10_ABOUT_SHOT':str(Path('out/about55.png').resolve())},
        check=True,timeout=60)
    assert (root/'passed').read_text()=='passed'
