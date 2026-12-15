// Loaded only in a temporary copy of the packaged app.
const {app, BrowserWindow} = require('electron');
const assert = require('node:assert/strict');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
app.on('web-contents-created', (_, contents) => {
    contents.on('console-message', (_, level, message) => {
        if (level >= 2) console.error(message.slice(0, 400));
    });
    contents.on('did-fail-load', (_, code, message) => console.error(code, message));
});
async function checkControls(win, run) {
    const selector = '#bb10-keybar';
    assert.equal(await run(`document.querySelector('${selector}')?.getAttribute('role')`), 'toolbar');
    // Exercise the desktop frame even when the host uses macOS traffic lights.
    assert.deepEqual(await run(`(() => {
        const body = document.body;
        const original = body.className;
        const controls = document.createElement('div');
        controls.className = 'titlebar-button-container mod-right';
        try {
            body.classList.remove('mod-macos');
            body.classList.add('mod-linux');
            body.appendChild(controls);
            return [getComputedStyle(controls).display,
                getComputedStyle(body).getPropertyValue('--frame-right-space').trim()];
        } finally {
            controls.remove();
            body.className = original;
        }
    })()`), ['none', '0px']);
    win.setContentSize(720, 720);
    app.focus({steal: true});
    win.show();
    win.focus();
    win.webContents.focus();
    await delay(250);
    async function click(label) {
        const [x, y] = await run(`(() => {
            const button = document.querySelector('#bb10-keybar [aria-label="${label}"]');
            button.scrollIntoView({block: 'nearest', inline: 'nearest'});
            const rect = button.getBoundingClientRect();
            return [Math.round(rect.x + rect.width / 2), Math.round(rect.y + rect.height / 2)];
        })()`);
        for (const type of ['mouseMove', 'mouseDown', 'mouseUp']) {
            win.webContents.sendInputEvent({type, button: 'left', clickCount: 1, x, y});
        }
        await delay(100);
    }
    await click('Mouse mode');
    assert.equal(process.env.BB10_PAD_MOUSE, '1');
    await click('Hold left mouse button');
    assert.equal(process.env.BB10_PAD_HOLD, '1');
    await click('Mouse mode');
    assert.equal(process.env.BB10_PAD_MOUSE, '0');
    assert.equal(process.env.BB10_PAD_HOLD, '0');

    await run(`window.addEventListener('keydown', event => {
        if (event.key === 'ArrowLeft') window.testStripKey = {ctrl: event.ctrlKey, key: event.key};
    }, {capture: true, once: false})`);
    await click('Control');
    await click('Left');
    assert.deepEqual(await run('window.testStripKey'), {ctrl: true, key: 'ArrowLeft'});
    assert.equal(await run("document.querySelector('#bb10-keybar [aria-label=Control]').getAttribute('aria-pressed')"), 'false');

    await run(`(() => {
        window.bb10TestInsets = [];
        window.bb10TestResizes = 0;
        const root = document.documentElement;
        new MutationObserver(() => {
            const value = root.style.getPropertyValue('--bb10-keyboard-height');
            if (value !== window.bb10TestInsets.at(-1)) window.bb10TestInsets.push(value);
        }).observe(root, {attributes: true, attributeFilter: ['style']});
        window.addEventListener('resize', event => {
            if (!event.isTrusted) window.bb10TestResizes++;
        });
    })()`);
    for (const height of [20, 45, 80, 120, 120]) {
        app.emit('bb10-keyboard-height', height);
        await delay(18);
    }
    await delay(125);
    const positions = await run(`(() => {
        const bar = document.querySelector('#bb10-keybar').getBoundingClientRect();
        const button = document.querySelector('#bb10-keybar button').getBoundingClientRect();
        const content = document.querySelector('.app-container').getBoundingClientRect();
        return {screen: innerHeight, strip: bar.top, button: button.bottom, content: content.bottom};
    })()`);
    assert.ok(Math.abs(positions.screen - positions.button - 120) <= 1, JSON.stringify(positions));
    assert.ok(Math.abs(positions.content - positions.strip) <= 1, JSON.stringify(positions));
    assert.deepEqual(await run('window.bb10TestInsets'), ['120px']);
    for (const height of [90, 50, 20, 0, 0]) {
        app.emit('bb10-keyboard-height', height);
        await delay(18);
    }
    await delay(125);
    assert.deepEqual(await run('window.bb10TestInsets'), ['120px', '0px']);
    assert.equal(await run('window.bb10TestResizes'), 0);
    assert.deepEqual(await run(`(() => {
        const menu = document.createElement('div');
        menu.className = 'menu';
        menu.id = 'bb10-test-menu';
        document.body.appendChild(menu);
        const style = getComputedStyle(menu);
        return [parseFloat(style.transitionDuration), parseFloat(style.animationDuration)];
    })()`), [0.001, 0.001]);
    app.emit('bb10-keyboard-height', 150);
    await delay(175);
    assert.deepEqual(await run('window.bb10TestInsets'), ['120px', '0px']);
    await run("document.getElementById('bb10-test-menu').remove()");
    await delay(175);
    assert.deepEqual(await run('window.bb10TestInsets'), ['120px', '0px', '150px']);
    app.emit('bb10-keyboard-height', 0);
    await delay(175);
    assert.deepEqual(await run('window.bb10TestInsets'), ['120px', '0px', '150px', '0px']);
    console.log('Passed reduced menu motion and deferred keyboard inset on menu close');
    console.log('Passed control strip, mouse mode, drag latch and single keyboard relayout');
}

