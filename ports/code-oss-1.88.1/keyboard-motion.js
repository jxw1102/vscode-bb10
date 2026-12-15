// BB10 can announce the final keyboard size before Navigator reports
// intermediate positions. Reserve space immediately and coalesce retreats.
let retreatTimer;
let openingUntil = 0;
function keyboardMoved(height) {
    clearTimeout(retreatTimer);
    const now = performance.now();
    if (height >= keyboardHeight) {
        if (height > keyboardHeight) openingUntil = now + 300;
        applyHeight(height);
        return;
    }
    // A real dismissal or switch to a smaller keyboard must still settle
    // even if the last notification was sent while a menu held focus.
    retreatTimer = setTimeout(() => applyHeight(height),
        Math.max(140, openingUntil - now));
}
