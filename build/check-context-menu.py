"""Exercise right-click menus during Passport keyboard changes on the packaged 1.88.1 workbench."""
from pathlib import Path
import json, base64, hashlib
import subprocess
import sys
import tempfile
from host_code188 import electron, extract_app

with tempfile.TemporaryDirectory(dir='/tmp',prefix='bb-menu-') as name:
    root = Path(name)
    app = root/'app'
    switches = extract_app(sys.argv[1] if len(sys.argv)>1 else 'out/Code.bar',app)
    # Exercise the QNX keyboard listener and custom menu on the Mac Electron host.
    product = app/'product.json'
    meta = json.loads(product.read_bytes())
    for name, old, new in [
        ('vs/base/parts/sandbox/electron-sandbox/preload.js', "String(process.platform) === 'qnx' && window === window.top", "window === window.top"),
        ('vs/workbench/workbench.desktop.main.js', '!d.isMacintosh&&!(0,m.hasNativeTitlebar)(_)', 'true')]:
        path = app/'out'/name
        data = path.read_text()
        if name.endswith('workbench.desktop.main.js'):
            # macOS normally moves the main menu to the system menu bar.
            guard = '(!i.isMacintosh||i.isWeb)&&this.currentMenubarVisibility!=="compact"&&this.installMenubar()'
            assert data.count(guard) == 1
            data = data.replace(guard, 'this.installMenubar()')
        assert data.count(old) == 1
        path.write_text(data.replace(old,new))
        meta['checksums'][name] = base64.b64encode(hashlib.sha256(path.read_bytes()).digest()).decode().rstrip('=')
    product.write_text(json.dumps(meta))
    package = json.loads((app/'package.json').read_text())
    package['main'] = './panel.cjs'
    (app/'package.json').write_text(json.dumps(package))
    sample = root/'sample.txt'
    sample.write_text('drag sample text here\n')
    settings = root/'profile/User/settings.json'
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({'window.titleBarStyle':'custom','window.commandCenter':True,'window.menuBarVisibility':'visible',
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
    await until('!!document.querySelector("#bb10-keybar")');
    const size='[document.querySelector(".monaco-workbench").offsetHeight,document.querySelector("#bb10-keybar").offsetHeight,devicePixelRatio]';
    const menu='(!!document.querySelector(".context-view .monaco-menu")?.offsetHeight || Array.from(document.querySelectorAll(".shadow-root-host")).some(e=>e.shadowRoot?.querySelector(".monaco-menu")?.offsetHeight))';
    const start=await js(size);
    page.send('bb10:inset',120);
    await until('('+size+')[1]>'+start[1]);
    const before=await js(size);
    console.log("initial and keyboard",start,before);
    click(18,42,'right');
    await until(menu);
    page.send('bb10:inset',0);
    await wait(450);
    console.log("after focus change",await js(size),"menu visible",await js(menu));
    assert.equal(await js(menu),true);
    assert.deepEqual(await js(size),before);
    for(const type of ['keyDown','keyUp']) page.sendInputEvent({type,keyCode:'Escape'});
    await until('!('+menu+')');
    await wait(300);
    assert.deepEqual(await js(size),start);
    click(18,42,'right');
    await until(menu);
    page.send('bb10:inset',120);
    page.send('bb10:inset',0);
    await js("window.dispatchEvent(new Event('resize'))");
    await wait(300);
    assert.equal(await js(menu),true);
    assert.equal(await js('!!document.elementFromPoint(690,480).closest(".monaco-menu")'),false);
    click(690,480);
    await until('!('+menu+')');
    assert.deepEqual(await js(size),start);
    console.log("Passed keyboard changes, resize, Escape and outside click");
    const line='.part.editor .monaco-editor .view-line';
    await until('!!document.querySelector("'+line+'")?.offsetHeight');
    const [x,y]=await js(`(()=>{const box=document.querySelector('${line}').getBoundingClientRect();
      return [Math.round(box.left+15),Math.round(box.top+box.height/2)]})()`);
    click(x,y,'right');
    await until(menu);
    page.send('bb10:inset',100);
    await wait(300);
    assert.equal(await js(menu),true);
    const raised=await js(size);
    assert.equal(raised[1],start[1]+100);
    assert.equal(raised[0],start[0]-100);
    assert.equal(await js('document.querySelector("#bb10-keybar button").getBoundingClientRect().bottom<=innerHeight-100'),true);
    for(const type of ['keyDown','keyUp']) page.sendInputEvent({type,keyCode:'Escape'});
    await until('!('+menu+')');
    await until('('+size+')[1]==='+ (start[1]+100));
    console.log("Passed editor menu through keyboard appearance");
    const titleMenu = '!!document.querySelector(".menubar-menu-items-holder .monaco-menu")?.offsetHeight';
    const button = '.menubar .menubar-menu-button';
    await until('Array.from(document.querySelectorAll("'+button+'")).some(el=>el.offsetWidth)');
    const [mx,my] = await js(`(()=>{
      const r=Array.from(document.querySelectorAll('${button}')).find(el=>el.offsetWidth).getBoundingClientRect();
      return [Math.round(r.left+r.width/2), Math.round(r.top+r.height/2)];
    })()`);
    click(mx,my);
    await until(titleMenu);
    page.send('bb10:inset',0);
    await until('('+size+')[1]==='+start[1]);
    await wait(350);
    assert.equal(await js(titleMenu),true,'keyboard dismissal closed the title menu');
    page.send('bb10:inset',120);
    await until('('+size+')[1]==='+(start[1]+120));
    assert.equal(await js(titleMenu),true,'keyboard appearance closed the title menu');
    for(const type of ['keyDown','keyUp']) page.sendInputEvent({type,keyCode:'Escape'});
    await until('!('+titleMenu+')');
    click(mx,my);
    await until(titleMenu);
    await wait(200);
    assert.equal(await js('!!document.elementFromPoint(580,250).closest(".menubar")'),false);
    click(580,250);
    await until('!('+titleMenu+')');
    console.log("Passed title menu through keyboard dismissal, appearance, Escape and outside click");
    page.debugger.attach('1.3');
    async function tap(x,y) {
      await page.debugger.sendCommand('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
      await wait(60);
      await page.debugger.sendCommand('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    }
    for (let i=0; i<5; ++i) {
      await tap(mx,my);
      await until(titleMenu);
      page.send('bb10:inset',0);
      await until('('+size+')[1]==='+start[1]);
      await wait(180);
      assert.equal(await js(titleMenu),true);
      await tap(580,250);
      await until('!('+titleMenu+')');
      page.send('bb10:inset',120);
      await until('('+size+')[1]==='+(start[1]+120));
    }
    page.debugger.detach();
    console.log("Passed five keyboard-visible touch menu cycles");
    fs.writeFileSync(__dirname+'/../passed','passed');
    app.quit();
  })().catch(error=>{console.error(error);app.exit(1);});
});
setTimeout(()=>app.exit(2),20000);
require('./out/main');
''')
    subprocess.run([electron,*switches,'--user-data-dir='+str(root/'profile'),
        '--extensions-dir='+str(root/'extensions'),'--disable-updates','--disable-telemetry',
        '--skip-release-notes','--disable-workspace-trust',str(sample)],check=True,timeout=35)
    assert (root/'passed').read_text()=='passed'
