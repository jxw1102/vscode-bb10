const {app} = require('electron');
const wait = ms => new Promise(resolve=>setTimeout(resolve,ms));
async function until(task, label) {
  for (let i=0;i<100;i++) {
    await wait(100);
    const value = await task();
    if (value) return value;
  }
  throw new Error('Timed out waiting for '+label);
}
app.once('browser-window-created', async (_, win)=>{
  const page = win.webContents;
  try {
    win.setSize(720,720);
    const phase = process.env.BB_PHASE;
    const key = (keyCode,modifiers=[])=>{
      for (const type of ['keyDown','keyUp']) page.sendInputEvent({type,keyCode,modifiers});
    };
    await until(()=>page.executeJavaScript("!!document.querySelector('.monaco-workbench .activitybar .action-item')"),'workbench');
    win.focus();
    key('X',['meta','shift']);
    await until(()=>page.executeJavaScript("!!document.activeElement?.closest('.extensions-viewlet')"),'Extensions search field');
    key('A',['meta']);
    await page.insertText(phase==='install' ? 'bbreadme' : '@installed bbreadme');
    for (const name of phase==='install' ? ['healthy','broken','slow'] : ['slow']) {
      const point = await until(()=>page.executeJavaScript(`(()=>{
        for (const row of document.querySelectorAll('.monaco-list-row')) {
          const r=row.getBoundingClientRect();
          if (r.height && row.innerText.includes('BBReadme ${name}'))
            return {x:Math.round(r.x+25),y:Math.round(r.y+25)};
        }
      })()`),name+' result');
      win.focus();
      for (const type of ['mouseDown','mouseUp']) page.sendInputEvent({...point,type,button:'left',clickCount:1});
      await until(async ()=>{
        for (const frame of page.mainFrame.frames) {
          if (!frame.url.startsWith('vscode-webview:')) continue;
          try {
            const heading = await frame.executeJavaScript(
              "document.querySelector('iframe#active-frame')?.contentDocument?.querySelector('h1')?.textContent");
            if (heading?.trim() === (phase==='install' ? 'Document for '+name : 'Offline copy')) return true;
          } catch { /* The previous tab can close during the switch. */ }
        }
      },name+' README');
      const tabs=await page.executeJavaScript("document.querySelector('.extension-editor .navbar').textContent");
      console.log(name, 'README rendered with tabs',JSON.stringify(tabs));
      if (!tabs.includes('Details') || tabs.includes('Features') !== (name==='healthy' || phase==='offline'))
        throw new Error('Incorrect extension tabs');
      if (name==='slow' && phase==='install') {
        require('http').get(process.env.BB_GALLERY+'/release', res=>res.resume());
        await until(()=>page.executeJavaScript("document.querySelector('.extension-editor .navbar').textContent.includes('Features')"),'late Features tab');
        console.log('Late manifest added Features');
      }
    }
    if (phase==='install') {
      const install = await until(()=>page.executeJavaScript(`(()=>{
        for (const el of document.querySelectorAll('.extension-editor .action-label')) {
          const r = el.getBoundingClientRect();
          if (r.width && r.height && el.innerText.trim()==='Install')
            return {x:Math.round(r.x+r.width/2),y:Math.round(r.y+r.height/2)};
        }
      })()`),'Install button');
      for (const type of ['mouseDown','mouseUp'])
        page.sendInputEvent({...install,type,button:'left',clickCount:1});
      await until(()=>page.executeJavaScript("document.querySelector('.extension-editor')?.innerText.includes('Uninstall')"),'Uninstall button');
    }
    key('F1');
    await until(()=>page.executeJavaScript("!!document.activeElement?.closest('.quick-input-widget')"),'Command Palette');
    await page.insertText('Check Gallery Install');
    await until(()=>page.executeJavaScript(`Array.from(document.querySelectorAll('.quick-input-widget .monaco-list-row'))
      .some(el=>el.getBoundingClientRect().height && el.textContent.includes('Check Gallery Install'))`),'gallery command');
    key('Enter');
    await until(()=>page.executeJavaScript("document.body.innerText.includes('Gallery command executed')"),'command notification');
    console.log('Command Palette executed installed extension',phase);
    require('fs').writeFileSync(__dirname+'/../'+phase+'-passed','ok');
    app.exit(0);
  } catch(e) {
    console.error(e,await page.executeJavaScript('document.body.innerText.slice(0,600)'));
    app.exit(1);
  }
});
require('./out/main');
