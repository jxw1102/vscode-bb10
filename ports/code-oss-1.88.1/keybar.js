// QNX workbench preload. The workbench reserves the measured height below its grid.
/** @param {(key: string, mask: number) => void} send */
function installBlackBerryBar(send) {
    const bar = document.createElement('div');
    bar.id = 'bb10-keybar';
    bar.setAttribute('role', 'toolbar');
    bar.setAttribute('aria-label', 'BlackBerry shortcut keys');
    bar.style.cssText = 'position:fixed;bottom:0;left:0;right:0;height:clamp(44px,7.8vw,56px);display:flex;overflow-x:auto;background:#101319;color:#f2f5fc;z-index:10000;gap:1px;user-select:none;touch-action:pan-x';
    const keys = ['Control','Alt','Shift','Escape','Tab','Left','Down','Up','Right','Mode','Home','End','Delete','F5'];
    const labels = ['Ctrl','Alt','Shift','Esc','Tab','←','↓','↑','→','','Home','End','Del','F5'];
    const modifierBits = [1, 2, 8];
    /** @param {HTMLButtonElement} button */
    function drawMode(button) {
        const ns = 'http://www.w3.org/2000/svg';
        const svg = document.createElementNS(ns, 'svg');
        svg.setAttribute('viewBox', '0 0 24 24');
        svg.setAttribute('width', '24');
        svg.setAttribute('height', '24');
        svg.setAttribute('aria-hidden', 'true');
        svg.dataset.mode = mouse ? 'mouse' : 'keyboard';
        const path = document.createElementNS(ns, 'path');
        path.setAttribute('fill', 'none');
        path.setAttribute('stroke', 'currentColor');
        path.setAttribute('stroke-width', '1.7');
        path.setAttribute('stroke-linecap', 'round');
        path.setAttribute('stroke-linejoin', 'round');
        path.setAttribute('d', mouse
            ? 'M5 9a7 7 0 0 1 14 0v6a7 7 0 0 1-14 0ZM12 6v4'
            : 'M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2ZM6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12h.1M10 12h.1M14 12h.1M18 12h.1M8 15h8');
        svg.appendChild(path);
        button.replaceChildren(svg);
        button.title = mouse ? 'Switch to keyboard mode' : 'Switch to mouse mode';
    }
    let mask = 0;
    let mouse = false;
    /** @param {number} value */
    function light(value) {
        mask = value;
        for (let i = 0; i < modifierBits.length; i++) {
            const on = !!(mask & modifierBits[i]);
            const button = /** @type {HTMLElement} */ (bar.children[i]);
            button.style.background = on ? '#236db2' : '#1c2028';
            button.setAttribute('aria-pressed', String(on));
        }
    }
    keys.forEach((key, index) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.tabIndex = -1;
        button.textContent = labels[index];
        button.setAttribute('aria-label', key === 'Mode' ? 'Mouse mode' : key === 'Alt' ? 'Option / Alt' : key);
        button.style.cssText = 'color:inherit;background:#1c2028;border:0;padding:0;flex:1 0 47px;outline:none;font:500 14px sans-serif';
        if (key === 'Mode') {
            button.style.display = 'grid';
            button.style.placeItems = 'center';
            drawMode(button);
            button.setAttribute('aria-pressed', 'false');
        }
        if (index >= 5 && index <= 8) button.style.fontSize = '21px';
        button.addEventListener('mousedown', event => event.preventDefault());
        button.addEventListener('click', event => {
            if (!event.isTrusted) return;
            event.preventDefault();
            event.stopPropagation();
            if (key === 'Mode') {
                light(0);
                mouse = !mouse;
                button.setAttribute('aria-pressed', String(mouse));
                button.style.background = mouse ? '#236db2' : '#1c2028';
                drawMode(button);
                send('PadMode', Number(mouse));
            } else if (index < modifierBits.length) light(mask ^ modifierBits[index]);
            else {
                send(key, mask);
                light(0);
                button.animate([{ background: '#537398' }, { background: '#1c2028' }], 180);
            }
        });
        bar.appendChild(button);
    });
    bar.style.boxSizing = 'content-box';
    document.body.appendChild(bar);
    send('PadMode', 0);
    light(0);
    window.addEventListener('blur', () => light(0));
    window.addEventListener('keydown', event => {
        if (!event.isTrusted || !mask || event.isComposing || event.repeat) return;
        let key = event.code.replace(/^Key(?=[A-Z]$)|^Digit(?=[0-9]$)|^Arrow/, '');
        if (!key && /^[a-z0-9]$/i.test(event.key)) key = event.key.toUpperCase();
        if (!/^([A-Z0-9]|F[1-9]|F1[0-2]|Enter|Space|Backspace|Tab|Escape|Delete|Home|End|Left|Up|Down|Right)$/.test(key)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        const flags = mask | +event.ctrlKey | (+event.altKey << 1) | (+event.metaKey << 2) | (+event.shiftKey << 3);
        light(0);
        send(key, flags);
    }, true);
    window.dispatchEvent(new Event('resize'));
}

