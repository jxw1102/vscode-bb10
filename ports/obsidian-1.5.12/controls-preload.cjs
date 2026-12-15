'use strict';

const {ipcRenderer, webFrame} = require('electron');
const bb10Pages = new Set([
    'app://obsidian.md/index.html',
    'app://obsidian.md/starter.html',
    'app://obsidian.md/help.html',
]);

if (window === window.top && bb10Pages.has(location.href)) {
    const checkFrame = observeWorkbenchInput(
        (...args) => ipcRenderer.send('bb10:paint', ...args),
        () => webFrame.recoverQnxFrame?.() === true
    );
    ipcRenderer.on('bb10:check-frame', () => {
        ipcRenderer.send('bb10:frame-received');
        checkFrame();
    });
    installDropdowns();
    const keyboardSettleMs = 90;
    let desiredHeight = 0;
    let appliedHeight = 0;
    let applyTimer;
    let menuObserver;
    let lastCssHeight;
    let pendingHeight;
    let focusQueued = false;

    function updateInset() {
        const zoom = webFrame.getZoomFactor();
        const height = Math.ceil(appliedHeight / zoom) + (appliedHeight && zoom !== 1 ? 1 : 0);
        if (!document.documentElement || height === lastCssHeight) return;
        lastCssHeight = height;
        document.documentElement.style.setProperty('--bb10-keyboard-height', height + 'px');
    }

    function effectiveHeight() {
        // A late Navigator position can restore the Passport's one-row
        // inset after leaving a text field. Keep larger manual keyboards.
        if (document.hidden || !desiredHeight) return 0;
        const field = document.activeElement;
        const editing = field?.isContentEditable || field?.matches(
            'textarea:read-write, input:read-write, [role="textbox"]');
        if (!editing && desiredHeight <= window.screen.height / 10) return 0;
        return desiredHeight;
    }

    function settleInset() {
        const height = effectiveHeight();
        if (height === pendingHeight) return;
        clearTimeout(applyTimer);
        pendingHeight = undefined;
        if (height === appliedHeight || menuObserver) return;
        pendingHeight = height;
        applyTimer = setTimeout(() => {
            pendingHeight = undefined;
            const finalHeight = effectiveHeight();
            if (finalHeight === appliedHeight) return;
            // Do not move an open menu when focus changes. Only watch DOM
            // mutations during an actual blocked inset, never during typing.
            if (document.body && document.querySelector('.menu')) {
                menuObserver = new MutationObserver(() => {
                    if (document.querySelector('.menu')) return;
                    menuObserver.disconnect();
                    menuObserver = undefined;
                    settleInset();
                });
                menuObserver.observe(document.body, {childList: true, subtree: true});
                return;
            }
            appliedHeight = finalHeight;
            updateInset();
        }, keyboardSettleMs);
    }

    function focusChanged() {
        if (focusQueued || (!desiredHeight && !appliedHeight)) return;
        focusQueued = true;
        queueMicrotask(() => {
            focusQueued = false;
            settleInset();
        });
    }

    ipcRenderer.on('bb10:inset', (_event, height) => {
        if (!Number.isFinite(height) || height < 0 || height === desiredHeight) return;
        desiredHeight = height;
        settleInset();
    });
    window.addEventListener('focusin', focusChanged);
    window.addEventListener('focusout', focusChanged);
    document.addEventListener('visibilitychange', settleInset);
    window.addEventListener('resize', updateInset);
    window.addEventListener('DOMContentLoaded', () => {
        const style = document.createElement('style');
        style.textContent = `
            html {
                --bb10-strip-height: clamp(44px, 7.8vw, 56px);
                --bb10-inset: clamp(0px, var(--bb10-keyboard-height, 0px), 100vh - var(--bb10-strip-height));
            }
            /* Keep caret blinking, progress indicators and insertion events. */
            body {
                --anim-duration-superfast: 1ms !important;
                --anim-duration-fast: 1ms !important;
                --anim-duration-moderate: 1ms !important;
                --anim-duration-slow: 1ms !important;
            }
            .workspace, .workspace-ribbon, .workspace-drawer-inner,
            .workspace-leaf-resize-handle, .workspace-drop-overlay,
            .collapse-icon svg, .callout-fold svg, .menu, .menu-item,
            .modal, .modal-bg, .clickable-icon, .mod-tappable,
            .setting-item .checkbox-container, .search-input-clear-button,
            .nav-folder-title, .nav-file-title, .workspace-tab-header {
                transition-duration: 1ms !important;
                transition-delay: 0s !important;
            }
            .tooltip, .modal-container, .menu, .suggestion-container {
                animation-duration: 1ms !important;
                animation-delay: 0s !important;
            }
            .titlebar-button-container.mod-right {
                display: none !important;
            }
            body {
                --frame-right-space: 0px !important;
                box-sizing: border-box;
                height: calc(100% - var(--bb10-strip-height) - var(--bb10-inset)) !important;
                position: relative;
            }
            .modal-container .modal.mod-sidebar-layout {
                max-height: min(var(--modal-max-height), 100% - 16px);
            }
            #bb10-options {
                position: fixed;
                inset: auto;
                margin: 0;
                padding: 4px;
                box-sizing: border-box;
                max-width: calc(100vw - 16px);
                overflow: auto;
                overscroll-behavior: contain;
                background: var(--background-primary, Canvas);
                color: var(--text-normal, CanvasText);
                border: 1px solid var(--background-modifier-border, gray);
                border-radius: 8px;
                box-shadow: 0 4px 16px #0003;
            }
            #bb10-options button {
                display: block;
                text-align: start;
                white-space: normal;
                overflow-wrap: anywhere;
                width: 100%;
                min-height: 40px;
                height: auto;
                margin: 0;
                box-shadow: none;
                background: transparent;
                color: inherit;
            }
            #bb10-options button[aria-selected=true] { color: var(--text-accent); font-weight: bold; }
            #bb10-options button:is(:hover, :focus) { background: var(--background-modifier-hover); }
            #bb10-keybar {
                -webkit-app-region: no-drag;
                padding-bottom: var(--bb10-inset);
                transition: none;
            }
            #bb10-keybar > button {
                height: 100%;
                min-height: 100%;
                margin: 0;
                border-radius: 0;
                box-shadow: none;
            }
        `;
        document.head.appendChild(style);
        installBlackBerryBar((key, mask) => ipcRenderer.send('bb10:keybar', key, mask));
        updateInset();

    }, {once: true});
}

