const vscode = require('vscode');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const wait = ms => new Promise(resolve=>setTimeout(resolve, ms));
async function until(description, check) {
  for (let i=0;i<80;i++) {
    const value = await check();
    if (value) return value;
    await wait(150);
  }
  throw Error('Timed out waiting for '+description);
}
exports.run = async () => {
  assert.equal(vscode.version,'1.88.1');
  const root = vscode.Uri.file(process.env.BB10_LOCAL_FOLDER);
  assert.deepEqual(vscode.workspace.workspaceFolders.map(f=>f.uri.fsPath),[root.fsPath]);
  const phase = process.env.BB10_LOCAL_PHASE;
  // Verify that the extension host inherited the test's IP restriction.
  const net = require('node:net');
  const listener = net.createServer(peer=>peer.destroy());
  await new Promise((resolve,reject)=>{
    listener.once('error',reject);
    listener.listen(0,'127.0.0.1',resolve);
  });
  const socket = net.createConnection(listener.address().port,'127.0.0.1');
  try {
    const status = await new Promise(resolve=>{
      socket.once('error',error=>resolve(error.code));
      socket.once('connect',()=>resolve('connected'));
    });
    assert(['EPERM','EACCES'].includes(status),'Expected outbound TCP to be denied, got '+status);
    console.log('Offline extension host verified outbound TCP denied');
  } finally {socket.destroy(); listener.close();}
  const source = vscode.Uri.joinPath(root,'main.ts');
  const lib = vscode.Uri.joinPath(root,'math.ts');
  const pattern = new vscode.RelativePattern(root,'*.ts');
  const found = await vscode.workspace.findFiles(pattern);
  assert.deepEqual(found.map(f=>path.basename(f.path)).sort(),['main.ts','math.ts']);
  const doc = await vscode.workspace.openTextDocument(source);
  const editor = await vscode.window.showTextDocument(doc);
  const ts = vscode.extensions.getExtension('vscode.typescript-language-features');
  await ts.activate();
  const git = await vscode.extensions.getExtension('vscode.git').activate();
  const repo = await git.getAPI(1).openRepository(root);
  assert(repo,'Git did not open the fixture');
  const command = vscode.commands.executeCommand;
  const extensionId = 'bbfixture.local-lines';
  const installed = () => vscode.extensions.getExtension(extensionId);
  if (phase === 'edit') {
    assert(!installed());
    const vsix = vscode.Uri.file(path.join(root.fsPath,'..','Local Lines.vsix'));
    await command('workbench.extensions.installExtension',vsix);
  }
  const extension = await until('VSIX discovery',installed);
  assert.equal(extension.packageJSON.version,'1.0.0');
  assert.equal(await command('bbfixture.lines',source),2);
  assert(extension.isActive);
  console.log('Offline VSIX command passed',phase);
  if (phase === 'reopen') {
    await command('workbench.extensions.uninstallExtension',extensionId);
    console.log('Offline VSIX uninstall completed');
  }
  const diagnostics = () => vscode.languages.getDiagnostics(source).filter(d=>d.severity===vscode.DiagnosticSeverity.Error);
  if (phase === 'edit') {
    const scratch = await vscode.workspace.openTextDocument({content:'Unsaved local draft'});
    assert(scratch.isUntitled && scratch.isDirty);
    await until('TypeScript diagnostic 2345',()=>diagnostics().some(d=>d.code===2345));
    const i=doc.getText().indexOf('"2"');
    assert(await editor.edit(edit=>edit.replace(new vscode.Range(doc.positionAt(i),doc.positionAt(i+3)),'2')));
    await until('diagnostic cleared',()=>!diagnostics().length);
    const definition = await vscode.workspace.openTextDocument(lib);
    const pos = definition.positionAt(definition.getText().indexOf('double')+1);
    const edits = await command('vscode.executeDocumentRenameProvider',lib,pos,'twice');
    console.log('Rename files',edits?.entries().map(([file])=>path.basename(file.path)));
    assert(edits && edits.size===2,'Expected a cross-file rename');
    assert(await vscode.workspace.applyEdit(edits));
    assert(await vscode.workspace.saveAll(false));
    assert.equal(fs.readFileSync(lib.fsPath,'utf8'),definition.getText(),'Save All missed the background file');
    assert.equal(fs.readFileSync(source.fsPath,'utf8'),doc.getText());
    assert(!definition.isDirty && !doc.isDirty);
    assert(scratch.isUntitled && scratch.isDirty && scratch.getText()==='Unsaved local draft');
    assert.equal(vscode.window.activeTextEditor.document.uri.fsPath,source.fsPath);
    await repo.add([source.fsPath,lib.fsPath]);
    console.log('Offline TypeScript diagnostic, repair, rename, save and Git stage passed');
  }
  const pos = doc.positionAt(doc.getText().lastIndexOf('twice')+1);
  assert(doc.getText().includes('twice(2)'));
  await until('go to definition',async()=>{
    const defs=await command('vscode.executeDefinitionProvider',source,pos);
    return defs?.some(d=>(d.targetUri||d.uri).fsPath===lib.fsPath);
  });
  await repo.status();
  assert.equal(repo.state.indexChanges.length,2);
  assert.equal(repo.state.workingTreeChanges.length,0);
  assert.equal(diagnostics().length,0);
  console.log('Offline file search, definition and Git state passed',phase);
  await require('./task.cjs').check(root);
  await require('./search.cjs').check(root);
  const terminal = vscode.window.createTerminal({name:'Local shell',shellPath:'/bin/sh',cwd:root});
  try {
    const output=path.join(root.fsPath,'..',phase+'-tools');
    terminal.sendText('node -p "process.versions.electron" > '+output+' && git diff --cached --name-only >> '+output);
    await until('terminal output',()=>fs.existsSync(output)&&fs.readFileSync(output,'utf8').includes('math.ts'));
    assert.deepEqual(fs.readFileSync(output,'utf8').trim().split('\n'),['28.2.0','main.ts','math.ts']);
    console.log('Offline integrated terminal used bundled Node and Git saw both staged files');
  } finally {terminal.dispose();}
  if(phase==='edit'){
    const notes=await vscode.workspace.openTextDocument(vscode.Uri.joinPath(root,'notes.md'));
    const editor=await vscode.window.showTextDocument(notes);
    await command('markdown.showPreviewToSide',notes.uri);
    const rendered=title=>fs.existsSync(path.join(root.fsPath,'..',title));
    await until('Markdown heading and local image',()=>rendered('Offline preview'));
    assert(await editor.edit(edit=>edit.replace(new vscode.Range(0,2,0,9),'Updated')));
    await until('live Markdown preview',()=>rendered('Updated preview'));
    assert(notes.isDirty);
    const preview=vscode.window.tabGroups.all.flatMap(group=>group.tabs)
      .find(tab=>tab.input instanceof vscode.TabInputWebview && /markdown/i.test(tab.input.viewType));
    assert(preview,'Expected a Markdown webview tab');
    assert(await vscode.window.tabGroups.close(preview));
    await until('preview frame detached',()=>rendered('Detached'));
    await vscode.window.showTextDocument(notes);
    await command('workbench.action.files.revert');
    assert(!notes.isDirty && notes.getText().startsWith('# Offline preview'));
    await command('markdown.showPreview',notes.uri);
    await until('reopened preview with local image',()=>rendered('Reopened preview'));
    console.log('Offline Markdown preview updated, detached and reopened with its local image');
  }
  fs.writeFileSync(path.join(root.fsPath,'..',phase),'passed');
};
