"""Reproduce the Passport title bar click on the packaged 1.88.1 workbench."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
from host_code188 import electron, extract_app

with tempfile.TemporaryDirectory(dir='/tmp',prefix='bb-panel-') as name:
    root = Path(name)
    app = root/'app'
    switches = extract_app(sys.argv[1] if len(sys.argv)>1 else 'out/Code.bar',app)
    package = json.loads((app/'package.json').read_text())
    package['main'] = './panel.cjs'
    (app/'package.json').write_text(json.dumps(package))
    settings = root/'profile/User/settings.json'
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({'window.titleBarStyle':'custom','window.commandCenter':True,
        'workbench.layoutControl.enabled':True,'workbench.layoutControl.type':'both'}))
    (app/'panel.cjs').write_text(r'''const {app}=require('electron');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
app.once('browser-window-created',(_,win)=>{
  (async()=>{
    const page=win.webContents;
    await new Promise(resolve=>page.once('did-finish-load',resolve));
    win.setContentSize(720,720);
    win.focus();
    const js=code=>page.executeJavaScript(code);
    for(let i=0;i<100;i++){
      if(await js('!!document.querySelector(".part.titlebar [aria-label^=Toggle][aria-label*=Panel]")')) break;
      await wait(100);
    }
    await wait(600);
    const quick='!!document.querySelector(".quick-input-widget")?.offsetHeight';
    const panel='!!document.querySelector(".part.panel")?.offsetHeight';
    async function until(condition){
      for(let i=0;i<60;i++){
        if(await js(condition))return;
        await wait(50);
      }
      throw Error('Condition failed: '+condition);
    }
    function click(x,y,button='left') {
      for(const type of ['mouseMove','mouseDown','mouseUp'])
        page.sendInputEvent({type,x,y,button,clickCount:1});
    }
    // The pointer tip is near (1290,32) in the 1440x1440 screenshot.
    // The old extra factor of two sent this tap to the command center.
    assert.equal(await js(quick),false);
    assert.equal(await js(panel),false);
    click(322,8);
    await until(quick);
    console.log('Reproduced Quick Open at the old click location');
    for(const type of ['keyDown','keyUp']) page.sendInputEvent({type,keyCode:'Escape'});
    await until('!('+quick+')');
    const label=await js('document.elementFromPoint(645,16).closest("[aria-label]").getAttribute("aria-label")');
    assert.match(label,/Toggle Panel/);
    click(645,16);
    await until(panel);
    assert.equal(await js(quick),false);
    console.log('Corrected click opened the bottom panel with Quick Open closed');
    click(645,16);
    await until('!('+panel+')');
    // The title bar moves when the workbench zoom changes. Chrome maps
    // window coordinates to CSS pixels after receiving the platform event.
    for(const zoom of [1.2,0.8,1]){
      page.setZoomFactor(zoom);
      await wait(350);
      const center=await js(`(()=>{
        const toggle=document.querySelector('.part.titlebar [aria-label^=Toggle][aria-label*=Panel]');
        const r=toggle.getBoundingClientRect();
        window.lastContext=null;
        toggle.addEventListener('contextmenu',event=>{
          window.lastContext=[event.clientX,event.clientY,event.button];
          event.preventDefault();
          event.stopPropagation();
        },{once:true,capture:true});
        return [r.left+r.width/2,r.top+r.height/2];
      })()`);
      const [x,y]=center.map(c=>Math.round(c*zoom));
      click(x,y,'right');
      await until('window.lastContext!==null');
      const [cx,cy,button]=await js('window.lastContext');
      assert.equal(button,2);
      assert(Math.abs(cx-center[0])<2 && Math.abs(cy-center[1])<2);
      click(x,y);
      await until(panel);
      assert.equal(await js(quick),false);
      click(x,y);
      await until('!('+panel+')');
      console.log('Left and right hits on Toggle Panel',zoom,x,y);
    }
    fs.writeFileSync(__dirname+'/../passed','passed');
    app.quit();
  })().catch(error=>{console.error(error);app.exit(1);});
});
setTimeout(()=>app.exit(2),20000);
require('./out/main');
''')
    subprocess.run([electron,*switches,'--user-data-dir='+str(root/'profile'),
        '--extensions-dir='+str(root/'extensions'),'--disable-updates','--disable-telemetry',
        '--skip-release-notes','--disable-workspace-trust'],check=True,timeout=35)
    assert (root/'passed').read_text()=='passed'
