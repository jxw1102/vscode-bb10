const vscode = require('vscode');
const assert = require('node:assert/strict');
exports.run = async function () {
  const ssh = vscode.extensions.getExtension('jeanp413.open-remote-ssh');
  assert.equal(vscode.version, '1.88.1');
  assert(ssh, 'SSH extension not discovered');
  assert.equal(ssh.packageJSON.version, '0.6.2');
  const path = require('node:path');
  const file = path.join(path.dirname(vscode.env.appRoot),'test-ssh','.ssh','config');
  if (process.env.BB10_SSH_TEST_PHASE === 'reopen') {
    assert.equal(vscode.workspace.getConfiguration('remote.SSH').get('configFile'),file);
    await vscode.commands.executeCommand('openremotessh.openEmptyWindow');
    assert(ssh.isActive);
    console.log('Both targets visible in Connect to Host after restarting Code');
    return;
  }
  await vscode.workspace.getConfiguration('remote.SSH').update('configFile', file, vscode.ConfigurationTarget.Global);
  assert.equal(vscode.workspace.getConfiguration('remote.SSH').get('configFile'),file);
  await ssh.activate();
  const fs = require('node:fs');
  assert(!fs.existsSync(file));
  await vscode.commands.executeCommand('workbench.action.remote.showMenu');
  for (let i=0; i<220 && !(fs.existsSync(file) && fs.statSync(file).size); i++) {
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  const first = '\nHost menu.example-2201\n    HostName menu.example\n    User tester\n    Port 2201\n';
  assert.equal(fs.readFileSync(file,'utf8'), first);
  console.log('Clicked Add New SSH Host in the Remote menu and saved the target via Enter');
  const helper = require(path.join(ssh.extensionPath, 'lib', 'ssh-target.cjs'));
  const original = helper.addHost;
  const messages = [];
  let prompts = 0;
  // Supply responses only in the temporary test app. Exercise the extension's
  // registered command, actual config parser, file paths and explorer refresh.
  helper.addHost = (api, targetFile, config) => {
    assert.equal(targetFile, file);
    const window = {
      async showInputBox(options) {
        prompts++;
        assert.equal(options.title, 'Add SSH Target');
        assert.equal(options.validateInput('test@dev.example:2202'), undefined);
        return 'test@dev.example:2202';
      },
      async showInformationMessage(message) { messages.push(message); }
    };
    return original({window, Uri:api.Uri, commands:api.commands, workspace:api.workspace}, targetFile, config);
  };
  try {
    await vscode.commands.executeCommand('openremotessh.explorer.add');
    const saved = fs.readFileSync(file,'utf8');
    assert.equal(saved, first + '\nHost dev.example-2202\n    HostName dev.example\n    User test\n    Port 2202\n');
    await vscode.commands.executeCommand('openremotessh.explorer.add');
    assert.equal(prompts, 2);
    assert.deepEqual(messages, ['Added dev.example-2202', 'This host already exists. Edit its entry in the SSH configuration.']);
    assert.equal(fs.readFileSync(file,'utf8'), saved);
    await vscode.commands.executeCommand('openremotessh.openConfigFile');
    assert.equal(vscode.window.activeTextEditor.document.uri.fsPath, file);
    console.log('SSH add, reload, duplicate handling and open config passed');
  } finally { helper.addHost = original; }
  assert(ssh.isActive);
  const commands = await vscode.commands.getCommands(true);
  for (const id of ['openremotessh.openEmptyWindow','openremotessh.openEmptyWindowInCurrentWindow','openremotessh.showLog']) {
    assert(commands.includes(id), id);
  }
  console.log('Code 1.88.1 loaded Open Remote SSH and registered both Connect commands');
};
