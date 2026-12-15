'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const vm=require('node:vm');
const {spawn,execFileSync}=require('node:child_process');
const port=path.resolve(__dirname,'../ports/code-oss-1.88.1');
const read=name=>fs.readFileSync(path.join(port,name),'utf8');
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function git() {
  const grant=vm.runInNewContext(read('git-queue.js')+'\nbb10GitSlot');
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'bb10-git-'));
  let active=0,peak=0,total=0;
  try {
    const repos=Array.from({length:67},(_,i)=>path.join(root,String(i)));
    for(const dir of repos)execFileSync('git',['init','-q',dir]);
    const run=async (dir,args)=>{
      const start=await grant();
      const child=start(()=>spawn('git',args,{cwd:dir,stdio:'ignore'}));
      peak=Math.max(peak,++active);
      await new Promise((resolve,reject)=>{
        child.once('error',reject);
        child.once('close',code=>{active--;total++;code===0?resolve():reject(Error(String(code)));});
      });
    };
    assert.throws((await grant()).bind(null,()=>{throw Error('cancelled');}),/cancelled/);
    await Promise.all(repos.flatMap(dir=>[run(dir,['rev-parse','--git-dir']),run(dir,['status','--porcelain'])]));
    assert.equal(active,0);
    assert.equal(peak,2);
    console.log('Passed 67 repositories,',total,'Git commands, peak',peak);
  } finally {fs.rmSync(root,{recursive:true});}
}
async function batches(){
  const output=[];
  let dispose;
  const target={_register:d=>dispose=d,_onDidChange:{fire:events=>output.push(events)}};
  const send=Function('D',read('file-batch.js')+'\nreturn deliver').call(target,{toDisposable:f=>f});
  for(let i=0;i<80;i++)send([i]);
  await delay(120);
  assert.deepEqual(output,[Array.from({length:80},(_,i)=>i)]);
  send([80]);send(Array(512).fill(81));
  assert.equal(output.length,3);
  send([82]);dispose();await delay(120);assert.equal(output.length,3);
  console.log('Passed ordered file batched delivery, overflow and disposal');
}
async function completions(){
  let provider,active=0,peak=0,started=0;
  const uri={scheme:'vscode-remote',path:'/folder/sample.js'};
  const root={uri};
  const vscode={
    workspace:{onDidChangeWorkspaceFolders(){},getWorkspaceFolder:()=>root,registerTextDocumentContentProvider(){}},
    commands:{registerCommand(){}},languages:{registerInlineCompletionItemProvider(_,p){provider=p;}},
    InlineCompletionTriggerKind:{Invoke:1}, InlineCompletionItem:class{},Range:class{},
    interactive:{registerInteractiveSessionProvider(){}},chat:{createChatParticipant:()=>({})},ThemeIcon:class{},
    extensions:{getExtension:()=>({activate:async()=>({ask:async()=>{
      started++;peak=Math.max(peak,++active);await delay(40);active--;return 'true';
    }})})}
  };
  const chat={};
  vm.runInNewContext(read('ssh-agents/chat.cjs'),{exports:chat,require:()=>vscode,setTimeout});
  chat.install({subscriptions:[],workspaceState:{get(){}}},()=>[root],[{binary:'test'}],{});
  const doc={uri,offsetAt:()=>8,positionAt:n=>n,getText:()=> 'return '};
  const invoke=()=>provider.provideInlineCompletionItems(doc,{}, {triggerKind:1},{});
  const first=invoke();
  await delay(5);
  const responses=await Promise.all([first,...Array.from({length:20},invoke)]);
  assert.equal(peak,1);assert.equal(started,2);
  assert.equal(responses.filter(Boolean).length,1);assert(responses.at(-1));
  console.log('Passed 21 completion requests, one active and only the latest result displayed');
}
git().then(batches).then(completions).catch(e=>{console.error(e);process.exitCode=1;});
