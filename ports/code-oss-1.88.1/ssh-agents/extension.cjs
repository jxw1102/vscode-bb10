/* Copyright (c) Microsoft Corporation. All rights reserved.
 * Licensed under the MIT License. See LICENSE.txt in this directory.
 * Adapted from Code 1.150.0 extensions/copilot/src/extension/chatSessions/
 * vscode-node/copilotCLITerminalCommands.ts and copilotCLITerminalIntegration.ts
 * for the 1.88.1 UI extension host. Interactive sessions run on the SSH host.
 */
'use strict';
const vscode = require('vscode');
const { window, workspace, commands } = vscode;
const providers = [
  { label: 'GitHub Copilot', binary: 'copilot' },
  { label: 'Claude Code', binary: 'claude' },
  { label: 'Codex', binary: 'codex' },
  { label: 'Grok Build', binary: 'grok' },
  { label: 'Custom API', description: 'Copilot CLI with your provider', binary: 'copilot', custom: true }
];

function folders() {
  if (!workspace.isTrusted || vscode.env.remoteName !== 'ssh-remote') return [];
  return (workspace.workspaceFolders || []).filter(({uri}) =>
    uri.scheme === 'vscode-remote' && uri.authority.startsWith('ssh-remote+'));
}

// Only fixed strings are passed to the shell. Let the official interactive
// clients own sign-in, approval prompts, history and model selection.
function shellArgs(provider, resume, task) {
  const args = resume ? [provider.binary === 'codex' ? 'resume' : '--resume'] : [];
  // The prompt is a single argv value. Never interpolate editor text into
  // a shell program or send it to an interactive prompt with sendText.
  if (task) {
    if (provider.binary === 'copilot') args.push('--interactive');
    args.push(task);
  }
  const script = [
    'stop() { echo "$2"; echo "Press Enter to close."; read -r answer; exit "$1"; }',
    'PATH="$HOME/.local/bin:$HOME/.grok/bin:$HOME/.npm-global/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"; export PATH',
    'command -v "$1" >/dev/null 2>&1 || stop 127 "Install $1 on the SSH host and add it to PATH."'
  ];
  if (provider.custom) {
    script.push('if [ -z "$COPILOT_PROVIDER_BASE_URL" ] || [ -z "$COPILOT_MODEL" ]; then',
      'echo "Set COPILOT_PROVIDER_BASE_URL and COPILOT_MODEL in the SSH terminal environment."',
      'echo "Use COPILOT_PROVIDER_TYPE and COPILOT_PROVIDER_API_KEY if required by the provider."',
      'stop 2 "No custom model selected."; fi');
  } else if (provider.binary === 'copilot') {
    script.push('unset COPILOT_PROVIDER_BASE_URL COPILOT_PROVIDER_TYPE COPILOT_PROVIDER_API_KEY COPILOT_MODEL');
  }
  script.push('exec "$@"');
  return ['-c', script.join('\n'), 'ssh-agent-session', provider.binary, ...args];
}

