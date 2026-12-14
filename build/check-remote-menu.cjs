// Entry point only for the isolated desktop test copy.
const {app} = require('electron');
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
app.once('browser-window-created', async (_, win) => {
  const page = win.webContents;
  const until = async expression => {
    for (let i=0; i<200; i++) {
      await wait(100);
      if (page.isDestroyed()) throw new Error('test window closed');
      const value = await page.executeJavaScript(expression);
      if (value) return value;
    }
    throw new Error('Timed out waiting for ' + expression);
  };
  try {
    if (process.env.BB10_SSH_TEST_PHASE === 'reopen') {
      await until(`(() => {
        const labels = Array.from(document.querySelectorAll('.quick-input-widget .monaco-list-row'))
          .filter(row => row.getBoundingClientRect().height).map(row => row.textContent.trim());
        return labels.length === 2 && labels.includes('menu.example-2201') && labels.includes('dev.example-2202');
      })()`);
      require('node:fs').writeFileSync(require('node:path').join(__dirname, '..', 'verified-picker'), 'ok');
      for (const type of ['keyDown','keyUp']) page.sendInputEvent({type,keyCode:'Escape'});
      return;
    }
    const point = await until(`(() => {
      for (const row of document.querySelectorAll('.quick-input-widget .monaco-list-row')) {
        const rect = row.getBoundingClientRect();
        if (rect.height && row.textContent.includes('Add New SSH Host'))
          return {x:Math.round(rect.left+45),y:Math.round(rect.top+rect.height/2)};
      }
    })()`);
    win.focus();
    for (const type of ['mouseDown','mouseUp']) page.sendInputEvent({...point,type,button:'left',clickCount:1});
    await until(`document.activeElement.tagName === 'INPUT' && document.activeElement.placeholder.includes('user@hostname')`);
    await page.insertText('ssh -p 2201 tester@menu.example');
    await wait(400);
    for (const type of ['keyDown','keyUp']) page.sendInputEvent({type,keyCode:'Enter'});
  } catch (error) {
    console.error(error);
    app.exit(1);
  }
});
require('./out/main');
