const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');

const binary = process.argv[2] && path.resolve(process.argv[2]);
assert(binary, 'Pass the ripgrep executable to test.');
const workspace = fs.mkdtempSync(path.join(os.tmpdir(), 'bb10-search-'));

function search(args, exitCode = 0) {
  const result = spawnSync(binary, args, {cwd: workspace, encoding: 'utf8'});
  if (result.error) {
    throw result.error;
  }
  assert.equal(result.status, exitCode, result.stderr);
  return result.stdout;
}

function matches(args) {
  return search(['--json', ...args])
    .trim()
    .split('\n')
    .map(line => JSON.parse(line))
    .filter(record => record.type === 'match')
    .map(record => record.data);
}

try {
  fs.writeFileSync(path.join(workspace, '.gitignore'), 'ignored.txt\n');
  fs.writeFileSync(path.join(workspace, 'visible.txt'), 'é needle=42\r\nnext\r\n');
  fs.writeFileSync(path.join(workspace, 'ignored.txt'), 'needle=55\n');
  fs.writeFileSync(path.join(workspace, '.hidden.txt'), 'needle=66\n');
  fs.writeFileSync(path.join(workspace, 'utf16.txt'), Buffer.from('\uFEFFwide text\n', 'utf16le'));

  const files = search(['--files', '--hidden', '--no-require-git']).trim().split('\n');
  assert(files.includes('visible.txt'));
  assert(files.includes('.hidden.txt'));
  assert(!files.includes('ignored.txt'));

  const [hit] = matches(['--fixed-strings', 'needle=', 'visible.txt']);
  assert.equal(hit.path.text, 'visible.txt');
  assert.equal(hit.line_number, 1);
  assert.equal(hit.submatches[0].start, Buffer.byteLength('é '));

  const [pcre] = matches(['--pcre2', '(?<=needle=)\\d+', 'visible.txt']);
  assert.equal(pcre.submatches[0].match.text, '42');

  const [multiline] = matches(['--multiline', '--crlf', '42\\r?\\nnext', 'visible.txt']);
  assert.equal(multiline.submatches[0].match.text, '42\r\nnext');

  const [encoded] = matches(['--encoding', 'utf-16le', 'wide text', 'utf16.txt']);
  assert.equal(encoded.submatches[0].match.text, 'wide text');

  search(['--fixed-strings', 'absent', 'visible.txt'], 1);
  console.log('File listing, ignore rules, JSON offsets, PCRE2, multiline, and UTF-16 passed.');
} finally {
  fs.rmSync(workspace, {recursive: true, force: true});
}
