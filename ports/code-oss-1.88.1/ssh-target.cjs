// BB10 first-run setup for Open Remote - SSH. This file runs in the UI extension host.
'use strict';
const fs = require('node:fs/promises');
const path = require('node:path');
const net = require('node:net');

function parseTarget(input) {
  // Interpret a small set of SSH options as config fields. Never run input.
  if (/[^\x20-\x7e\t]/.test(input)) return;
  const words = input.trim().split(/[ \t]+/);
  let login, portOption;
  if (words[0] === 'ssh') {
    words.shift();
    while (words.length > 1) {
      const flag = /^-([lp])(.*)$/.exec(words.shift());
      if (!flag) return;
      const value = flag[2] || words.shift();
      if (flag[1] === 'p') {
        if (portOption || !/^[0-9]{1,5}$/.test(value)) return;
        portOption = value;
      } else {
        if (login || !/^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$/.test(value)) return;
        login = value;
      }
    }
  }
  if (words.length !== 1) return;
  const match = /^(?:([a-zA-Z0-9_][a-zA-Z0-9_.-]*)@)?(\[[0-9a-fA-F:]+\]|[a-zA-Z0-9_][a-zA-Z0-9._-]*)(?::([0-9]{1,5}))?$/.exec(words[0]);
  if (!match) return;
  const [, inlineUser, address, inlinePort] = match;
  if ((login && inlineUser) || (portOption && inlinePort)) return;
  const user = login || inlineUser;
  const port = portOption || inlinePort;
  const ipv6 = address.startsWith('[');
  const host = ipv6 ? address.slice(1, -1) : address;
  if ((ipv6 && net.isIP(host) !== 6) || (port && (+port < 1 || +port > 65535))) return;
  const alias = (ipv6 ? 'ipv6-' + host.replace(/:/g, '-') : host) + (port ? '-' + Number(port) : '');
  const lines = ['Host ' + alias, '    HostName ' + host];
  if (user) lines.push('    User ' + user);
  if (port) lines.push('    Port ' + Number(port));
  return {alias, block:lines.join('\n') + '\n'};
}

async function ensureConfig(file) {
  await fs.mkdir(path.dirname(file), {recursive:true, mode:0o700});
  try { await fs.writeFile(file, '', {flag:'wx', mode:0o600}); }
  catch (e) { if (e.code !== 'EEXIST') throw e; }
}

// On a slow device a second tap can arrive while the first write is pending.
const pending = new Map();
function addHost(vscode, file, config) {
  if (pending.has(file)) return pending.get(file);
  const task = promptAndSave(vscode, file, config).finally(() => pending.delete(file));
  pending.set(file, task);
  return task.then(async result => {
    if (!result) return;
    const {alias} = result;
    const action = await vscode.window.showInformationMessage('Added ' + alias, 'Connect');
    if (action === 'Connect') {
      await vscode.commands.executeCommand('openremotessh.explorer.emptyWindowInCurrentWindow', {hostname:alias});
    }
  });
}

async function promptAndSave(vscode, file, config) {
  const input = await vscode.window.showInputBox({
    title:'Add SSH Target',
    placeHolder:'user@hostname:port or ssh -p 2222 user@hostname',
    validateInput: value => parseTarget(value) ? undefined : 'Use user@host, user@host:port or ssh [-p port] [-l user] host. Ports must be 1–65535.'
  });
  if (!input) return;
  const target = parseTarget(input);
  if (!target) return;
  const uri = vscode.Uri.file(file);
  if (vscode.workspace.textDocuments.some(doc => doc.isDirty && doc.uri.toString() === uri.toString())) {
    await vscode.window.showWarningMessage('Save your SSH configuration before adding a host.');
    return;
  }
  await ensureConfig(file);
  const hosts = (await config.loadFromFS()).getAllConfiguredHosts();
  if (hosts.some(h => h.toLowerCase() === target.alias.toLowerCase())) {
    await vscode.commands.executeCommand('vscode.open', uri);
    await vscode.window.showInformationMessage('This host already exists. Edit its entry in the SSH configuration.');
    return;
  }
  await fs.appendFile(file, '\n' + target.block, {mode:0o600});
  await vscode.commands.executeCommand('openremotessh.explorer.refresh');
  return target;
}
module.exports = {parseTarget, ensureConfig, addHost};
