const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const {setTimeout: delay} = require('node:timers/promises');

async function focusCheck(target, filename) {
  const socket = new WebSocket(target.webSocketDebuggerUrl);
  const timeout = {signal: AbortSignal.timeout(3000)};
  try {
    await once(socket, 'open', timeout);
    const reply = once(socket, 'message', timeout);
    socket.send(JSON.stringify({
      id: 1,
      method: 'Runtime.evaluate',
      params: {
        expression: `Boolean(document.querySelector('.monaco-workbench') &&
          Array.from(document.querySelectorAll('.tab.active'))
            .some(tab => tab.textContent.includes(${JSON.stringify(filename)})))`,
        returnByValue: true,
      },
    }));
    const [message] = await reply;
    return JSON.parse(message.data).result?.result?.value === true;
  } finally {
    socket.close();
  }
}

async function main() {
  const [electron, app] = process.argv.slice(2);
  assert(electron && app, 'Pass the host Electron binary and packaged Code - OSS app.');
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'bb10-workbench-'));
  const file = path.join(root, 'bb10-check.mjs');
  await fs.writeFile(file, 'export const platform = "BlackBerry 10";\n');

  const child = spawn(path.resolve(electron), [
    path.resolve(app),
    '--new-window',
    '--skip-welcome',
    '--skip-release-notes',
    '--remote-debugging-address=127.0.0.1',
    '--remote-debugging-port=0',
    '--user-data-dir', path.join(root, 'userdata'),
    '--extensions-dir', path.join(root, 'extensions'),
    file,
  ], {stdio: ['ignore', 'pipe', 'pipe']});

  let logs = '';
  let failure;
  let debugPort;
  child.on('error', error => { failure = error; });
  for (const stream of [child.stdout, child.stderr]) {
    stream.on('data', chunk => {
      logs = (logs + chunk.toString()).slice(-8192);
      debugPort ??= /DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)/.exec(logs)?.[1];
    });
  }

  try {
    const deadline = Date.now() + 45000;
    while (Date.now() < deadline) {
      if (failure) {
        throw failure;
      }
      if (child.exitCode !== null || child.signalCode !== null) {
        assert.fail(`Electron exited before the workbench opened.\n${logs}`);
      }
      if (debugPort) {
        const response = await fetch(`http://127.0.0.1:${debugPort}/json/list`);
        for (const target of await response.json()) {
          if (target.type === 'page' && await focusCheck(target, path.basename(file))) {
            console.log('The packaged desktop workbench opened a JavaScript file with host Electron.');
            return;
          }
        }
      }
      await delay(250);
    }
    assert.fail(`The workbench did not open the fixture within 45 seconds.\n${logs}`);
  } finally {
    if (child.pid && child.exitCode === null && child.signalCode === null) {
      const stopped = once(child, 'close');
      child.kill();
      const completed = await Promise.race([stopped.then(() => true), delay(3000, false)]);
      if (!completed) {
        child.kill('SIGKILL');
        await stopped;
      }
    }
    await fs.rm(root, {recursive: true, force: true});
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
