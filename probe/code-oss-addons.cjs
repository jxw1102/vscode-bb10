const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {createRequire} = require('node:module');

async function main() {
  const app = process.argv[2];
  assert(app, 'Pass the workbench app directory.');
  const load = createRequire(path.join(path.resolve(app), 'package.json'));
  load('./out/bootstrap.js').enableASARSupport();
  const sqlite3 = load('@vscode/sqlite3');
  const spdlog = load('@vscode/spdlog');
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'bb10-addons-'));
  const dbPath = path.join(root, 'workspace.db');

  function database() {
    return new sqlite3.Database(dbPath);
  }

  function run(db, method, ...args) {
    return new Promise((resolve, reject) => {
      db[method](...args, (error, value) => (error ? reject(error) : resolve(value)));
    });
  }

  try {
    let db = database();
    try {
      await run(db, 'exec', 'CREATE TABLE workspace ("key" TEXT PRIMARY KEY, "value" TEXT)');
      await run(db, 'run', 'INSERT INTO workspace VALUES (?, ?)', 'active', 'local-file');
    } finally {
      await run(db, 'close');
    }
    db = database();
    try {
      const row = await run(db, 'get', 'SELECT "value" FROM workspace WHERE "key" = ?', 'active');
      assert.deepEqual(row, {value: 'local-file'});
    } finally {
      await run(db, 'close');
    }

    const logfile = path.join(root, 'workbench.log');
    const logger = await spdlog.createRotatingLogger('bb10-probe', logfile, 8192, 1);
    logger.info('BB10_CODE_OSS_LOG_OK');
    logger.flush();
    assert.match(await fs.readFile(logfile, 'utf8'), /BB10_CODE_OSS_LOG_OK/);
    logger.drop();

    const watchdog = load.resolve('native-watchdog');
    const child = spawnSync(process.execPath, [
      '-e', 'const watchdog = require(process.argv[1]); watchdog.start(process.ppid); watchdog.exit(41);',
      watchdog,
    ], {env: {...process.env, ELECTRON_RUN_AS_NODE: '1'}, encoding: 'utf8', timeout: 5000});
    assert.ifError(child.error);
    assert.equal(child.status, 41, child.stderr);
    console.log('SQLite persistence, rotating logs, and the extension-host watchdog passed.');
  } finally {
    await fs.rm(root, {recursive: true, force: true});
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
