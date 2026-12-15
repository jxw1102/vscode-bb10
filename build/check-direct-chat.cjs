'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(__dirname+'/../ports/code-oss-1.88.1/ssh-agents/chat.cjs','utf8');
const uri={scheme:'vscode-remote',path:'/folder/sample.js'};
const root={uri};
let trusted=true, response, run, applied, during;
let text='one two one';
const doc={uri,version:1,languageId:'js',offsetAt:p=>p,positionAt:n=>Math.min(text.length,n),
  getText:range=>text.slice(range.start,range.end)};
const editor={document:doc,selection:{isEmpty:true,active:0}};
const vscode={
  workspace:{getConfiguration:()=>({get:()=>false}),onDidChangeWorkspaceFolders(){},getWorkspaceFolder:()=>root,asRelativePath:()=>uri.path,
    registerTextDocumentContentProvider(){},applyEdit:async edit=>{applied=edit.items;return true;}},
  commands:{registerCommand(){}},languages:{registerInlineCompletionItemProvider(){}},
  window:{activeTextEditor:editor},Range:class {constructor(start,end){Object.assign(this,{start,end});}},
  WorkspaceEdit:class {items=[];replace(file,range,value){assert.equal(file,uri);this.items.push([range.start,range.end,value]);}},
  interactive:{registerInteractiveSessionProvider(){}},chat:{createChatParticipant(_,fn){run=fn;return {};}},
  ThemeIcon:class{},MarkdownString:class{},
  extensions:{getExtension:()=>({activate:async()=>({ask:async()=>{during?.();return response;}})})}
};
const chat={};
vm.runInNewContext(source,{exports:chat,require:name=>name==="vscode"?vscode:{instructions:"",project:()=>({})}});
chat.install({subscriptions:[],workspaceState:{get(){}}},()=>trusted?[root]:[],[{binary:'test'}],{});
async function send(answer,command,fn) {
  applied=undefined; during=fn;
  response=typeof answer==='string'?answer:JSON.stringify({action:'edit',changes:answer.map(([before,after])=>({before,after}))});
  return run({prompt:'Test message',command},{history:[]},{progress(){},markdown(){}},{});
}
(async()=>{
  await send('Example:\n```js\nalert(1)\n```');assert(!applied);
  await send([['two','new']],'explain');assert(!applied);
  await send([['two','new']]);assert.deepEqual(applied,[[4,7,'new']]);
  for(const changes of [[['one','ambiguous']],[['','unexpected']],[['missing','bad']],[['two','new'],['wo','overlap']]]) {
    assert((await send(changes)).errorDetails);assert(!applied);
  }
  editor.selection={isEmpty:false,start:8,end:11};
  await send([['one','last']]);assert.deepEqual(applied,[[8,11,'last']]);
  for(const change of [()=>doc.version++,()=>{trusted=false;}]) {
    await send([['one','last']],undefined,change);assert(!applied);
  }
  trusted=true;
  text='';editor.selection={isEmpty:true,active:0};
  await send([['','first line']]);assert.deepEqual(applied,[[0,0,'first line']]);
  console.log('Passed plain answers, direct edits, selection, empty file, ambiguous and overlapping matches, stale versions and trust loss');
})().catch(error=>{console.error(error);process.exitCode=1;});
