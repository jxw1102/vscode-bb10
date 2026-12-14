const assert = require('node:assert/strict');
const {once} = require('node:events');
const {watch} = require('node:fs');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {setTimeout: delay} = require('node:timers/promises');

async function main() {
  const packageDir = process.argv[2];
  assert(packageDir, 'Pass the directory of the @parcel/watcher package with the native addon installed.');
  const watcher = require(path.resolve(packageDir));
  const root = await fs.mkdtemp(path.join(await fs.realpath(os.tmpdir()), 'bb10-watcher-'));
  const workspace = path.join(root, 'workspace');
  const nested = path.join(workspace, 'nested');
  const ignored = path.join(workspace, 'ignored.txt');
  const first = path.join(nested, 'first.txt');
  const second = path.join(nested, 'second.txt');
  const snapshot = path.join(root, 'snapshot');
  const options = {backend: 'inotify', ignore: [ignored]};
  let subscription;
  let watchError;
  const events = [];

  async function expectEvent(type, filename) {
    const deadline = Date.now() + 5000;
    while (Date.now() < deadline) {
      if (watchError) {
        throw watchError;
      }
      const index = events.findIndex(event => event.type === type && event.path === filename);
      if (index >= 0) {
        events.splice(index, 1);
        return;
      }
      await delay(25);
    }
    assert.fail(`Missing ${type} for ${filename}. Received ${JSON.stringify(events)}`);
  }

  try {
    await fs.mkdir(nested, {recursive: true});
    await assert.rejects(watcher.subscribe(path.join(workspace, 'missing'), () => {}, options));
    subscription = await watcher.subscribe(workspace, (error, batch) => {
      if (error) {
        watchError = error;
      } else {
        events.push(...batch);
      }
    }, options);

    await fs.writeFile(ignored, 'ignore');
    await fs.writeFile(first, 'create');
    await expectEvent('create', first);
    await fs.appendFile(first, ' update');
    await expectEvent('update', first);
    await fs.rename(first, second);
    await expectEvent('delete', first);
    await expectEvent('create', second);
    await fs.unlink(second);
    await expectEvent('delete', second);
    assert(!events.some(event => event.path === ignored), 'The ignored file appeared in the event stream.');
    await subscription.unsubscribe();
    subscription = undefined;

    await watcher.writeSnapshot(workspace, snapshot, options);
    await fs.writeFile(first, 'snapshot');
    const changes = await watcher.getEventsSince(workspace, snapshot, options);
    assert(changes.some(event => event.type === 'create' && event.path === first));

    const fileWatcher = watch(first);
    try {
      const event = once(fileWatcher, 'change', {signal: AbortSignal.timeout(5000)});
      await fs.appendFile(first, ' fs.watch');
      const [type, name] = await event;
      assert.equal(type, 'change');
      assert.equal(name, path.basename(first));
    } finally {
      fileWatcher.close();
    }

    console.log('Recursive events, ignore rules, snapshots, and fs.watch passed.');
  } finally {
    try {
      await subscription?.unsubscribe();
    } finally {
      await fs.rm(root, {recursive: true, force: true});
    }
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
