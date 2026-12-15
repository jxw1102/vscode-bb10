// Test the real SSH host dispatcher with a fake process for each provider.
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm'),{EventEmitter}=require('node:events');
const source=fs.readFileSync(__dirname+'/../ports/code-oss-1.88.1/agent-host.cjs','utf8');
for(const [provider,flag] of Object.entries({codex:'--sandbox',claude:'--tools',copilot:'--available-tools',custom:'--available-tools',grok:'--permission-mode'})){
  for(const [hostTask,inline] of [[true,false],[false,false],[true,true]]) {
    const input=new EventEmitter();
    let spawned,timeout,stopped=false,body;
    const stream=()=>Object.assign(new EventEmitter(),{setEncoding(){return this;},end(text){body=text;}});
    function spawn(binary,args,options){
      spawned={binary,args,options};
      return Object.assign(new EventEmitter(),{stdin:stream(),stdout:stream(),stderr:stream(),exitCode:null,kill(){stopped=true;}});
    }
    const process={env:{HOME:'/tmp',COPILOT_MODEL:'mock',COPILOT_PROVIDER_BASE_URL:'https://example.invalid'},stdout:{write(){}},stdin:{}};
    vm.runInNewContext(source,{process,require:name=>name==='node:readline'?{createInterface:()=>input}:{spawn},
      setTimeout(fn,ms){timeout=ms;},clearTimeout(){}});
    const prompt='Run the sample suite';
    input.emit('line',JSON.stringify({provider,folder:'/fixture',prompt,inline,hostTask}));
    assert.equal(spawned.binary,provider==='custom'?'copilot':provider);
    assert.equal(spawned.options.cwd,'/fixture');
    assert.equal(spawned.args.includes(flag),!hostTask||inline);
    assert.equal(body??spawned.args.at(-1),prompt);
    assert.equal(timeout,inline?30000:hostTask?undefined:120000);
    input.emit('close');
    assert(stopped);
  }
}
console.log('Passed five provider routes, task tools, inline isolation, preview and cancellation');
