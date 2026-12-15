// Runs only in the isolated loopback SSH integration test.
const fs=require('node:fs');
const assert=require('node:assert/strict');
module.exports=async(win,folder,until,wait)=>{
  const page=win.webContents;
  const js=async source=>{
    const result=await page.executeJavaScript('(()=>{try{return {value:('+source+')}}catch(error){return {error:String(error)}}})()');
    if(result.error)throw Error(result.error+' '+source.slice(0,90));
    return result.value;
  };
  async function local(check,label){
    for(let i=0;i<60;i++){
      if(await check())return;
      await wait(50);
    }
    const focus=await js('document.activeElement?.className');
    throw Error('Timed out waiting for '+label+', focus '+focus);
  }
  const mark=name=>folder+'../'+name;
  const exists=name=>fs.existsSync(mark(name));
  const key=keyCode=>{
    for(const type of ['keyDown','keyUp'])page.sendInputEvent({type,keyCode});
  };
  await until(()=>exists('pause-ready'),'editor ready for paused SSH');
  win.show();
  win.focus();
  page.focus();
  await until(()=>js('!!document.querySelector(".part.editor .monaco-editor.focused")'),'remote text focus');
  await until(()=>js("!!globalThis.__bb10State"),"remote connection listener");
  const count=await js(`(()=>{
    const connections=globalThis.__bb10TestConnections;
    for(const c of connections)c.protocol.pauseSocketWriting();
    globalThis.__bb10State({type:0,millisSinceLastIncomingData:45000});
    return connections.length;
  })()`);
  assert(count>=2);
  try{
    fs.writeFileSync(mark('paused'),'');
    await until(()=>exists('read-started'),'remote read issued');
    await wait(850);
    const blocked=()=>js('!!document.querySelector(".monaco-dialog-box")?.offsetHeight');
    assert(!await blocked(),'reconnection took focus');
    assert(!exists('read-finished'),'read did not stall');
    await page.insertText('offline-draft');
    const lines='document.querySelector(".part.editor .monaco-editor .view-lines")';
    await local(()=>js(lines+'.innerText.includes("offline-draft")'),'typed draft');
    const [x,y]=await js(`(()=>{const r=document.querySelector('.part.editor .monaco-editor').getBoundingClientRect();
      return [Math.floor(r.x+r.width/2),Math.floor(r.y+r.height/2)]})()`);
    page.sendInputEvent({type:'mouseWheel',x,y,deltaY:-580,deltaX:0});
    await local(()=>js('!'+lines+'.innerText.includes("offline-draft")'),'editor scroll');
    key('F1');
    await local(()=>js('!!document.querySelector(".quick-input-widget")?.offsetHeight'),'command palette');
    key('Escape');
    await local(()=>js('!document.querySelector(".quick-input-widget")?.offsetHeight'),'dismiss palette');
    page.sendInputEvent({type:'mouseDown',x,y,button:'right',clickCount:1});
    page.sendInputEvent({type:'mouseUp',x,y,button:'right',clickCount:1});
    await local(()=>js('!!document.querySelector(".context-view .monaco-menu")?.offsetHeight || Array.from(document.querySelectorAll(".shadow-root-host")).some(el=>el.shadowRoot?.querySelector(".monaco-menu")?.offsetHeight)'),'editor context menu');
    key('Escape');
    await js('globalThis.__bb10State({type:3,handled:false,attempt:5,millisSinceLastIncomingData:65000})');
    await local(()=>js('Array.from(document.querySelectorAll(".notification-list-item")).some(el=>el.innerText.includes("Reload Window"))'),'nonmodal reload action');
    assert(!await blocked(),'failed reconnect took focus');
    key('F1');
    await local(()=>js('!!document.querySelector(".quick-input-widget")?.offsetHeight'),'commands after permanent failure');
    key('Escape');
    assert(!exists('read-finished'));
    console.log('REMOTE_TEST: typed, scrolled and opened commands and context menu with pending SSH read');
  }finally{
    await js(`(()=>{for(const c of globalThis.__bb10TestConnections)c.protocol._socketWriter.resume();
      globalThis.__bb10State({type:4,millisSinceLastIncomingData:0,attempt:1});return true})()`);
    fs.writeFileSync(mark('resumed'),'');
  }
};
