// Host-side integration test. Start the matching server in an isolated profile
// and use a temporary authority to exercise the editor's remote protocol.
const vscode = require('vscode');
const fs = require('node:fs');
const cp = require('node:child_process');
const path = require('node:path');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const os = require('node:os');
let agent;
exports.activate = context => {
  const product = JSON.parse(fs.readFileSync(path.join(vscode.env.appRoot,'product.json')));
  const server = path.join(os.homedir(),product.serverDataFolderName,'bin',product.commit,'bin',product.serverApplicationName);
  const root = path.dirname(vscode.env.appRoot);
  const state = path.join(root,'server');
  fs.mkdirSync(state,{recursive:true});
  context.subscriptions.push(vscode.workspace.registerRemoteAuthorityResolver('bbtest',{
    resolve: () => new Promise((resolve,reject) => {
      const token = crypto.randomBytes(32).toString('hex');
      const file = path.join(state,'connection');
      fs.writeFileSync(file,token,{mode:0o600});
      const env = {...process.env};
      for (const key of Object.keys(env)) {
        if (key.startsWith('VSCODE_') || key.startsWith('ELECTRON_')) delete env[key];
      }
      agent = cp.spawn(server,['--start-server','--host=127.0.0.1','--port=0','--server-data-dir',state,
        '--connection-token-file',file,'--telemetry-level','off','--enable-remote-auto-shutdown','--accept-server-license-terms'],
        {env,cwd:root,stdio:['ignore','pipe','pipe']});
      agent.on('error',reject);
      agent.on('exit',code=>reject(new Error('Server exited '+code)));
      let data='';
      agent.stdout.on('data',chunk=>{
        data+=chunk;
        const match = data.match(/Extension host agent listening on (\d+)/);
        if (match) resolve(new vscode.ResolvedAuthority('127.0.0.1',Number(match[1]),token));
      });
    })
  }));
};
exports.deactivate = () => { if(agent) agent.kill(); };
// Writes originate in the remote shell, outside Code's file service. Check
// the already open buffer and the events received by the local UI extension.
async function checkRemoteChanges(dir, terminal, doc, check) {
  const pattern = new vscode.RelativePattern(dir, '*.js');
  const watcher = vscode.workspace.createFileSystemWatcher(pattern);
  const events = new Set();
  for (const [kind, subscribe] of [['create', watcher.onDidCreate],
      ['change', watcher.onDidChange], ['delete', watcher.onDidDelete]]) {
    subscribe(uri => events.add(kind + ':' + uri.toString()));
  }
  const saw = (kind, uri) => events.has(kind + ':' + uri.toString());
  async function waitFor(label, ready) {
    for (let i=0; i<200; i++) {
      if (ready()) return;
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    throw new Error('Remote change missing: ' + label + ' events=' + [...events].join(', '));
  }
  const source = vscode.Uri.joinPath(dir,'created.js');
  const dest = vscode.Uri.joinPath(dir,'renamed.js');
  const expected = doc.getText() + '// Terminal edit\n';
  try {
    await vscode.window.showTextDocument(doc);
    terminal.sendText(check + 'echo "// Created" > created.js');
    await waitFor('file creation', ()=>saw('create',source));
    assert.equal(Buffer.from(await vscode.workspace.fs.readFile(source)).toString(),'// Created\n');
    // On macOS an atomic save of example.js can surface as a create.
    // Verify a distinct append after the new file has been observed.
    const hide = process.env.BB10_TEST_ATTEMPT === '2';
    const gate = hide ? 'touch ready-to-hide && while [ ! -f hidden ]; do sleep 0.1; done && ' : '';
    terminal.sendText(check + gate + 'echo "// Terminal edit" >> example.js && echo "// Updated" >> created.js');
    if (hide) await waitFor('restored window', ()=>fs.existsSync(path.join(dir.fsPath,'shown')));
    await waitFor('live reload', ()=>doc.getText() === expected && !doc.isDirty);
    await waitFor('file change', ()=>saw('change',source));
    terminal.sendText(check + 'mv created.js renamed.js');
    await waitFor('rename', ()=>saw('delete',source) && saw('create',dest));
    const found = await vscode.workspace.findFiles('**/renamed.js');
    assert.deepEqual(found.map(uri=>uri.toString()),[dest.toString()]);
    await vscode.workspace.fs.delete(dest);
    await waitFor('delete', ()=>saw('delete',dest));
    console.log('REMOTE_TEST: live editor reload, create, rename, search and delete passed');
  } finally {
    watcher.dispose();
  }
}

exports.run = async () => {
  const dir = vscode.workspace.workspaceFolders.find(f => f.uri.path.endsWith('/folder')).uri;
  console.log("REMOTE_TEST: workspace",dir.toString(),vscode.env.remoteName);
  assert.equal(dir.scheme,'vscode-remote');
  assert.equal(dir.authority,process.env.BB10_TEST_AUTHORITY || 'bbtest+mac');
  if (process.env.BB10_TEST_AUTHORITY) {
    assert.equal(vscode.workspace.workspaceFolders.length, 1, 'Expected one remote workspace folder');
    assert.equal(vscode.env.remoteName, 'ssh-remote');
    assert.equal(process.env.BB10_TEST_SERVER, undefined, 'UI must run locally');
    assert(vscode.extensions.getExtension('jeanp413.open-remote-ssh').isActive);
  }
  if (process.env.BB10_TEST_LIMITS === 'yes') {
    assert.equal(vscode.workspace.getConfiguration('git').get('autoRepositoryDetection'),'openEditors');
    assert.equal(vscode.workspace.getConfiguration('workbench').get('reduceMotion'),'on');
    console.log('REMOTE_TEST: verified reduced motion and discovery on editor open');
  }
  if(process.env.BB10_TEST_INTERRUPTION==='yes' && process.env.BB10_TEST_ATTEMPT==='1'){
    const mark=name=>path.join(dir.fsPath,'..',name);
    const wait=async name=>{
      for(let i=0;i<200;i++){
        if(fs.existsSync(mark(name)))return;
        await new Promise(resolve=>setTimeout(resolve,100));
      }
      throw Error('Missing '+name);
    };
    const file=vscode.Uri.joinPath(dir,'interruption.txt');
    const text=Array.from({length:200},(_,i)=>'row '+i).join('\n');
    await vscode.workspace.fs.writeFile(file,Buffer.from(text));
    const doc=await vscode.workspace.openTextDocument(file);
    await vscode.window.showTextDocument(doc);
    fs.writeFileSync(mark('pause-ready'),'');
    await wait('paused');
    const pending=vscode.workspace.fs.readFile(file).then(data=>{
      fs.writeFileSync(mark('read-finished'),'');
      assert.equal(Buffer.from(data).toString(),text);
    });
    fs.writeFileSync(mark('read-started'),'');
    await wait('resumed');
    await pending;
    assert(doc.isDirty && doc.getText().includes('offline-draft'));
    await vscode.commands.executeCommand('workbench.action.files.revert');
    await vscode.commands.executeCommand('workbench.action.closeActiveEditor');
    await vscode.workspace.fs.delete(file);
    console.log('REMOTE_TEST: SSH read resumed and local draft survived the interruption');
  }
  if (process.env.BB10_TEST_AGENT === 'yes' && process.env.BB10_TEST_ATTEMPT === '1') {
    if(process.env.BB10_TEST_CHAT==='yes')await vscode.extensions.getExtension('cyberberry.ssh-agents').activate();
    const file = vscode.Uri.joinPath(dir,'.agent-session');
    const waitFor = async expected => {
      for(let i=0;i<100;i++){
        try {
          if(Buffer.from(await vscode.workspace.fs.readFile(file)).toString().trim()===expected) return;
        }catch{}
        await new Promise(resolve=>setTimeout(resolve,100));
      }
      throw Error('SSH agent test did not reach '+expected);
    };
    const tested = [];
    for(const [name,title] of [['copilot','GitHub Copilot'],['claude','Claude Code'],['codex','Codex'],['grok','Grok Build'],['custom','Custom API']]){
      const before = new Set(vscode.window.terminals);
      await vscode.commands.executeCommand(name==='copilot'?'github.copilot.cli.newSession':'cyberberry.agents.open');
      await waitFor(name+' 0');
      const terminal = vscode.window.terminals.find(t=>!before.has(t) && t.name.includes(title));
      assert(terminal,'Expected an interactive '+title+' terminal');
      terminal.sendText('approve');
      await waitFor('approved '+name);
      await vscode.workspace.fs.delete(file);
      tested.push(name);
    }
    const source = await vscode.workspace.openTextDocument(vscode.Uri.joinPath(dir,'example.js'));
    const view = await vscode.window.showTextDocument(source);
    view.selection = new vscode.Selection(0,0,1,0);
    const before = new Set(vscode.window.terminals);
    await vscode.commands.executeCommand(process.env.BB10_TEST_CHAT==='yes'?'cyberberry.agents.askTerminal':'cyberberry.agents.ask');
    await waitFor('waiting');
    const prompt = vscode.Uri.joinPath(dir,'.agent-prompt');
    assert.equal(Buffer.from(await vscode.workspace.fs.readFile(prompt)).toString(),
      'Task: Add a comment & preserve "this" line\nWorkspace file: "example.js" lines 1–1');
    assert.equal(source.getText(),'// Mac fixture\n');
    const session = vscode.window.terminals.find(t=>!before.has(t) && t.name.includes('GitHub Copilot'));
    assert(session);
    session.sendText('approve');
    await waitFor('edited');
    for(let i=0;i<100 && !source.getText().includes('Reviewed edit');i++)
      await new Promise(resolve=>setTimeout(resolve,100));
    assert.equal(source.getText(),'// Mac fixture\n// Reviewed edit\n');
    assert(!source.isDirty);
    await vscode.workspace.fs.delete(prompt);
    await vscode.workspace.fs.delete(file);
    if(process.env.BB10_TEST_CHAT==='yes') {
      const marker=async(name)=>{
        for(let i=0;i<180;i++){
          if(fs.existsSync(path.join(dir.fsPath,'..',name)))return;
          await new Promise(resolve=>setTimeout(resolve,100));
        }
        throw Error('Missing '+name);
      };
      await vscode.window.showTextDocument(source);
      await vscode.commands.executeCommand('workbench.action.chat.open',{query:'What is the result?'});
      await marker('chat-tested');
      console.log('REMOTE_TEST: native Chat displayed remote response');
      if(process.env.BB10_TEST_HOST_TOOLS==='yes') {
        const script=vscode.Uri.joinPath(dir,'sample-test.sh');
        await vscode.workspace.fs.writeFile(script,Buffer.from('test -f example.js && echo passed > sample-result\n'));
        await vscode.commands.executeCommand('workbench.action.chat.open',{query:'Run the sample test suite'});
        for(let i=0;i<100 && !fs.existsSync(path.join(dir.fsPath,'sample-result'));i++)
          await new Promise(resolve=>setTimeout(resolve,100));
        assert.equal(fs.readFileSync(path.join(dir.fsPath,'sample-result'),'utf8').trim(),'passed');
        await new Promise(resolve=>setTimeout(resolve,300));
        await vscode.workspace.getConfiguration('cyberberry.agents').update('useHostTools',false,vscode.ConfigurationTarget.Global);
      }
      if(process.env.BB10_TEST_DIRECT==='yes') {
        const editor=await vscode.window.showTextDocument(source);
        editor.selection=new vscode.Selection(0,0,0,0);
        await new Promise(resolve=>setTimeout(resolve,200));
        await vscode.commands.executeCommand('workbench.action.chat.open',{query:'Change the first comment directly'});
        for(let i=0;i<100 && !source.getText().includes('Plain message');++i)
          await new Promise(resolve=>setTimeout(resolve,100));
        assert.equal(source.getText(),'// Plain message\n// Reviewed edit\n');
        assert.equal(Buffer.from(await vscode.workspace.fs.readFile(source.uri)).toString(),'// Mac fixture\n// Reviewed edit\n');
        await vscode.window.showTextDocument(source);
        await vscode.commands.executeCommand('undo');
        await new Promise(resolve=>setTimeout(resolve,200));
        assert.equal(source.getText(),'// Mac fixture\n// Reviewed edit\n');
        console.log('REMOTE_TEST: plain chat edited without selection or confirmation and Undo restored the buffer');
      }
      await vscode.commands.executeCommand('workbench.view.explorer');
      const inline=await vscode.window.showTextDocument(source);
      await vscode.commands.executeCommand('workbench.action.focusActiveEditorGroup');
      const end=source.lineAt(source.lineCount-1).range.end;
      inline.selection=new vscode.Selection(end,end);
      await new Promise(resolve=>setTimeout(resolve,450));
      await vscode.commands.executeCommand('cyberberry.agents.inline');
      await marker('inline-tested');
      await vscode.commands.executeCommand('editor.action.inlineSuggest.commit');
      await new Promise(resolve=>setTimeout(resolve,200));
      assert(source.getText().includes('return 42;'));
      await vscode.commands.executeCommand('undo');
      console.log('REMOTE_TEST: accepted remote inline suggestion');
      inline.selection=new vscode.Selection(0,0,0,source.lineAt(0).text.length);
      await new Promise(resolve=>setTimeout(resolve,200));
      await vscode.commands.executeCommand('workbench.action.chat.open',{query:'/edit Update the selected comment'});
      await marker('diff-tested');
      for(let i=0;i<80 && !source.getText().includes('Edited in chat');i++)
        await new Promise(resolve=>setTimeout(resolve,100));
      assert.equal(source.getText(),'// Edited in chat\n// Reviewed edit\n');
      assert.equal(Buffer.from(await vscode.workspace.fs.readFile(source.uri)).toString(),'// Mac fixture\n// Reviewed edit\n');
      await vscode.window.showTextDocument(source);
      await vscode.commands.executeCommand('undo');
      await new Promise(resolve=>setTimeout(resolve,200));
      assert.equal(source.getText(),'// Mac fixture\n// Reviewed edit\n');
      console.log('REMOTE_TEST: reviewed, applied and undid an SSH chat edit');
      if(process.env.BB10_TEST_PROJECT==='yes') {
        const file=name=>vscode.Uri.joinPath(dir,name);
        await vscode.workspace.fs.createDirectory(file('projects'));
        await vscode.workspace.fs.createDirectory(file('sample-folder/sub'));
        await vscode.workspace.fs.writeFile(file('sample-folder/sub/file.txt'),Buffer.from('folder contents'));
        for(const [name,value] of [['old.txt','move source'],['copy-source.txt','copy source'],['other.txt','old text']])
          await vscode.workspace.fs.writeFile(file(name),Buffer.from(value));
        const other=await vscode.workspace.openTextDocument(file('other.txt'));
        await vscode.window.showTextDocument(source);
        await vscode.commands.executeCommand('workbench.action.chat.open',{query:'Organize the sample project'});
        for(let i=0;i<100 && other.getText()!=='changed text';++i)
          await new Promise(resolve=>setTimeout(resolve,100));
        assert.equal(other.getText(),'changed text');
        assert(other.isDirty);
        await vscode.window.showTextDocument(other);
        await vscode.commands.executeCommand('workbench.action.files.revert');
        await vscode.window.showTextDocument(source);
      }
      if(process.env.BB10_TEST_MODEL){
        const picked=await vscode.commands.executeCommand('cyberberry.agents.provider');
        assert.equal(picked?.binary,'ollama');
        await vscode.commands.executeCommand('workbench.action.chat.open',{query:'What is 23 plus 19? Answer with only the number.'});
        await marker('live-tested');
        await vscode.commands.executeCommand('workbench.view.explorer');
        const fixture=vscode.Uri.joinPath(dir,'add.py');
        await vscode.workspace.fs.writeFile(fixture,Buffer.from('def add(a, b):\n    return \n\nprint(add(2, 3))'));
        const python=await vscode.window.showTextDocument(await vscode.workspace.openTextDocument(fixture));
        const cursor=python.document.lineAt(1).range.end;
        python.selection=new vscode.Selection(cursor,cursor);
        await vscode.commands.executeCommand('workbench.action.focusActiveEditorGroup');
        await new Promise(resolve=>setTimeout(resolve,500));
        await vscode.commands.executeCommand('cyberberry.agents.inline');
        await marker('live-inline');
        await vscode.commands.executeCommand('editor.action.inlineSuggest.commit');
        await new Promise(resolve=>setTimeout(resolve,200));
        assert.match(python.document.lineAt(1).text,/return +a *\+ *b/);
        await vscode.commands.executeCommand('undo');
        await vscode.commands.executeCommand('workbench.action.closeActiveEditor');
        await vscode.workspace.fs.delete(fixture);
        await vscode.window.showTextDocument(source);
      }
      await vscode.commands.executeCommand('workbench.view.explorer');
    }
    fs.writeFileSync(path.join(dir.fsPath,'../agents-tested'),tested.join(' '));
    console.log('REMOTE_TEST: interactive agent fixture ran on SSH host and received approval');
  }
  const draft = vscode.Uri.joinPath(dir,'draft.txt');
  if (process.env.BB10_TEST_ATTEMPT === '2') {
    const restored = await vscode.workspace.openTextDocument(draft);
    assert(restored.isDirty,'Remote draft was not recovered');
    assert.equal(restored.getText(),'unsaved\noriginal\n');
    assert.equal(Buffer.from(await vscode.workspace.fs.readFile(draft)).toString(),'original\n');
    assert(await restored.save());
    console.log('REMOTE_TEST: recovered and saved remote draft');
  }
  const file = vscode.Uri.joinPath(dir,'example.js');
  const doc = await vscode.workspace.openTextDocument(file);
  assert.match(doc.getText(),/Mac fixture/);
  const editor = await vscode.window.showTextDocument(doc);
  assert(await editor.edit(edit=>edit.insert(new vscode.Position(0,0),'// Saved remotely\n')));
  assert(await doc.save());
  const saved = await vscode.workspace.fs.readFile(file);
  assert(Buffer.from(saved).toString().startsWith('// Saved remotely'));
  assert.equal((await vscode.workspace.findFiles('**/example.js')).length,1);
  console.log('REMOTE_TEST: opened, edited, saved, re-read and searched the server folder');
  if (process.env.BB10_TEST_SERVER_NODE) {
    await require('./task.cjs').check(dir);
    await require('./search.cjs').check(dir);
    console.log('REMOTE_TEST: remote task, Problems and repair passed');
    await require('./debug.cjs').check(dir,process.env.BB10_TEST_SERVER_NODE);
    console.log('REMOTE_TEST: paused, inspected a local, stepped and watched the result on SSH host');
  }
  const terminal = vscode.window.createTerminal({name:'remote-check',cwd:dir,shellPath:'/bin/sh'});
  try {
    // Both sides use one Mac. Only the SSH server injects this marker.
    const check = process.env.BB10_TEST_AUTHORITY ? 'test "$BB10_TEST_SERVER" = loopback && ' : '';
    const pid = await Promise.race([terminal.processId,new Promise(resolve=>setTimeout(resolve,10000))]);
    assert(pid,'Remote terminal did not start');
    if (process.env.BB10_TEST_AUTHORITY) {
      const fixture=async name=>{
        const file=path.join(dir.fsPath,name);
        for(let i=0;i<120;i++){
          if(fs.existsSync(file) && fs.statSync(file).size) return fs.readFileSync(file,'utf8');
          await new Promise(resolve=>setTimeout(resolve,100));
        }
        throw Error('Timed out waiting for '+name);
      };
      terminal.sendText(check + JSON.stringify(process.env.BB10_TEST_SERVER_NODE) + ' preview.cjs');
      const port=Number(await fixture('preview-port'));
      assert(port>0 && port<=65535);
      const page=vscode.Uri.parse('http://127.0.0.1:'+port+'/orbit/flight?name=Aurora#details');
      assert(await vscode.env.openExternal(page),'Opening remote preview failed');
      const result=JSON.parse(await fixture('browser-result.json'));
      const forwarded=new URL(result.url);
      // The original port is already bound on this machine. Only a remapped
      // local endpoint proves Code reached the service over the SSH workspace.
      assert.notEqual(Number(forwarded.port),port);
      assert.equal(forwarded.hash,'#details');
      assert.equal(result.response,'Orbit /orbit/flight?name=Aurora');
      console.log('REMOTE_TEST: opened forwarded development page with path, query and fragment');
    }
    if (process.env.BB10_TEST_AUTHORITY) await checkRemoteChanges(dir, terminal, doc, check);
    terminal.sendText(check + 'git status --short > result.txt || echo failed > result.txt');
    const result = vscode.Uri.joinPath(dir,'result.txt');
    for(let i=0;i<60;i++){
      await new Promise(resolve=>setTimeout(resolve,500));
      const text = await vscode.workspace.fs.readFile(result).then(b=>Buffer.from(b).toString(),()=> '');
      assert(!text.includes('failed'),'Terminal did not run in the SSH environment or Git failed');
      if(text.includes('M example.js')) {
        console.log('REMOTE_TEST: terminal ran git status and detected saved edit');
        if (process.env.BB10_TEST_AUTHORITY) {
          const prior = process.env.BB10_TEST_ATTEMPT === '1' ? ' M example.js' : 'MM example.js';
          assert(text.split('\n').includes(prior),'Expected remote Git status ' + prior + ', got ' + text);
          await vscode.commands.executeCommand('workbench.view.scm');
          await vscode.commands.executeCommand('git.refresh');
          await vscode.commands.executeCommand('git.stageAllTracked');
          if (process.env.BB10_TEST_ATTEMPT === '1') {
            const draftEditor = await vscode.window.showTextDocument(await vscode.workspace.openTextDocument(draft));
            assert(await draftEditor.edit(edit=>edit.insert(new vscode.Position(0,0),'unsaved\n')));
            assert(draftEditor.document.isDirty);
          }
          console.log('REMOTE_TEST: invoked Stage All Tracked Changes in remote Source Control');
        }
        return;
      }
    }
    throw new Error('Remote terminal did not report the Git edit');
  } finally {terminal.dispose();}
};
