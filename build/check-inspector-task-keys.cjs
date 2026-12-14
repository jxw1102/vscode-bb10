// Test the exact JS hook embedded by Node's js2c step, including 32-bit wrap.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const source = fs.readFileSync(process.argv[2], 'utf8');
const calls = [];
const inspector = {};
for (const name of ['Scheduled','Started','Finished','Canceled']) {
    inspector['asyncTask'+name] = (...args) => calls.push([name,...args]);
}
function load(code, hooks, platform='qnx',bits=32) {
    const mod = {exports:{}};
    const run = new Function('module','primordials','internalBinding','require','process',code);
    run(mod,{SafeMap:Map,SafeSet:Set},name=>name==='config'?{bits}:inspector,()=>hooks,
        {platform,emitWarning:()=>calls.push(['warning'])});
    return mod.exports;
}
let callbacks;
const hooks = {createHook: c => { callbacks=c; return {enable(){},disable(){}}; }};
const hook = load(source.replace('next === 0x7fffffff','next === 3'),hooks);
hook.enable();
const a=1,b=2**31+1,c=2**32+1;
callbacks.init(a,'Timeout');
callbacks.init(b,'Immediate');
callbacks.init(c,'PROMISE');
callbacks.before(c);
callbacks.after(c);
callbacks.destroy(c);
callbacks.before(a);
callbacks.after(a);
callbacks.destroy(b);
callbacks.init(c,'Timeout');
callbacks.init(b,'Immediate');
assert.deepEqual(calls,[
    ['Scheduled','Timeout',1,true],['Scheduled','Immediate',2,true],
    ['Started',1],['Finished',1],['Canceled',2],
    ['Scheduled','Timeout',3,true],['Scheduled','Immediate',2,true],
]);
hook.disable();
hook.enable();
callbacks.before(a);
callbacks.destroy(c);
assert.equal(calls.length,7);
hook.disable();
calls.length=0;
load(source,hooks,'linux',32).enable();
assert.deepEqual(calls,[['warning']]);
calls.length=0;
const real=load(source,require('node:async_hooks'));
real.enable();
setImmediate(()=>{
    setTimeout(()=>{
        real.disable();
        for (const kind of ['Scheduled','Started','Finished','Canceled'])
            assert.ok(calls.some(([type])=>type===kind),kind);
        console.log('Verified collision handling, wrap, reattachment and live timers');
    },10);
});
