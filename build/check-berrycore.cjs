const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = path.resolve(__dirname, '../out/code-oss-1.88.1-bb10-app/extensions/cyberberry.berrycore');
const profile = require(path.join(source,'profile.json'));
const manifest = require(path.join(source,'package.json'));
let taskEnv, provider, present = false, trusted = false, response = 'Use sh', prompts = 0;
const runtime = '/apps/test.signed/new/runtime';
const api = {
  env:{appRoot:runtime + '/resources/app'},
  workspace:{isTrusted:true},
  commands:{registerCommand(id,fn){
    assert(manifest.activationEvents.includes('onCommand:'+id));
    taskEnv=fn;
  }},
  window:{
    registerTerminalProfileProvider(id,p) {
      assert.equal(id,manifest.contributes.terminal.profiles[0].id);
      assert(manifest.activationEvents.includes('onTerminalProfile:'+id));
      provider=p;
    },
    showWarningMessage(text,options) {
      if(options?.modal) prompts++;
      return response;
    }
  },
  TerminalProfile:class {constructor(options){this.options=options;}}
};
const context = {subscriptions:[],globalState:{get:()=>trusted,update:(_,v)=>{trusted=v;}}};
const mod = {};
const modules = {'node:fs/promises':{stat:async p=>{
  assert.equal(p,profile.env.NATIVE_TOOLS+'/bin');
  if(!present) throw Error('ENOENT');
  return {isDirectory:()=>true};
}},'node:path':path,'vscode':api,'./profile.json':profile};
vm.runInNewContext(fs.readFileSync(path.join(source,'extension.cjs'),'utf8'),{
  require:id=>modules[id], exports:mod, process:{env:{PATH:runtime+'/bin:/bin:/usr/bin'}}
});
mod.activate(context);
(async()=>{
  const launch = async()=> (await provider.provideTerminalProfile()).options;
  assert.equal((await launch()).env,undefined);
  assert.equal(prompts,0);
  present=true;
  assert.equal(await taskEnv(),undefined);
  assert.equal(prompts,0);
  assert.equal((await launch()).env,undefined);
  assert(!trusted);
  response='Trust BerryCore';
  const o=await launch();
  const root=profile.env.NATIVE_TOOLS;
  assert.equal(o.shellPath,'/bin/sh');
  assert.equal(o.env.PATH,runtime+'/bin:'+root+'/bin:'+root+'/sbin:/bin:/usr/bin');
  assert.equal(o.env.LD_LIBRARY_PATH,runtime+':'+root+'/lib');
  assert(!JSON.stringify(o).includes('${env:'));
  assert.equal((await launch()).name,'BerryCore');
  assert.equal(prompts,2);
  assert.equal((await taskEnv()).PATH,o.env.PATH);
  api.workspace.isTrusted=false;
  assert.equal(await taskEnv(),undefined);
  api.workspace.isTrusted=true;
  api.env.remoteName='ssh-remote';
  assert.equal(await taskEnv(),undefined);
  assert.equal((await launch()).env,undefined);
  console.log('Passed missing installation, opt-in, runtime relocation, bundled tool order and remote isolation');
})().catch(e=>{console.error(e);process.exitCode=1;});