async function checkKeyboardGap(run) {
    // At 2x scale the Passport reports 72 CSS pixels for its 144px row.
    const bottom = () => run("Math.round(innerHeight - document.querySelector('#bb10-keybar button').getBoundingClientRect().bottom)");
    await run(`(() => {
        app.setting.open();
        app.setting.openTabById('about');
        const field = document.createElement('input');
        field.id = 'test-keyboard-field';
        document.querySelector('.modal').prepend(field);
        field.focus();
    })()`);
    app.emit('bb10-keyboard-height', 72);
    await delay(250);
    assert.equal(await bottom(), 72);
    assert.ok(await run(`document.querySelector('.modal.mod-sidebar-layout').getBoundingClientRect().top >= 0`));
    await run("document.querySelector('#test-keyboard-field').remove()");
    await delay(180);
    assert.equal(await bottom(), 0);
    app.emit('bb10-keyboard-height', 0);
    app.emit('bb10-keyboard-height', 72);
    await delay(180);
    assert.equal(await bottom(), 0);
    app.emit('bb10-keyboard-height', 0);
    await run('app.setting.close(); void 0');
    console.log('Passed Passport keyboard row, focus loss and stale height in Settings');
}

async function checkHelp(win, run) {
    const windows = BrowserWindow.getAllWindows().length;
    const [x, y] = await run(`(() => {
        const button = document.querySelector('.workspace-ribbon [aria-label="Help"]');
        const rect = button.getBoundingClientRect();
        return [Math.round(rect.x + rect.width / 2), Math.round(rect.y + rect.height / 2)];
    })()`);
    for (const type of ['mouseMove', 'mouseDown', 'mouseUp']) {
        win.webContents.sendInputEvent({type, button: 'left', clickCount: 1, x, y});
    }
    await delay(350);
    assert.equal(BrowserWindow.getAllWindows().length, windows);
    assert.match(await run("document.querySelector('.bb10-help')?.innerText"), /Passport controls/);
    await run("document.querySelector('.bb10-help .modal-close-button').click()");
    await delay(200);
    assert.equal(await run("!!document.querySelector('.bb10-help')"), false);
    await run("app.commands.executeCommandById('app:open-help')");
    await delay(200);
    await run("document.querySelector('.bb10-help button').click()");
    await delay(200);
    assert.equal(await run('app.setting.activeTab.id'), 'about');
    await run('app.setting.close(); void 0');
    const pid = win.webContents.getOSProcessId();
    const cycles = Number(process.env.BB10_HELP_CYCLES || 3);
    for (let i = 0; i < cycles; ++i) {
        const tab = ['appearance', 'editor', 'file'][i % 3];
        await run(`(async () => {
            const paint = () => new Promise(resolve => requestAnimationFrame(resolve));
            app.openHelp();
            await paint();
            document.querySelector('.bb10-help .modal-close-button').click();
            await paint();
            app.setting.open();
            app.setting.openTabById('${tab}');
            await paint();
            const pane = document.querySelector('.vertical-tab-content');
            pane.scrollTop = pane.scrollHeight;
            await paint();
            app.setting.close();
            await paint();
        })()`);
        assert.equal(BrowserWindow.getAllWindows().length, windows);
        assert.equal(win.webContents.getOSProcessId(), pid);
        assert.equal(await run("document.querySelectorAll('.bb10-help').length"), 0);
    }
    console.log('Passed Help and Settings cycles', cycles);
    console.log('Passed single-window Help from ribbon and command palette, close and settings');
}

