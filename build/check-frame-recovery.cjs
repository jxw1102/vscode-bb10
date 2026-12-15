// Replay the lost animation callback observed on the Passport in build 69.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(__dirname + '/../ports/code-oss-1.88.1/input-health.js', 'utf8');
let now = 0, tick, frame, recoveries = 0, available = true;
const handlers = {}, reports = [];
const document = { hidden: false, addEventListener: (key, fn) => { handlers[key] = fn; } };
const observe = vm.runInNewContext(source + '\nobserveWorkbenchInput', {
    window: document, document, performance: { now: () => now },
    requestAnimationFrame(fn) { assert(!frame); frame = fn; },
    setInterval(fn, ms) { assert.equal(ms, 100); assert(!tick); tick = fn; return 1; },
    clearInterval(id) { if (id !== undefined) assert.equal(id, 1); tick = null; }
});
observe((...args) => reports.push(args), () => { ++recoveries; return available; });
function step(turns = 1) {
    for (let i = 0; i < turns; ++i) { now += 100; if (tick) tick(); }
}
function draw() { const callback = frame; frame = null; callback(); }
function press() { handlers.pointerdown({ isTrusted: true }); }
handlers.pointerdown({ isTrusted: false });
step(5);
assert(!frame);
for (let i = 0; i < 71; ++i) { press(); now += 16; draw(); }
assert.equal(recoveries, 0);
for (let i = 0; i < 28; ++i) press();
step(2);
assert.equal(recoveries, 0);
step();
assert.deepEqual(reports.at(-1), [99, 71, -1]);
assert.equal(recoveries, 1);
step(20);
assert.equal(recoveries, 1);
draw();
assert.deepEqual(reports.at(-1), [99, 72, 2300]);
handlers.keydown({ isTrusted: true });
step(2);
now += 5000; // A busy renderer stalls timers as well.
step();
assert.equal(recoveries, 1);
document.hidden = true;
handlers.visibilitychange();
step(25);
document.hidden = false;
handlers.visibilitychange();
step(2);
assert.equal(recoveries, 1);
draw();
press();
available = false;
step(3);
assert.equal(recoveries, 2);
available = true;
step(9);
assert.equal(recoveries, 2);
step();
assert.equal(recoveries, 3);
draw();
assert.equal(tick, null);
step(10);
const hover = {isTrusted:true, pointerType:'mouse', target:{closest: () => null}};
handlers.pointerover(hover);
assert(!frame);
hover.target.closest = selector => selector.includes('.monaco-menu');
handlers.pointerover({...hover, pointerType:'touch'});
assert(!frame);
for (let i=0; i<10; ++i) handlers.pointerover(hover);
step(3);
assert.equal(recoveries, 4);
draw();
handlers.wheel({isTrusted:true});
assert(tick);
handlers.pagehide();
assert.equal(tick, null);
console.log('Passed stalled frame 71, resumed drawing, hidden window, long task, cooldown and teardown');
