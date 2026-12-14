// Exercise the factory from the actual staged extension against Passport paths.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path').posix;
const crypto = require('node:crypto');
const source = fs.readFileSync(process.argv[2], 'utf8');
const start = source.indexOf('dH=()=>{if(process.platform!=="qnx")');
const end = source.indexOf(';async function fH(', start);
assert.ok(start !== -1 && end > start);
const factory = new Function('process','Oe','t6','eT','let r6=0;return '+source.slice(start+3,end));
const temp = '/accounts/1000/appdata/org.codeoss.bb10.legacy.testDev_bb10_legacy9aab3a42/data/tmp';
const next = factory({platform:'qnx',pid:554328102}, path, temp, crypto);
const names = new Set();
for (let i=0;i<512;i++) {
    const socket = next();
    assert.equal(path.dirname(socket),temp);
    assert.ok(Buffer.byteLength(socket)<=103);
    assert.match(path.basename(socket),/^d-[\w-]{12}$/);
    names.add(socket);
}
assert.equal(names.size,512);
assert.throws(factory({platform:'qnx'},path,temp+'éééééé',crypto),/103 bytes/);
const linux = factory({platform:'linux',pid:123},path,'/tmp',crypto);
assert.match(linux(),/^\/tmp\/node-cdp\.123-[0-9a-f]{8}-0\.sock$/);
console.log(names.size,'distinct debugger sockets',Buffer.byteLength(next()),'bytes each');
const bootloader = fs.readFileSync(require('node:path').join(require('node:path').dirname(process.argv[2]), 'bootloader.js'), 'utf8');
const env = {CHROME_EXE_PATH:'/runtime/electron', LD_LIBRARY_PATH:'/runtime', TMPDIR:temp};
const helpers = [...bootloader.matchAll(/env:\{\.\.\.\((process.platform==="qnx"\?\{[^}]+\}:\{\})\),NODE_/g)];
assert.equal(helpers.length,2);
for (const [,expr] of helpers) {
    const run = new Function('process','return '+expr);
    const parent = {...env, NODE_OPTIONS:'--require bootloader.js'};
    assert.deepEqual(run({platform:'qnx',env:parent}), env);
    assert.deepEqual(run({platform:'linux',env:parent}), {});
}
console.log('Verified both helper environments');