async function checkDropdown(win, run) {
    const contents = win.webContents;
    const field = '.vertical-tab-content select.dropdown';
    const items = '#bb10-options button';
    async function press(selector, touch) {
        const [x, y] = await run(`(() => {
            const node = document.querySelector('${selector}');
            const r = node.getBoundingClientRect();
            const x = Math.round(r.x + r.width / 2), y = Math.round(r.y + r.height / 2);
            if (document.elementFromPoint(x,y) !== node) throw Error('Dropdown obstructed');
            return [x,y];
        })()`);
        if (touch) {
            for (const type of ['touchStart', 'touchEnd']) {
                await contents.debugger.sendCommand('Input.dispatchTouchEvent', {
                    type, touchPoints: type === 'touchStart' ? [{x,y}] : []
                });
            }
        } else {
            for (const type of ['mouseMove', 'mouseDown', 'mouseUp']) {
                contents.sendInputEvent({type, button: 'left', clickCount: 1, x, y});
            }
        }
        await delay(250);
    }
    await delay(250);
    contents.debugger.attach();
    try {
        for (const touch of [false, true]) {
            const index = await run(`document.querySelector('${field}').selectedIndex`);
            await press(field, touch);
            const labels = await run(`Array.from(document.querySelectorAll('${items}'), b => b.textContent)`);
            assert.deepEqual(labels, ['Dark', 'Light']);
            const next = index === 0 ? 1 : 0;
            await press(items + ':nth-child(' + (next + 1) + ')', touch);
            assert.equal(await run(`document.querySelector('${field}').selectedIndex`), next);
            assert.equal(await run("!!document.querySelector('#bb10-options')"), false);
            console.log('Passed Appearance dropdown', touch ? 'touch' : 'mouse', labels);
        }
        await press(field, false);
        assert.equal(await run("!!document.querySelector('#bb10-options')"), true);
        for (const type of ['keyDown', 'keyUp']) contents.sendInputEvent({type, keyCode: 'Escape'});
        await delay(100);
        assert.equal(await run("!!document.querySelector('#bb10-options')"), false);
        assert.equal(await run("app.setting.activeTab.id"), 'appearance');
    } finally {
        contents.debugger.detach();
    }
}

async function checkCatalog(run) {
    const {ipcMain} = require('electron');
    const original = ipcMain.listeners('request-url');
    const dir = process.env.BB10_TEST_CATALOG;
    const directory = dir ? require(dir + '/community-plugins.json') :
        Array.from({length: 12000}, (_, i) => ({
            id: 'test-' + i, repo: 'test/' + i, name: 'Plugin ' + i,
            author: 'sample', description: 'Sample plugin'
        }));
    const stats = dir ? require(dir + '/community-plugin-stats.json') : {};
    directory.push({id:'test-tail', name:'Zzfixturetail', repo:'test/tail', author:'test'});
    ipcMain.removeAllListeners('request-url');
    ipcMain.on('request-url', (event, key, request) => {
        const data = request.url.endsWith('community-plugins.json') ? directory : stats;
        event.reply(key, {status:200, headers:{}, body:new TextEncoder().encode(JSON.stringify(data)).buffer});
    });
    try {
        const start = Date.now();
        await run(`(() => {
            const plugins = app.plugins, original = plugins.isEnabled;
            plugins.isEnabled = () => true;
            try {
                app.setting.open();
                app.setting.openTabById('community-plugins');
                document.querySelector('.vertical-tab-content button.mod-cta').click();
            } finally { plugins.isEnabled = original; }
        })()`);
        const rows = "document.querySelectorAll('.mod-community-plugin .community-item-name')";
        for (let i=0; i<100 && !await run(rows+'.length'); ++i) await delay(100);
        assert.equal(await run(rows+'.length'),16);
        const field = ".mod-community-plugin input[type=search]";
        await run(`document.querySelector('${field}').focus()`);
        const gap = () => run("Math.round(innerHeight - document.querySelector('#bb10-keybar button').getBoundingClientRect().bottom)");
        await delay(160);
        assert.equal(await gap(), 0);
        app.emit('bb10-keyboard-height', 72);
        await delay(180);
        assert.equal(await gap(), 72);
        app.emit('bb10-keyboard-height', 0);
        await delay(180);
        assert.equal(await run(`document.activeElement.matches('${field}')`), true);
        assert.equal(await gap(), 0);
        console.log('Passed catalog search keyboard dismissal while focused');
        const first = await run(rows+'[0].textContent');
        await run("document.querySelector('.bb10-catalog-nav button:last-child').click()");
        assert.equal(await run(rows+'.length'),16);
        assert.notEqual(await run(rows+'[0].textContent'),first);
        await run(`(() => {
            const search = document.querySelector('.mod-community-plugin input[type=search]');
            search.value = 'Zzfixturetail';
            search.dispatchEvent(new Event('input',{bubbles:true}));
        })()`);
        await delay(700);
        assert.equal(await run(rows+'.length'),1);
        assert.equal(await run(rows+'[0].textContent'),'Zzfixturetail');
        await run("document.querySelector('.mod-community-plugin .modal-close-button').click(); app.setting.close(); void 0");
        console.log('Passed catalog paging and full search',directory.length,'entries in',Date.now()-start,'ms');
    } finally {
        ipcMain.removeAllListeners('request-url');
        for (const listener of original) ipcMain.on('request-url', listener);
    }
}

