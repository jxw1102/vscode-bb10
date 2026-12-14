const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');

const binary = process.argv[2] ? path.resolve(process.argv[2]) : 'git';
const work = fs.mkdtempSync(path.join(os.tmpdir(), 'bb10-git-'));
const env = {
  ...process.env,
  GIT_CONFIG_NOSYSTEM: '1',
  GIT_CONFIG_GLOBAL: path.join(work, 'gitconfig'),
  GIT_TERMINAL_PROMPT: '0',
  LC_ALL: 'C',
};

function git(args, cwd = work) {
  const result = spawnSync(binary, args, {cwd, env, encoding: 'utf8'});
  if (result.error) {
    throw result.error;
  }
  assert.equal(result.status, 0, `${args.join(' ')}: ${result.stderr}`);
  return result.stdout;
}

const repository = path.join(work, 'workspace');
const clone = path.join(work, 'clone');
const filename = path.join(repository, 'file.txt');
const identity = ['-c', 'user.name=BB10 Probe', '-c', 'user.email=probe@example.invalid'];

try {
  assert.match(git(['--version']), /^git version /);
  git(['init', '-b', 'main', repository]);
  fs.writeFileSync(filename, 'one\n');
  git(['add', 'file.txt'], repository);
  git([...identity, 'commit', '-m', 'Initial commit'], repository);
  const base = git(['rev-parse', 'HEAD'], repository).trim();

  fs.appendFileSync(filename, 'two\n');
  assert.match(git(['status', '--porcelain=v2'], repository), /\.M.*file\.txt/);
  assert.match(git(['diff', '--', 'file.txt'], repository), /\+two/);
  git(['add', 'file.txt'], repository);
  assert.match(git(['diff', '--cached', '--', 'file.txt'], repository), /\+two/);
  git([...identity, 'commit', '-m', 'Add second line'], repository);
  assert.match(git(['blame', '--line-porcelain', 'file.txt'], repository), /summary Add second line/);

  git(['clone', '--no-local', repository, clone]);
  assert.equal(git(['show', 'HEAD:file.txt'], clone), 'one\ntwo\n');
  git(['switch', '-c', 'topic', base], repository);
  fs.appendFileSync(filename, 'topic\n');
  git(['add', 'file.txt'], repository);
  git([...identity, 'commit', '-m', 'Topic commit'], repository);
  git(['fetch', 'origin', 'topic'], clone);
  assert.equal(git(['show', 'FETCH_HEAD:file.txt'], clone), 'one\ntopic\n');
  console.log('Git status, index, diff, commit, blame, branch, and local clone/fetch passed.');
} finally {
  fs.rmSync(work, {recursive: true, force: true});
}