// Let Chromium handle taps. Translate vertical swipes on custom scroll surfaces
// into precision wheel events, keeping the target fixed at the initial contact.
/**
 * @param {(x:number,y:number,delta:number) => void} wheel
 * @param {() => number} zoom
 */
function installBlackBerryScroll(wheel, zoom) {
    /** @type {{id:number,x:number,y:number,last:number,scrolling:boolean,scale:number}|undefined} */
    let contact;
    let pending = 0;
    let frame = 0;
    function flush() {
        if (frame) cancelAnimationFrame(frame);
        frame = 0;
        if (contact && pending) wheel(contact.x, contact.y, pending);
        pending = 0;
    }
    function reset() {
        contact = undefined;
        flush();
    }
    const surfaces = '.monaco-editor,.monaco-list,.xterm,.monaco-scrollable-element,.terminal-outer-container';
    window.addEventListener('DOMContentLoaded', () => {
        const style = document.createElement('style');
        style.textContent = surfaces + '{touch-action:pan-x}';
        document.head.appendChild(style);
    }, {once:true});
    const options = {capture:true, passive:false};
    window.addEventListener('touchstart', event => {
        reset();
        if (!event.isTrusted || event.touches.length !== 1 || !(event.target instanceof Element)) return;
        const surface = event.target.closest(surfaces);
        if (!surface || event.target.closest('.scrollbar,.slider,#bb10-keybar')) return;
        // Keep Monaco from tracking the same contact. Chromium still emits
        // its normal mouse click unless touchmove cancels the gesture.
        event.stopImmediatePropagation();
        const finger = event.touches[0];
        const scale = zoom();
        contact = {id:finger.identifier, x:Math.round(finger.clientX * scale), y:Math.round(finger.clientY * scale), last:finger.clientY, scrolling:false, scale};
    }, options);
    window.addEventListener('touchmove', event => {
        if (!contact || !event.isTrusted) return;
        const finger = event.touches[0];
        if (event.touches.length !== 1 || finger.identifier !== contact.id) return reset();
        event.stopImmediatePropagation();
        const dy = finger.clientY - contact.last;
        if (!contact.scrolling) {
            if (Math.abs(dy) < 7) return;
            if (Math.abs(finger.clientX - contact.x / contact.scale) > Math.abs(dy)) return reset();
            contact.scrolling = true;
        }
        event.preventDefault();
        pending += Math.round(dy * contact.scale);
        contact.last = finger.clientY;
        if (!frame) frame = requestAnimationFrame(flush);
    }, options);
    window.addEventListener('touchend', event => {
        if (!contact || !event.isTrusted) return;
        event.stopImmediatePropagation();
        if (contact.scrolling) {
            event.preventDefault();
            flush();
        }
        reset();
    }, options);
    window.addEventListener('touchcancel', reset, options);
    window.addEventListener('blur', reset);
}