async function check() {
    assert.equal(process.versions.electron, '28.2.0');
    await app.whenReady();
    for (let i = 0; i < 120; i++) {
        await delay(250);
        const win = BrowserWindow.getAllWindows()[0];
        if (!win || win.webContents.isLoading()) continue;
        const run = script => win.webContents.executeJavaScript(script);
        if (process.env.PHASE === 'picker') {
            if (win.webContents.getURL() === 'about:blank') continue;
            assert.equal(win.webContents.getURL(), 'app://obsidian.md/starter.html');
            assert.ok(await run('document.body.innerText.trim().length > 0'));
            assert.ok(await run("!!document.querySelector('#bb10-keybar')"));
            console.log('Passed existing vault picker');
            app.exit(0);
            return;
        }
        if (!await run('!!window.app?.workspace?.layoutReady')) {
            if (i % 20 === 0) console.log(win.webContents.getURL(), await run('document.body.innerText.slice(0,200)'));
            continue;
        }
        assert.equal(await run('app.vault.getName()'), 'Obsidian');
        const light = process.env.PHASE === 'light';
        assert.equal(await run('app.getTheme()'), light ? 'moonstone' : 'obsidian');
        assert.ok(await run(`document.body.classList.contains('${light ? 'theme-light' : 'theme-dark'}')`));
        if (process.env.PHASE === 'write') {
            await checkControls(win, run);
            await checkKeyboardGap(run);
            await checkHelp(win, run);
            await checkCatalog(run);
            await run(`(async () => {
                const core = app.internalPlugins;
                await core.getPluginById('sync').enable(false);
                if (!core.getPluginById('sync')?.enabled) throw Error('Sync plugin unavailable');
                app.setting.open();
                app.setting.openTabById('sync');
            })()`);
            await delay(250);
            assert.equal(await run('app.setting.activeTab.id'), 'sync');
            for (let retry = 0; retry < 20; retry++) {
                if (!await run("document.querySelector('.vertical-tab-content').innerText.includes('still loading')")) break;
                await delay(250);
                await run("app.setting.activeTab.display(); void 0");
            }
            assert.match(await run("document.querySelector('.vertical-tab-content').innerText"), /log in|sign in|remote vault/i);
            await run("app.setting.close(); void 0");
            console.log('Passed built-in Sync settings without connecting an account');
            await run("app.setting.open(); app.setting.openTabById('about'); void 0");
            await delay(250);
            const about = await run("document.querySelector('.vertical-tab-content')?.innerText");
            assert.match(about, /1\.5\.12/);
            assert.doesNotMatch(about, /check for updates|automatic updates|insider build|up to date/i);
            // Visit local settings and scroll between paints on a Passport-sized window.
            for (const id of ['editor', 'file', 'appearance', 'hotkeys', 'plugins', 'community-plugins', 'about']) {
                const tab = await run(`(async () => {
                    const paint = () => new Promise(resolve => requestAnimationFrame(resolve));
                    app.setting.openTabById('${id}');
                    await paint();
                    const pane = document.querySelector('.vertical-tab-content');
                    pane.scrollTop = pane.scrollHeight;
                    await paint();
                    pane.scrollTop = 0;
                    await paint();
                    return app.setting.activeTab.id;
                })()`);
                assert.equal(tab, id);
                if (id === 'appearance') await checkDropdown(win, run);
            }
            await run('app.setting.close(); void 0');
            console.log('Passed version display without app updater');
            await run(`(async () => {
                const note = await app.vault.create('Passport.md', '# BB10');
                await app.workspace.getLeaf().openFile(note);
                const editor = app.workspace.activeLeaf.view.editor;
                editor.setValue('# BB10\\n\\n[[BlackBerry]]');
                await app.workspace.activeLeaf.view.save();
            })()`);
        } else {
            assert.equal(await run("app.vault.read(app.vault.getAbstractFileByPath('Passport.md'))"),
                '# BB10\n\n[[BlackBerry]]');
        }
        console.log('Passed', process.env.PHASE);
        app.exit(0);
        return;
    }
    throw new Error('Vault did not become ready');
}
check().catch(error => { console.error(error); app.exit(1); });
