// Exercise the packaged UI extension without contacting a provider.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { spawnSync } = require('node:child_process');
const commands = new Map(), launched = [];
const folder = {name:'fixture', uri:{scheme:'vscode-remote', authority:'ssh-remote+fixture'}};
let choice, question, visible;
const editor = {
  document: {uri:folder.uri, version:1},
  selection:{isEmpty:false, start:{line:2}, end:{line:5, character:0}}
};
const vscode = {
  StatusBarAlignment:{Left:1}, ViewColumn:{Active:1, Beside:2}, ThemeIcon:class {},
  env:{remoteName:'ssh-remote'},
  commands:{registerCommand:(id, fn)=>commands.set(id, fn)},
  workspace:{
    isTrusted:true, workspaceFolders:[folder], onDidChangeWorkspaceFolders(){},
    getWorkspaceFolder:()=>folder, asRelativePath:()=>'dir/${name}.js'
  },
  window:{
    activeTextEditor:editor, onDidCloseTerminal(){},
    createStatusBarItem:()=>({show(){visible=true;},hide(){visible=false;}}),
    showQuickPick:items=>items.find(item=>item.label===choice),
    showInformationMessage(){},
    showInputBox:options=>{
      assert(options.validateInput('${variable}'));
      assert(options.validateInput('line\nbreak'));
      assert(!options.validateInput(question));
      return question;
    },
    createTerminal:opts=>({show(){launched.push(opts);}})
  }
};
const extension = {};
const file = require.resolve('../ports/code-oss-1.88.1/ssh-agents/extension.cjs');
vm.runInNewContext(fs.readFileSync(file,'utf8'), {
  exports:extension, require:name=>{if(name==='./chat.cjs')return {install:()=>()=>[]};assert.equal(name,'vscode'); return vscode;}
});
extension.activate({subscriptions:[]});
const start = commands.get('github.copilot.cli.newSession');
async function run() {
  assert(visible);
  vscode.workspace.isTrusted=false;
  await start();
  vscode.workspace.isTrusted=true;
  vscode.env.remoteName=undefined;
  await start();
  vscode.env.remoteName='ssh-remote';
  folder.uri.scheme='file';
  await start();
  folder.uri.scheme='vscode-remote';
  choice='GitHub Copilot';
  editor.document.isDirty=true;
  await commands.get('cyberberry.agents.askTerminal')();
  assert.equal(launched.length,0);
  editor.document.isDirty=false;
  question='Explain "this" & suggest edits';
  await commands.get('cyberberry.agents.askTerminal')();
  const options=launched.pop();
  assert.equal(options.cwd,folder.uri);
  assert(!options.shellArgs[1].includes(question));
  assert.deepEqual([...options.shellArgs.slice(3)],['copilot','--interactive',
    'Task: '+question+'\nWorkspace file: "dir/\\u0024{name}.js" lines 3–5']);
  for (const [label, binary] of [['GitHub Copilot','copilot'],['Claude Code','claude'],
      ['Codex','codex'],['Grok Build','grok'],['Custom API','copilot']]) {
    choice=label;
    await commands.get('cyberberry.agents.resume')();
    const opts=launched.pop();
    assert.deepEqual([...opts.shellArgs.slice(3)],[binary,binary==='codex'?'resume':'--resume']);
    // Replace the remote search path with a nonexistent directory for this test.
    const args=[...opts.shellArgs];
    args[1]=args[1].replace(/^PATH=.*$/m,'PATH=/nonexistent');
    assert(args[1].includes('PATH=/nonexistent'));
    const result=spawnSync(opts.shellPath,args,{env:{},input:'\n',encoding:'utf8'});
    assert.equal(result.status,127);
    assert(result.stdout.includes('Install '+binary+' on the SSH host'));
  }
  console.log('Passed SSH-only activation, trust, saved selection, resume and missing CLI checks');
}
run().catch(error=>{console.error(error);process.exitCode=1;});
