// Exercise the packaged lifecycle methods with a missing renderer reply.
const assert = require('node:assert/strict');
const {EventEmitter} = require('node:events');
const {execFileSync} = require('node:child_process');
const vm = require('node:vm');
const source = execFileSync('unzip',['-p',process.argv[2]||'out/Code.bar',
    'native/runtime/resources/app/out/vs/code/electron-main/main.js'],{encoding:'utf8',maxBuffer:24*1024*1024});
const start = source.indexOf('onBeforeUnloadWindowInRenderer(u,d){');
const end = source.indexOf('quit(u){return this.doQuit',start);
assert(start>0 && end>start);
const ipc = new EventEmitter();
let timer;
const lifecycle = vm.runInNewContext('({oneTimeListenerTokenGenerator:0,'+
    source.slice(start,end).replace('}onWillUnloadWindowInRenderer','},onWillUnloadWindowInRenderer')+'})',{
    R:{validatedIpcMain:ipc}, setTimeout(fn,ms){assert.equal(ms,15000);timer=fn;return 1;},
    clearTimeout(id){if(id===1)timer=undefined;}
});
(async()=>{
    let message;
    const win={send(name,data){message=data;}};
    const prompt=lifecycle.onBeforeUnloadWindowInRenderer(win,2);
    assert(!timer);
    ipc.emit(message.cancelChannel);
    assert.equal(await prompt,true);
    assert(!timer);
    for(const [reason,missing] of [[1],[3],[4],[2],[2,true]]){
        const finish=lifecycle.onWillUnloadWindowInRenderer(win,reason);
        const channel=message.replyChannel;
        assert.equal(!!timer,reason===2);
        if(missing) timer();
        else ipc.emit(channel);
        await finish;
        assert(!timer);
        assert.equal(ipc.listenerCount(channel),0);
    }
    console.log('Passed save veto, normal unload, missing quit reply and IPC cleanup');
})().catch(err=>{console.error(err);process.exitCode=1;});
