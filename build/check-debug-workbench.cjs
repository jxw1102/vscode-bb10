// Exercise Code's own debug UI service, bundled JS adapter and Electron Node runtime.
const vscode = require('vscode');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const wait = ms => new Promise(resolve=>setTimeout(resolve,ms));
async function until(description, check) {
  for (let i=0;i<200;i++) {
    const value = await check();
    if(value) return value;
    await wait(100);
  }
  throw Error('Timed out waiting for '+description);
}
exports.run = async () => {
  assert(!vscode.extensions.getExtension('bbfixture.local-lines'), 'Uninstalled VSIX reappeared');
  const root = vscode.Uri.file(process.env.BB10_LOCAL_FOLDER);
  await exports.check(root);
  fs.writeFileSync(path.join(root.fsPath,'..','debug'),'passed');
};
exports.check = async (root,runtimeExecutable) => {
  const workspace = vscode.workspace.getWorkspaceFolder(root);
  const src = vscode.Uri.joinPath(root,'calculate.js');
  const doc = await vscode.workspace.openTextDocument(src);
  await vscode.window.showTextDocument(doc);
  const breakpoint = new vscode.SourceBreakpoint(new vscode.Location(src,new vscode.Position(2,0)));
  const dbg = vscode.debug;
  const stops = [];
  const ended = new Set();
  const sessions = new Map();
  // Adapter trackers are local to the extension host running the debugger.
  // For SSH inspect stopped frames through the UI's DebugSession API.
  async function stoppedAt(line) {
    return until('stopped frame at line '+line,async()=>{
      if (!runtimeExecutable) return stops.shift();
      for (const session of sessions.values()) {
        if (ended.has(session.id)) continue;
        const {threads}=await session.customRequest('threads').catch(()=>({threads:[]}));
        for(const thread of threads) {
          const info=await session.customRequest('stackTrace',{threadId:thread.id,startFrame:0,levels:1}).catch(()=>undefined);
          if(info?.stackFrames?.[0]?.line===line) return {session,threadId:thread.id};
        }
      }
    });
  }
  const hooks = [
    dbg.onDidStartDebugSession(s=>sessions.set(s.id,s)),
    dbg.registerDebugAdapterTrackerFactory('*',{createDebugAdapterTracker(session){
      return {onDidSendMessage(event) {
        if(event.type==='event' && event.event==='stopped') stops.push({session,...event.body});
        if(event.type==='response' && !event.success) console.log('Debug response',event.command,event.message);
        if(event.event==='output' && event.body.category==='stderr') console.log('Debug stderr',event.body.output.slice(0,200));
      }};
    }}),
    dbg.onDidTerminateDebugSession(session=>ended.add(session.id))
  ];
  try {
    dbg.addBreakpoints([breakpoint]);
    const completed = [];
    hooks.push(vscode.tasks.onDidEndTaskProcess(e=>{
      if(e.execution.task.name==='Check project') completed.push(e.exitCode);
    }));
    assert(await dbg.startDebugging(workspace,'Calculation'));
    const first = await stoppedAt(3);
    if(!runtimeExecutable) assert.equal(first.reason,'breakpoint');
    const {session,threadId}=first;
    const request = (name, args={})=>session.customRequest(name,{threadId,...args});
    const frame = async line=>{
      const top=(await request('stackTrace',{startFrame:0,levels:1})).stackFrames[0];
      assert.equal(top.line,line);
      if(runtimeExecutable) {
        const uri=vscode.Uri.parse(top.source.path);
        assert.equal(uri.scheme,'vscode-remote');
        assert.equal(uri.authority,root.authority);
        assert.equal(uri.path,src.path);
      } else {
        assert.equal(fs.realpathSync(top.source.path),fs.realpathSync(src.fsPath));
      }
      return top.id;
    };
    const frameId = await frame(3);
    const scopes=(await request('scopes',{frameId})).scopes;
    const local=scopes.find(s=>s.presentationHint==='locals'||s.name==='Local');
    assert(local);
    const vars = (await request('variables',{variablesReference:local.variablesReference})).variables;
    assert.equal(vars.find(v=>v.name==='subtotal').value,'40');
    console.log('JS paused at line 3 with subtotal 40');
    await request('next');
    const second=await stoppedAt(4);
    if(!runtimeExecutable) assert.equal(second.reason,'step');
    assert.equal(second.session.id,session.id);
    const result=await request('evaluate',{frameId:await frame(4),expression:'total',context:'watch'});
    assert.equal(result.result,'42');
    await request('continue');
    await until('program completion',()=>ended.has(session.id));
    const data=JSON.parse(Buffer.from(await vscode.workspace.fs.readFile(vscode.Uri.joinPath(root,'result.json'))).toString());
    assert.equal(data.total,42);
    assert.deepEqual(completed,[0],'Expected a successful preLaunchTask');
    assert.equal(data.platform,runtimeExecutable?'osx':'qnx');
    console.log('Debug launch.json preLaunchTask and platform passed',data.platform);
    console.log('Debug target',data.exe,data.version);
    if(runtimeExecutable) {
      assert.equal(data.server,'loopback');
    } else {
      assert.equal(data.electron,'28.2.0');
      console.log('Offline JS step, watch, continue and Electron version passed');
    }
  } finally {
    dbg.removeBreakpoints([breakpoint]);
    for(const hook of hooks) hook.dispose();
    if(dbg.activeDebugSession) await dbg.stopDebugging();
  }
};
