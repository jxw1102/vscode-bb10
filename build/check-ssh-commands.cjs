// Test the actual packaged dispatch method with an unresponsive extension host.
const assert=require('node:assert/strict');
const vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const js=execFileSync('unzip',['-p',process.argv[2]||'out/Code.bar',
  'native/runtime/resources/app/out/vs/workbench/workbench.desktop.main.js'],
  {encoding:'utf8',maxBuffer:48*1024*1024});
const start=js.indexOf('async executeCommand(m,...d){this._logService.trace("CommandService#executeCommand"');
const end=js.indexOf('}_tryExecuteCommand(',start);
assert(start>0 && end>start);
const dispatch=vm.runInNewContext('({'+js.slice(start,end+1)+'})',
  {E:{CommandsRegistry:{getCommand:()=>true}}});
(async()=>{
  for(const [command,ssh,immediate] of [
    ['type',true,true],['cursorLeft',true,true],['scrollDown',true,true],
    ['workbench.action.showCommands',true,true],['workbench.action.togglePanel',true,true],
    ['workbench.action.remote.close',true,true],['workbench.action.remote.showMenu',true,true],
    ['workbench.action.remote.close',false,false],['workbench.action.remote.showMenu',false,false],
    ['git.commit',true,false],['workbench.action.files.save',true,false],['type',false,false]
  ]){
    let release,executions=0,activations=0;
    const pending=new Promise(resolve=>{release=resolve;});
    const result=dispatch.executeCommand.call({
      _logService:{trace(){}},_extensionHostIsReady:true,
      _extensionService:{activationEventIsDone:()=>false,activateByEvent:()=>{activations++;return pending;},
        _environmentService:{remoteAuthority:ssh?'ssh-remote+fixture':undefined}},
      _tryExecuteCommand(id){assert.equal(id,command);executions++;}
    },command);
    await Promise.resolve();
    assert.equal(executions,Number(immediate),command);
    if(ssh && command.startsWith('workbench.action.remote.'))assert.equal(activations,0);
    release();
    await result;
    assert.equal(executions,1,command);
  }
  console.log('Passed immediate SSH UI commands, unchanged save, Git and local routing, no replay');
})().catch(error=>{console.error(error);process.exitCode=1;});
