'use strict';

const fs = require('node:fs/promises');
const {constants} = require('node:fs');

// PPS retains the keyboard's last size even when visible is false. Read
// one snapshot, never a blocking subscription or an unbounded readFile.
async function keyboardVisible() {
    const file = await fs.open('/pps/system/keyboard/status', constants.O_RDONLY | constants.O_NONBLOCK);
    try {
        const buffer = Buffer.alloc(4096);
        const {bytesRead} = await file.read(buffer, 0, buffer.length, null);
        const value = /^(?:\[[^\]]*\])?visible:b:(true|false)\r?$/m.exec(buffer.toString('utf8', 0, bytesRead));
        return value ? value[1] === 'true' : undefined;
    } finally {
        await file.close();
    }
}

module.exports = function checkKeyboard(app, read = keyboardVisible) {
    let timer, generation = 0, current = 0, suppressed = 0;
    let reportedUnavailable = false;
    async function check(id) {
        let visible;
        try {
            visible = await read();
        } catch (error) {
            // Some BB10 installations restrict PPS. Keep normal BPS events.
            if (!reportedUnavailable) console.log('QNX:keyboard PPS unavailable', error.code);
            reportedUnavailable = true;
            return;
        }
        if (generation !== id) return;
        if (visible === false && current) {
            const previous = current;
            app.emit('bb10-keyboard-height', 0);
            suppressed = previous;
        } else if (visible && suppressed) {
            app.emit('bb10-keyboard-height', suppressed);
        } else if (visible) timer = setTimeout(check, 750, id);
    }
    function changed(height) {
        clearTimeout(timer);
        if (height !== current) console.log('QNX:keyboard inset', height);
        current = height;
        suppressed = 0;
        ++generation;
        if (height > 0) timer = setTimeout(check, 300, generation);
    }
    // Electron deduplicates native heights. After a PPS-only dismissal,
    // a second open at exactly the same height may have no native callback.
    function recheck() {
        if (suppressed) check(++generation);
    }
    app.on('bb10-keyboard-recheck', recheck);
    app.on('bb10-keyboard-height', changed);
    app.once('will-quit', () => {
        changed(0);
        app.removeListener('bb10-keyboard-recheck', recheck);
        app.removeListener('bb10-keyboard-height', changed);
    });
};
