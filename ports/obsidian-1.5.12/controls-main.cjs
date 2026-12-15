'use strict';

const path = require('node:path');
const {session} = require('electron');
const installBlackBerryKeys = require('./bb10-key-bridge.cjs');

const pages = new Set([
    'app://obsidian.md/index.html',
    'app://obsidian.md/starter.html',
    'app://obsidian.md/help.html',
]);

module.exports = function installControls(app) {
    if (process.platform === 'qnx') require('./keyboard-status.cjs')(app);
    app.once('ready', () => {
        const profile = session.defaultSession;
        profile.setPreloads([...profile.getPreloads(), path.join(__dirname, 'bb10-preload.cjs')]);
    });
    app.on('browser-window-created', (_, win) => {
        const contents = win.webContents;
        installBlackBerryKeys(contents, app, url => pages.has(url));
        contents.on('ipc-message', (event, channel, count, frames, delay) => {
            if (channel !== 'bb10:paint' || contents.isDestroyed() ||
                event.senderFrame !== contents.mainFrame || !pages.has(contents.getURL()) ||
                ![count, frames, delay].every(Number.isSafeInteger)) return;
            console.log('QNX:paint presses=' + count + ' frames=' + frames + ' delay=' + delay);
        });
        if (process.platform === 'qnx') {
            // Cover stalls before Chromium dispatches the first DOM event.
            // Keep at most one probe in flight during a busy renderer task.
            let pending = false;
            function probe() {
                if (pending || contents.isDestroyed() || win.isDestroyed() ||
                    !win.isFocused() || !pages.has(contents.getURL())) return;
                app.emit('bb10-keyboard-recheck');
                pending = true;
                contents.send('bb10:check-frame');
            }
            const timer = setInterval(probe, 2000);
            win.on('focus', probe);
            contents.on('dom-ready', () => { pending = false; });
            contents.once('destroyed', () => {
                clearInterval(timer);
                win.removeListener('focus', probe);
            });
            contents.on('ipc-message', (event, channel, key, mode) => {
                if (channel === 'bb10:frame-received' && event.senderFrame === contents.mainFrame)
                    pending = false;
                if (channel === 'bb10:keybar' && key === 'PadMode' &&
                    event.senderFrame === contents.mainFrame && pages.has(contents.getURL()) &&
                    (mode === 0 || mode === 1)) {
                    console.log('BB10 keypad mouse mode:', process.env.BB10_PAD_MOUSE);
                }
            });
        }
    });
};
