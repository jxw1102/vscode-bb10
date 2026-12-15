// The native pointer is a separate Screen layer. A moving pointer alone
// cannot confirm the workbench received an input or drew a new frame.
function observeWorkbenchInput(report, recover) {
    let count = 0;
    let frames = 0;
    let scheduled = false;
    let lastReport = -Infinity;
    let lastRecovery = -Infinity;
    let recovered = false;
    let interval;
    function disarm() {
        clearInterval(interval);
        interval = undefined;
    }
    function arm() {
        if (document.hidden || !scheduled || recovered || interval !== undefined) return;
        // A long JS task delays both timers and animation. Require three
        // responsive timer turns while the same visible frame stays pending.
        let previous = performance.now();
        let turns = 0;
        interval = setInterval(() => {
            if (document.hidden || !scheduled) return disarm();
            const now = performance.now();
            turns = now - previous <= 175 ? turns + 1 : 0;
            previous = now;
            if (turns < 3 || now - lastRecovery < 1000) return;
            lastRecovery = now;
            report(count, frames, -1);
            recovered = recover();
            if (recovered) disarm();
        }, 100);
    }
    function pressed(event) {
        if (!event.isTrusted) return;
        ++count;
        checkFrame();
    }
    function checkFrame(probing = false) {
        if (scheduled) return;
        const initialCount = count;
        scheduled = true;
        const started = performance.now();
        arm();
        requestAnimationFrame(() => {
            disarm();
            scheduled = false;
            if (probing && initialCount === count && !recovered) return;
            ++frames;
            const now = performance.now();
            if (recovered || now - lastReport >= 500) {
                lastReport = now;
                report(count, frames, Math.round(now - started));
            }
            recovered = false;
        });
    }
    // A submenu can open on hover without another click. Watch target
    // transitions inside menus without polling native pointer movement.
    window.addEventListener('pointerover', event => {
        if (!scheduled && event.pointerType === 'mouse' &&
            event.target?.closest?.('.monaco-menu, .menubar, [role="menu"]')) pressed(event);
    }, { capture: true, passive: true });
    window.addEventListener('pointerdown', pressed, true);
    window.addEventListener('keydown', pressed, true);
    window.addEventListener('wheel', pressed, { capture: true, passive: true });
    document.addEventListener('visibilitychange', () => document.hidden ? disarm() : arm());
    window.addEventListener('pagehide', disarm, { once: true });
    // The browser can request a frame even if no input reached the DOM.
    return () => {
        if (document.hidden || scheduled) return;
        checkFrame(true);
    };
}