function activate(context) {
  const sessions = new Map();
  const status = window.createStatusBarItem(vscode.StatusBarAlignment.Left, 45);
  status.text = '$(comment-discussion) Agent';
  status.tooltip = 'Open an agent on the SSH host';
  status.command = 'cyberberry.agents.open';
  const refresh = () => folders().length ? status.show() : status.hide();
  context.subscriptions.push(status, workspace.onDidChangeWorkspaceFolders(refresh),
    window.onDidCloseTerminal(terminal => sessions.delete(terminal)));
  refresh();
  const integrated = require("./chat.cjs").install(context,folders,providers,status);

  async function openTerminal(provider, resume = false, beside = false, editor) {
    const roots = folders();
    if (!roots.length) return;
    const folder = editor ? workspace.getWorkspaceFolder(editor.document.uri) : roots.length === 1 ? roots[0] :
      await window.showWorkspaceFolderPick({placeHolder: 'Choose an SSH project'});
    if (!folder || !folders().some(f => f.uri.toString() === folder.uri.toString())) return;
    let task;
    if (editor) {
      const doc = editor.document;
      if (doc.isClosed || doc.isDirty) {
        await window.showInformationMessage('Save this remote file before asking an agent about it.');
        return;
      }
      const version = doc.version;
      const selection = editor.selection;
      const file = workspace.asRelativePath(doc.uri, false);
      const lines = selection.isEmpty ? '' :
        ' lines ' + (selection.start.line + 1) + '–' +
          (selection.end.line + (selection.end.character === 0 ? 0 : 1));
      // Never pass terminal escapes or VS Code variable expressions from a filename.
      const reference = JSON.stringify(file).replaceAll('$', '\\u0024');
      const question = await window.showInputBox({
        title: provider.label + ' · ' + file + lines,
        prompt: 'Send a task and file reference to the remote CLI. Do not include secrets.',
        placeHolder: 'Explain this code or describe a change',
        validateInput: value => {
          if (!value.trim()) return 'Enter a task.';
          if (value.length > 4096) return 'Limit the task to 4096 characters.';
          if (/[\x00-\x1f\x7f]|\$\{/.test(value)) return 'Use plain text without control characters or variable expressions.';
        }
      });
      if (!question?.trim() || doc.isClosed || doc.isDirty || doc.version !== version ||
          !folders().some(f => f.uri.toString() === folder.uri.toString())) return;
      task = 'Task: ' + question.trim() + '\nWorkspace file: ' + reference + lines;
    }
    const options = {
      name: provider.label + ' · ' + folder.name, cwd: folder.uri,
      location: { viewColumn: beside ? vscode.ViewColumn.Beside : vscode.ViewColumn.Active },
      shellPath: '/bin/sh', shellArgs: shellArgs(provider, resume, task),
      iconPath: new vscode.ThemeIcon('comment-discussion'),
      message: 'SSH • ' + provider.label + '   |   Review changes in Source Control',
      isTransient: true
    };
    const terminal = window.createTerminal(options);
    sessions.set(terminal, folder.uri.toString());
    terminal.show();
  }

  async function pick(resume, editor) {
    const roots = folders();
    if (!roots.length) return;
    const items = [];
    if (!resume && !editor) {
      items.push(...integrated());
      const active = window.activeTextEditor;
      if (active && active.document.uri.scheme === 'vscode-remote' && workspace.getWorkspaceFolder(active.document.uri)) {
        items.push({label: active.selection.isEmpty ? '$(file-code) Send file to terminal agent…' :
          '$(selection) Send selection to terminal agent…', action: 'ask', editor: active});
      }
      for (const [terminal, uri] of sessions) {
        if (roots.some(f => f.uri.toString() === uri))
          items.push({label: '$(terminal) ' + terminal.name, description: 'Running', terminal});
      }
    }
    for (const provider of providers) items.push({ ...provider, provider });
    if (!resume && !editor) items.push({ label: '$(history) Resume session…', action: 'resume' },
      { label: '$(source-control) Review changes', action: 'review' });
    const item = await window.showQuickPick(items, {
      title: editor ? 'Choose an agent for this file' : resume ? 'Resume on SSH host' : 'SSH coding agents',
      placeHolder: resume ? 'Choose the agent that owns the session' : 'Choose a session or start an agent'
    });
    if (!item || !folders().length) return;
    if (item.terminal) return item.terminal.show();
    if (item.action === 'ask') return pick(false, item.editor);
    if (item.action === 'review') return commands.executeCommand('workbench.view.scm');
    if (item.action === 'resume') return pick(true);
    if (item.action) return commands.executeCommand('cyberberry.agents.'+item.action);
    return openTerminal(item.provider, resume, false, editor);
  }

  const registerCommand = (id, callback) => context.subscriptions.push(commands.registerCommand(id, callback));
  registerCommand('github.copilot.cli.newSession', () => openTerminal(providers[0]));
  registerCommand('github.copilot.cli.newSessionToSide', () => openTerminal(providers[0], false, true));
  registerCommand('cyberberry.agents.open', () => pick(false));
  registerCommand('cyberberry.agents.askTerminal', () => {
    const editor = window.activeTextEditor;
    if (editor?.document.uri.scheme === 'vscode-remote') return pick(false, editor);
  });
  registerCommand('cyberberry.agents.resume', () => pick(true));
}
exports.activate = activate;