// Keep the options in this document. A Chromium select popup can take
// input on BB10 without appearing above the application's Screen window.
function installDropdowns() {
    let active;
    function dropdown(target) {
        return target instanceof HTMLSelectElement && !target.multiple &&
            target.size <= 1 && !target.matches(':disabled') && target.options.length;
    }

    function close() {
        if (!active) return;
        active.menu.remove();
        active = undefined;
    }

    function open(select) {
        close();
        const menu = document.createElement('div');
        menu.id = 'bb10-options';
        menu.popover = 'manual';
        menu.setAttribute('role', 'listbox');
        const rect = select.getBoundingClientRect();
        const bottom = document.getElementById('bb10-keybar').getBoundingClientRect().top;
        const below = bottom - rect.bottom;
        const above = rect.top;
        const items = [];
        for (const option of select.options) {
            if (option.hidden || option.parentElement.hidden) continue;
            const item = document.createElement('button');
            item.type = 'button';
            item.setAttribute('role', 'option');
            item.setAttribute('aria-selected', String(option.selected));
            item.textContent = option.label;
            item.disabled = option.matches(':disabled');
            item.onclick = () => {
                close();
                if (!select.isConnected || option.index === select.selectedIndex) return;
                select.selectedIndex = option.index;
                for (const name of ['input', 'change']) {
                    select.dispatchEvent(new Event(name, {bubbles: true}));
                }
            };
            menu.appendChild(item);
            if (!item.disabled) items.push(item);
        }
        if (!items.length) return;
        active = {select, menu, items, rect};
        select.focus({preventScroll: true});
        // Obsidian keeps keyboard focus inside the current modal.
        (select.closest('.modal') || document.body).appendChild(menu);
        menu.style.minWidth = Math.min(innerWidth - 16, Math.max(rect.width, 160)) + 'px';
        menu.style.maxHeight = Math.max(44, Math.max(above, below) - 8) + 'px';
        menu.showPopover();
        menu.style.left = Math.max(8, Math.min(rect.left, innerWidth - menu.offsetWidth - 8)) + 'px';
        menu.style.top = (menu.offsetHeight <= below || below >= above ?
            rect.bottom : rect.top - menu.offsetHeight) + 'px';
        const selected = items.find(item => item.getAttribute('aria-selected') === 'true');
        (selected || items[0]).focus();
    }

    window.addEventListener('pointerdown', event => {
        if (active && !active.menu.contains(event.target) && active.select !== event.target) close();
    }, true);
    window.addEventListener('mousedown', event => {
        if (event.button === 0 && dropdown(event.target)) event.preventDefault();
    }, true);
    window.addEventListener('click', event => {
        if (!dropdown(event.target)) return;
        event.preventDefault();
        if (active?.select === event.target) close();
        else open(event.target);
    }, true);
    window.addEventListener('keydown', event => {
        if (!active) {
            if (!dropdown(event.target) || ![' ', 'Enter', 'F4', 'ArrowDown', 'ArrowUp'].includes(event.key)) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            open(event.target);
            return;
        }
        const {select, items} = active;
        const index = items.indexOf(document.activeElement);
        if (event.key === 'Tab') return close();
        if (!['Escape', 'ArrowUp', 'ArrowDown', 'Home', 'End', 'Enter', ' '].includes(event.key)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        if (event.key === 'Escape') {
            close();
            select.focus({preventScroll: true});
        } else if (event.key === 'Enter' || event.key === ' ') {
            items[index]?.click();
        } else {
            const next = event.key === 'Home' ? 0 : event.key === 'End' ? items.length - 1 :
                index + (event.key === 'ArrowDown' ? 1 : -1);
            items[Math.max(0, Math.min(items.length - 1, next))].focus();
        }
    }, true);
    window.addEventListener('resize', close);
    window.addEventListener('blur', close);
    window.addEventListener('scroll', event => {
        if (!active || event.target === active.menu) return;
        const {select, rect} = active;
        if (select.getBoundingClientRect().top !== rect.top) close();
    }, true);
}
