'use strict';
const fs = require('node:fs/promises');
const path = require('node:path');
const vscode = require('vscode');
const template = require('./profile.json');

function options(runtime, inherited) {
  const env = {};
  for (const [key, value] of Object.entries(template.env)) {
    env[key] = value.replaceAll('${env:BB10_CODE_RUNTIME}', runtime);
  }
  const paths = env.PATH.replace('${env:PATH}', inherited || '/bin:/usr/bin').split(':');
  env.PATH = Array.from(new Set(paths.filter(Boolean))).join(':');
  return {name:'BerryCore', shellPath:template.path, env};
}

exports.activate = context => {
  const fallback = () => new vscode.TerminalProfile({name:'sh', shellPath:template.path});
  async function provideTerminalProfile() {
    if (vscode.env.remoteName) return fallback();
    const root = template.env.NATIVE_TOOLS;
    const bin = await fs.stat(path.join(root, 'bin')).catch(() => undefined);
    if (!bin?.isDirectory()) {
      void vscode.window.showWarningMessage('BerryCore is unavailable at ' + root + '. Opening sh.');
      return fallback();
    }
    if (!context.globalState.get('trustedSharedTools', false)) {
      const choice = await vscode.window.showWarningMessage(
        'Trust BerryCore tools in ' + root + '? Other apps can change files in shared storage.',
        {modal:true}, 'Trust BerryCore', 'Use sh');
      if (choice !== 'Trust BerryCore') return fallback();
      await context.globalState.update('trustedSharedTools', true);
    }
    const runtime = path.resolve(vscode.env.appRoot, '..', '..');
    return new vscode.TerminalProfile(options(runtime, process.env.PATH));
  }
  context.subscriptions.push(
    vscode.window.registerTerminalProfileProvider('cyberberry.berrycore.shell', {provideTerminalProfile}),
    vscode.commands.registerCommand('_cyberberry.berrycore.taskEnvironment', async () => {
      // A task must never grant access to shared storage. Only an interactive
      // terminal can ask the user to trust this installation.
      if (vscode.env.remoteName || !vscode.workspace.isTrusted ||
          !context.globalState.get('trustedSharedTools', false)) return;
      return (await provideTerminalProfile()).options.env;
    })
  );
};
