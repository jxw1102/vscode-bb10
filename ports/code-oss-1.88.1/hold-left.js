let held = false;
let holdButton;
function setHold(value) {
    const next = mouse && value;
    if (held !== next) {
        held = next;
        send('PadHold', Number(held));
    }
    holdButton.disabled = !mouse;
    holdButton.style.opacity = mouse ? '1' : '0.5';
    holdButton.style.background = held ? '#236db2' : '#1c2028';
    holdButton.setAttribute('aria-pressed', String(held));
    holdButton.title = !mouse ? 'Switch to mouse mode to drag' :
        held ? 'Release left mouse button' : 'Hold left mouse button';
}
function installHold(button) {
    holdButton = button;
    button.setAttribute('aria-label', 'Hold left mouse button');
    button.style.display = 'grid';
    button.style.placeItems = 'center';
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('width', '24');
    svg.setAttribute('height', '24');
    svg.setAttribute('aria-hidden', 'true');
    const outline = document.createElementNS(ns, 'path');
    outline.setAttribute('fill', 'none');
    outline.setAttribute('stroke', 'currentColor');
    outline.setAttribute('stroke-width', '1.6');
    outline.setAttribute('d', 'M4 10Q4 2 12 2T20 10V14A8 8 0 0 1 4 14ZM12 2V11M4 11H20');
    const left = document.createElementNS(ns, 'path');
    left.setAttribute('fill', 'currentColor');
    left.setAttribute('d', 'M4 11V10Q4 2 12 2V11Z');
    svg.append(outline, left);
    button.replaceChildren(svg);
    setHold(false);
    // Consume a strip tap directly so touch-generated mouse events cannot
    // displace the drag target or release an active mouse capture.
    button.addEventListener('touchend', event => {
        if (!event.isTrusted || !mouse || event.changedTouches.length !== 1) return;
        event.preventDefault();
        const touch = event.changedTouches[0];
        if (button.contains(document.elementFromPoint(touch.clientX, touch.clientY))) setHold(!held);
    }, { passive: false });
    window.addEventListener('blur', () => setHold(false));
    window.addEventListener('pagehide', () => setHold(false));
    document.addEventListener('visibilitychange', () => { if (document.hidden) setHold(false); });
    window.addEventListener('keydown', event => {
        if (held && event.key === 'Escape') setHold(false);
    }, true);
}
