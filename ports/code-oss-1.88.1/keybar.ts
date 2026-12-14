function installBlackBerryKeys(contents: Electron.WebContents): void {
    const keyboard = (height: number) => {
        if (!contents.isDestroyed()) contents.send('bb10:inset', height);
    };
    const appEvents: NodeJS.EventEmitter = app;
    appEvents.on('bb10-keyboard-height', keyboard);
    contents.once('destroyed', () => appEvents.removeListener('bb10-keyboard-height', keyboard));
    contents.on('ipc-message', (event, channel, key, mode) => {
        if (channel === 'bb10:keybar' && !contents.isDestroyed() && event.senderFrame === contents.mainFrame &&
            key === 'PadMode' && (mode === 0 || mode === 1)) {
            process.env.BB10_PAD_MOUSE = String(mode);
        }
    });
    contents.on('ipc-message', (event, channel, x, y, deltaY) => {
        if (channel !== 'bb10:wheel' || contents.isDestroyed() || event.senderFrame !== contents.mainFrame ||
            ![x, y, deltaY].every(Number.isSafeInteger) || x < 0 || y < 0 || x > 8192 || y > 8192 ||
            !deltaY || Math.abs(deltaY) > 8192) return;
        contents.sendInputEvent({ type: 'mouseWheel', x, y, deltaX: 0, deltaY, hasPreciseScrollingDeltas: true });
    });
    contents.on('ipc-message', (event, channel, key, mask) => {
        if (channel !== 'bb10:keybar' || contents.isDestroyed() || event.senderFrame !== contents.mainFrame ||
            typeof key !== 'string' || !/^([A-Z0-9]|F[1-9]|F1[0-2]|Enter|Space|Backspace|Tab|Escape|Delete|Home|End|Left|Up|Down|Right)$/.test(key) ||
            !Number.isInteger(mask) || mask < 0 || mask > 15) return;
        const modifiers: NonNullable<Electron.KeyboardInputEvent['modifiers']> = [];
        if (mask & 1) modifiers.push('control');
        if (mask & 2) modifiers.push('alt');
        if (mask & 4) modifiers.push('meta');
        if (mask & 8) modifiers.push('shift');
        const options = { keyCode: key, modifiers };
        contents.sendInputEvent({ ...options, type: 'keyDown' });
        if (mask === 8 && /^[A-Z0-9]$/.test(key)) {
            contents.sendInputEvent({ ...options, type: 'char', keyCode: /^[0-9]$/.test(key) ? ')!@#$%^&*('[Number(key)] : key });
        }
        contents.sendInputEvent({ ...options, type: 'keyUp' });
    });
}
