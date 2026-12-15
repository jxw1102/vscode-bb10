// Moving focus from an editor into a context menu can hide the BB10
// keyboard. Defer shrinking the inset, but never let a taller keyboard cover the strip.
let menuOpen = false;
let pendingHeight;
let appliedInset;
function applyHeight(height) {
    if (menuOpen && height < keyboardHeight) {
        pendingHeight = height;
        return;
    }
    pendingHeight = undefined;
    keyboardHeight = height;
    if (updateInset()) window.dispatchEvent(new Event('resize'));
}
window.addEventListener('bb10-menu-open', () => { menuOpen = true; });
window.addEventListener('bb10-menu-close', () => {
    menuOpen = false;
    // Leave the context view's cleanup stack before dispatching a resize.
    queueMicrotask(() => {
        if (pendingHeight !== undefined) applyHeight(pendingHeight);
    });
});
