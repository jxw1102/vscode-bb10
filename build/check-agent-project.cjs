'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const path=require('node:path').posix;
const uri=p=>({path:p,scheme:'vscode-remote',toString:()=>p});
const root={uri:uri('/work')};
const types=new Map([['/work/sample',2],['/work/projects',2],['/work/link',66],['/work/file.js',1],['/work/existing',1]]);
let prompt,answer,applied,valid=true;
const workspace={
  textDocuments:[],getWorkspaceFolder:()=>root,
  fs:{async readDirectory(){return [['src',2],['index.js',1],['link',66]];},async stat(file){
    if(types.has(file.path))return {type:types.get(file.path),size:5};
    throw Object.assign(Error('Missing'),{code:'FileNotFound'});
  }},
  applyEdit:async edit=>{applied=edit.items;return true;}
};
const vscode={
  workspace,Uri:{joinPath:(file,...names)=>uri(path.join(file.path,...names))},FileType:{File:1,Directory:2,SymbolicLink:64},
  WorkspaceEdit:class {
    items=[];
    createFile(file,opt){this.items.push(['create',file.path,opt.contents.toString()]);}
    renameFile(from,to){this.items.push(['move',from.path,to.path]);}
    deleteFile(file){this.items.push(['delete',file.path]);}
  },
  window:{async showWarningMessage(message){prompt=message;return answer;}}
};
const tools={};
vm.runInNewContext(fs.readFileSync(__dirname+'/../ports/code-oss-1.88.1/ssh-agents/project.cjs','utf8'),
  {exports:tools,require:()=>vscode,Buffer});
const {apply,inspect}=tools.project({root,valid:()=>valid,allowed:doc=>!doc.uri.path.endsWith('.env'),progress(){}});
(async()=>{
  for(const name of ['../other','link/secret','/tmp/outside','x/../y','a\\b','.env','.git/config','existing']) {
    await assert.rejects(apply([{op:'create',path:name,text:'x'}]));
  }
  await assert.rejects(inspect({read:['link/child']}));
  await assert.rejects(apply([{op:'move',path:'file.js',to:'existing'}]));
  await assert.rejects(apply([{op:'create',path:'new',text:'x'},{op:'create',path:'new',text:'y'}]));
  assert(!applied);
  await apply([{op:'delete',path:'file.js'}]);
  assert.match(prompt,/file.js/);assert(!applied);
  answer='Delete';
  await apply([{op:'delete',path:'file.js'}]);
  assert.deepEqual(applied,[['delete','/work/file.js']]);
  await apply([{op:'create',path:'src/new.js',text:'hello'},{op:'rename',path:'file.js',to:'renamed.js'}]);
  assert.deepEqual(applied,[['create','/work/src/new.js','hello'],['move','/work/file.js','/work/renamed.js']]);
  workspace.textDocuments.push({uri:uri('/work/file.js'),isDirty:true});
  await assert.rejects(apply([{op:'move',path:'file.js',to:'renamed.js'}]),/Save/);
  const listing=await inspect({read:['sample']});
  assert.deepEqual([...listing[0].items],['src/','index.js']);
  const move={op:'move',path:'sample',to:'projects/sample'};
  await assert.rejects(apply([{...move,to:'sample/nested'}]),/Conflicting/);
  await assert.rejects(apply([{...move,to:'projects'}]),/exists/);
  await assert.rejects(apply([{...move,path:'link'}]),/Symbolic/);
  await assert.rejects(apply([{...move,changes:[]}]),/separately/);
  await assert.rejects(apply([{op:'delete',path:'sample'}]),/regular file/);
  await assert.rejects(apply([move,{op:'create',path:'sample/new',text:'x'}]),/Conflicting/);
  workspace.textDocuments.push({uri:uri('/work/sample/sub/draft'),isDirty:true});
  await assert.rejects(apply([move]),/Save/);
  workspace.textDocuments.pop();
  await apply([move]);
  assert.deepEqual(applied,[['move','/work/sample','/work/projects/sample']]);
  valid=false;
  await assert.rejects(apply([{op:'create',path:'ok',text:'x'}]),/workspace/);
  console.log('Passed workspace boundaries, links, conflicts, deletion choice, create, rename, dirty file and cancellation');
})().catch(err=>{console.error(err);process.exitCode=1;});
