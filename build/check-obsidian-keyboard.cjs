// Feed the packaged main process the same PPS size with both visibility states.
const assert = require('node:assert/strict');
const {EventEmitter} = require('node:events');
const fs = require('node:fs');
const vm = require('node:vm');
const app = new EventEmitter();
const heights = [];
let timer, status, release;
const file = {
    async read(buffer) {
        const bytesRead = buffer.write('@status\n[n]size:n:144\n[n]visible:b:' + status + '\n');
        if (status === 'false') await new Promise(resolve => { release = resolve; });
        return {bytesRead};
    },
    async close() {}
};
const context = {
    module: {}, Buffer,
    require: name => name === 'node:fs/promises' ? {open: async () => file} : require(name),
    setTimeout(fn, delay, id) { timer = () => fn(id); return 1; },
    clearTimeout() { timer = null; }
};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), context);
context.module.exports(app);
const send = height => app.emit('bb10-keyboard-height', height);
app.on('bb10-keyboard-height', value => heights.push(value));

(async () => {
    send(72);
    status = 'true';
    await timer();
    assert.deepEqual(heights, [72]);
    status = 'false';
    const old = timer();
    await new Promise(resolve => setImmediate(resolve));
    send(180);
    release();
    await old;
    assert.deepEqual(heights, [72, 180]);
    const hidden = timer();
    await new Promise(resolve => setImmediate(resolve));
    release();
    await hidden;
    assert.deepEqual(heights, [72, 180, 0]);
    assert.equal(timer, null);
    status = 'true';
    app.emit('bb10-keyboard-recheck');
    await new Promise(resolve => setImmediate(resolve));
    assert.deepEqual(heights, [72, 180, 0, 180]);
    assert.ok(timer);
    send(72);
    app.emit('will-quit');
    assert.equal(timer, null);
    console.log('Passed PPS keyboard visibility, stale snapshot, dismissal and teardown');
})().catch(err => { console.error(err); process.exitCode = 1; });
