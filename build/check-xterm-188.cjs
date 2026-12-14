// Test both copies of the packaged Code 1.88.1 terminal, including ASAR offsets.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const data = fs.readFileSync(process.argv[2]);
const header = JSON.parse(data.subarray(16, 16 + data.readUInt32LE(12)));
for (const path of ['@xterm/addon-serialize/lib/addon-serialize.js', '@xterm/xterm/lib/xterm.js']) {
    const file = path.split('/').reduce((entry, part) => entry.files[part], header);
    const offset = 8 + data.readUInt32LE(4) + Number(file.offset);
    const source = data.subarray(offset, offset + file.size).toString();
    const mod = {exports: {}};
    new Function('module', 'exports', source)(mod, mod.exports);
    assert.equal(typeof mod.exports[path.includes('serialize') ? 'SerializeAddon' : 'Terminal'], 'function');
    const loop = source.match(/t=\[0,95,135,175,215,255\];.{1,150}?\}\)\}/);
    assert.ok(loop);
    const channels = {toCss: Array.of, toRgba: Array.of};
    const colors = new Function('n','o', 'const e=[];let ' + loop[0] + 'return e;')({channels}, {channels});
    assert.equal(colors.length, 216);
    const levels = [0, 95, 135, 175, 215, 255];
    colors.forEach(({css, rgba}, i) => {
        const rgb = [levels[Math.floor(i/36)], levels[Math.floor(i/6)%6], levels[i%6]];
        assert.deepEqual(css, rgb);
        assert.deepEqual(rgba, rgb);
    });
    console.log(path, 'loaded, 216 colors verified');
}
