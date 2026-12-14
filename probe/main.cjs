const { app, BrowserWindow, dialog, ipcMain, Notification } = require('electron');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const smoke = process.argv.includes('--bb10-smoke');
const dialogSmoke = process.argv.includes('--bb10-dialog-smoke');
const notificationSmoke = process.argv.includes('--bb10-notification-smoke');
const relaunchSmoke = '--bb10-relaunch-smoke';
const relaunched = '--bb10-relaunched';

app.on('open-url', (event, url) => {
  if (url !== 'electron-bb10-probe://check')
    return;
  event.preventDefault();
  const marker = 'BB10_ELECTRON_URI_OK';
  fs.writeFile(path.join(app.getPath('home'), 'bb10-electron-uri.log'), `${marker}\n`)
    .catch(error => console.error(error));
});

ipcMain.handle('runtime', async () => ({
  bridge: 'main process reached',
  versions: process.versions,
  platform: process.platform,
  arch: process.arch,
  memory: await process.getProcessMemoryInfo(),
}));

app.whenReady().then(async () => {
  const window = new BrowserWindow({
    width: 720,
    height: 720,
    show: !smoke,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  window.webContents.once('render-process-gone', (_event, details) => {
    console.error('Renderer exited', details);
    app.exit(1);
  });
  window.webContents.on('console-message', (_event, _level, message) => {
    console.log(message);
    if (smoke && message.startsWith('ELECTRON_BB10_IPC_')) {
      app.exit(message.startsWith('ELECTRON_BB10_IPC_OK ') ? 0 : 1);
    }
  });
  await window.loadFile(path.join(__dirname, 'index.html'));
  if (process.argv.includes(relaunchSmoke)) {
    const args = process.argv.slice(1).filter(arg => arg !== relaunchSmoke);
    app.relaunch({args: [...args, relaunched]});
    app.quit();
    return;
  }
  if (process.argv.includes(relaunched)) {
    await fs.writeFile(path.join(app.getPath('userData'), 'bb10-electron-relaunch.log'),
      'BB10_ELECTRON_RELAUNCH_OK\n');
    app.quit();
    return;
  }
  if (notificationSmoke) {
    const log = path.join(app.getPath('userData'), 'bb10-electron-notification.log');
    const notification = new Notification({
      title: 'Electron BlackBerry notification probe',
      body: 'Open this notification in BlackBerry Hub.',
    });
    let shown = Promise.resolve();
    await new Promise((resolve, reject) => {
      notification.once('show', () => {
        shown = fs.writeFile(log, 'BB10_ELECTRON_NOTIFICATION_SHOWN\n');
        shown.catch(reject);
      });
      notification.once('click', resolve);
      notification.once('failed', (_event, error) => reject(new Error(error)));
      notification.show();
    });
    await shown;
    await fs.writeFile(log, 'BB10_ELECTRON_NOTIFICATION_OK\n');
    app.quit();
    return;
  }
  if (dialogSmoke) {
    const abort = new AbortController();
    const pending = dialog.showMessageBox(window, {
      title: 'BlackBerry alert probe',
      message: 'This alert closes automatically.',
      buttons: ['Continue', 'Cancel'],
      defaultId: 0,
      cancelId: 1,
      checkboxLabel: 'Keep this selection',
      checkboxChecked: true,
      signal: abort.signal,
    });
    const timer = setTimeout(() => abort.abort(), 1500);
    try {
      assert.deepEqual(await pending, {response: 1, checkboxChecked: true});
      console.log('BB10_ELECTRON_DIALOG_OK');
      app.exit(0);
    } finally {
      clearTimeout(timer);
    }
  }
}).catch(error => {
  console.error(error);
  app.exit(1);
});

app.on('window-all-closed', () => app.quit());
