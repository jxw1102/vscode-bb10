// Exercise the packaged preload with a missing animation callback on QNX.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const handlers = {};
const reports = [];
let now = 0, tick, draw, recoveries = 0;
const window = {addEventListener(name, fn) { (handlers[name] ??= []).push(fn); }};
window.top = window;
const electron = {
    ipcRenderer: {on(name, fn) { handlers[name] = fn; }, send(...args) { reports.push(args); }},
    webFrame: {recoverQnxFrame() { ++recoveries; return true; }},
};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), {
    window, document: {hidden: false, addEventListener() {}},
    location: {href: 'app://obsidian.md/index.html'},
    require(name) { assert.equal(name, 'electron'); return electron; },
    performance: {now: () => now},
    requestAnimationFrame(fn) { draw = fn; },
    setInterval(fn, ms) { assert.equal(ms, 100); tick = fn; return 1; },
    clearInterval() { tick = null; }
});
for (const handler of handlers.wheel) handler({isTrusted: true});
for (now = 100; now <= 300; now += 100) tick();
assert.equal(recoveries, 1);
assert.equal(tick, null);
draw();
assert.deepEqual(reports, [['bb10:paint', 1, 0, -1], ['bb10:paint', 1, 1, 400]]);
console.log('Passed Obsidian preload recovery and subsequent frame');

now = 2000;
handlers['bb10:check-frame']();
draw();
assert.deepEqual(reports.at(-1), ['bb10:frame-received']);
handlers['bb10:check-frame']();
for (now = 2100; now <= 2300; now += 100) tick();
assert.equal(recoveries, 2);
assert.deepEqual(reports.at(-1), ['bb10:paint', 1, 1, -1]);
draw();
assert.deepEqual(reports.at(-1), ['bb10:paint', 1, 2, 400]);
console.log('Passed browser-triggered recovery without a DOM input event');
