const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const vscode = require('vscode');

async function waitForEvent(subscribe, action) {
  let subscription;
  let timeout;
  try {
    return await new Promise((resolve, reject) => {
      subscription = subscribe(resolve);
      timeout = setTimeout(() => reject(new Error('Workbench operation timed out.')), 30000);
      action();
    });
  } finally {
    subscription?.dispose();
    clearTimeout(timeout);
  }
}

async function checkWebview(root) {
  const script = vscode.Uri.joinPath(root, 'bb10-webview.js');
  await vscode.workspace.fs.writeFile(script, Buffer.from(
    'acquireVsCodeApi().postMessage(document.body.textContent.trim());'));
  const panel = vscode.window.createWebviewPanel(
    'bb10OfflineSmoke', 'Offline probe', vscode.ViewColumn.Beside,
    {enableScripts: true, localResourceRoots: [root]});
  try {
    const result = await waitForEvent(panel.webview.onDidReceiveMessage, () => {
      const source = panel.webview.cspSource;
      const uri = panel.webview.asWebviewUri(script).toString();
      panel.webview.html =
        `<!DOCTYPE html><html><head><meta charset="utf-8">
        <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src ${source};">
        </head><body>BB10_LOCAL_WEBVIEW<script src="${uri}"></script></body></html>`;
    });
    assert.equal(result, 'BB10_LOCAL_WEBVIEW');
  } finally {
    panel.dispose();
  }
}

async function checkTerminal(root) {
  const output = vscode.Uri.joinPath(root, 'terminal-output.txt');
  let terminal;
  try {
    await waitForEvent(listener => vscode.window.onDidCloseTerminal(closed => {
      if (closed === terminal)
        listener();
    }), () => {
      terminal = vscode.window.createTerminal({
        name: 'Offline terminal probe',
        shellPath: '/bin/sh',
        shellArgs: ['-c', 'printf BB10_LOCAL_TERMINAL > "$1"', 'bb10-probe', output.fsPath],
        cwd: root,
      });
    });
    assert.equal(terminal.exitStatus?.code, 0);
    assert.equal(Buffer.from(await vscode.workspace.fs.readFile(output)).toString(), 'BB10_LOCAL_TERMINAL');
  } finally {
    terminal?.dispose();
  }
}

exports.run = async function run() {
  const requested = process.env.BB10_WORKBENCH_TEST_ROOT;
  const folders = vscode.workspace.workspaceFolders ?? [];
  const workspace = requested
    ? vscode.workspace.getWorkspaceFolder(vscode.Uri.file(requested))
    : folders.length === 1 ? folders[0] : undefined;
  assert.equal(workspace?.uri.scheme, 'file', 'Open the local workspace directory for the probe.');
  const directory = await fs.mkdtemp(path.join(workspace.uri.fsPath, 'bb10-probe-'));
  const root = vscode.Uri.file(directory);
  try {
    const fixture = vscode.Uri.joinPath(root, 'bb10-offline.txt');
    await vscode.workspace.fs.writeFile(fixture, Buffer.from('local fixture\n'));
    const document = await vscode.workspace.openTextDocument(fixture);
    const editor = await vscode.window.showTextDocument(document);
    assert(await editor.edit(edit => edit.insert(new vscode.Position(0, 0), 'BlackBerry ')));
    assert(await document.save());
    assert.equal(Buffer.from(await vscode.workspace.fs.readFile(fixture)).toString(),
      'BlackBerry local fixture\n');
    const pattern = new vscode.RelativePattern(root, 'bb10-offline.txt');
    assert((await vscode.workspace.findFiles(pattern)).some(uri => uri.fsPath === fixture.fsPath));
    await checkWebview(root);
    await checkTerminal(root);
  } finally {
    await fs.rm(directory, {recursive: true, force: true});
  }
  console.log('BB10_CODE_OSS_OFFLINE_OK');
};
