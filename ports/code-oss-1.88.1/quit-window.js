// Code 1.88.1 calls this only after onBeforeUnload has accepted the quit.
// A hidden renderer that never replies otherwise keeps the BB10 icon gray.
function finishCodeUnload(ipc, window, channel, reason, resolve) {
    let timer;
    function done() {
        clearTimeout(timer);
        ipc.removeListener(channel, done);
        if (reason === 2) console.log('QNX:quit finishing');
        resolve();
    }
    ipc.on(channel, done);
    // UnloadReason.QUIT only. Never time out the save prompt, a reload,
    // a folder change or the transition to a minimized Active Frame.
    if (reason === 2) {
        console.log('QNX:quit approved');
        timer = setTimeout(() => {
            console.warn('QNX:quit missing final renderer reply');
            done();
        }, 15000);
    }
    window.send('vscode:onWillUnload', {replyChannel: channel, reason});
}
