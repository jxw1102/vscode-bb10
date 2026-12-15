"""Open a real Recent folder by name, path and row padding in the packaged app."""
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
with tempfile.TemporaryDirectory(dir='/tmp',prefix='br-') as name:
    root = Path(name)
    app = root/'app'
    switches = extract_app(args.bar,app)
    if args.stage:
        adapt_window(app)
    package = json.loads((app/'package.json').read_text())
    package['main'] = './recent.cjs'
    (app/'package.json').write_text(json.dumps(package))
    profile = root/'profile/User'
    profile.mkdir(parents=True)
    (profile/'settings.json').write_text(json.dumps({
        'window.restoreWindows':'none','window.openFoldersInNewWindow':'on',
        'workbench.startupEditor':'welcomePage','workbench.tips.enabled':False}))
    folder = root/'Recent Test'
    folder.mkdir()
    (app/'recent.cjs').write_text(r"""
const {app}=require('electron'),fs=require('fs');
let windows=0;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const target=fs.readFileSync(__dirname+'/../target','utf8');
app.on('browser-window-created',(_,win)=>{
  if(++windows>1) return app.exit(3);
  const page=win.webContents;
  page.once('did-finish-load',async()=>{
    try {
      win.setContentSize(720,720);
      win.focus();
      const js=s=>page.executeJavaScript(s);
      for(let i=0;i<140;i++){
        if(target==='seed' && win.getTitle().includes('Recent Test')){
          console.log('Opened Recent Test via '+target);
          fs.writeFileSync(__dirname+'/../passed',target);
          await wait(600);
          app.quit();
          return;
        }
        if(target!=='seed'){
          const pt=await js(`(()=>{
            const button=[...document.querySelectorAll('.gettingStartedContainer li button')].find(b=>b.innerText.trim()==='Recent Test');
            if(!button || !button.offsetWidth)return;
            const row=button.closest('li'),path=row.querySelector('.path');
            const r=(${JSON.stringify(target)}==='name'?button:${JSON.stringify(target)}==='path'?path:row).getBoundingClientRect();
            const x=Math.floor(${JSON.stringify(target)}==='padding'?r.right-4:r.left+r.width/2), y=Math.floor(r.top+r.height/2);
            const el=document.elementFromPoint(x,y);
            return [x,y,el===row?'padding':button.contains(el)?'name':path.contains(el)?'path':'other'];
          })()`);
          if(pt){
            const [x,y,hit]=pt;
            console.log('Hit',hit,x,y);
            if(hit!==target)throw Error('wrong target '+hit);
            if(target==='path'){
              page.debugger.attach();
              for(const type of ['touchStart','touchEnd'])await page.debugger.sendCommand('Input.dispatchTouchEvent',{type,touchPoints:type==='touchStart'?[{x,y}]:[]});
              page.debugger.detach();
            }else{
              for(const type of ['mouseMove','mouseDown','mouseUp'])page.sendInputEvent({type,x,y,button:'left',clickCount:1});
            }
            break;
          }
        }
        await wait(100);
      }
      for(let i=0;i<80;i++){
        if(win.getTitle().includes('Recent Test')){
          fs.writeFileSync(__dirname+'/../passed',target);
          console.log('Opened Recent Test via '+target);
          app.quit();
          return;
        }
        await wait(100);
      }
      throw Error('Recent folder did not open via '+target);
    }catch(err){console.error(err);app.exit(1)}
  });
});
setTimeout(()=>app.exit(2),26000);
require('./out/main');
""")
    for target in ('seed','name','path','padding'):
        (root/'target').write_text(target)
        subprocess.run([electron,*switches,'--user-data-dir='+str(root/'profile'),
                        '--extensions-dir='+str(root/'extensions'),'--disable-updates',
                        '--disable-telemetry','--skip-release-notes','--disable-workspace-trust',
                        *([folder] if target=='seed' else [])],check=True,timeout=35)
        assert (root/'passed').read_text()==target
