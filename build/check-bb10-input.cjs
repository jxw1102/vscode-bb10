const {app,BrowserWindow}=require('electron'),fs=require('fs'),assert=require('assert'),path=require('path')
const {execFileSync}=require('node:child_process')
const bar=process.argv[2]||path.resolve(__dirname,'../out/Code.bar')
const read=file=>execFileSync('unzip',['-p',bar,'native/runtime/resources/app/out/vs/'+file],{encoding:'utf8',maxBuffer:32*1024*1024})
const src=read('base/parts/sandbox/electron-sandbox/preload.js')
const main=read('code/electron-main/main.js')
const bridge=main.slice(main.indexOf('function installBlackBerryKeys'),main.indexOf("if(String(process.platform)==='qnx')installBlackBerryKeys"))
const preload=path.resolve(__dirname,'../out/.check-input-preload.js')
fs.writeFileSync(preload,'const {ipcRenderer:o,webFrame:t}=require("electron");'+src.slice(src.indexOf('// QNX workbench'),src.indexOf('function s(e)')).replace("String(process.platform) === 'qnx'",'true'))
app.whenReady().then(async()=>{
 assert.equal(process.versions.electron,'28.2.0')
 const win=new BrowserWindow({width:720,height:720,show:false,webPreferences:{preload,backgroundThrottling:false}})
 const wc=win.webContents
 new Function('contents','n',bridge+';installBlackBerryKeys(contents)')(wc,{app})
 wc.on('preload-error',(_,p,e)=>console.log(e))
 wc.on('console-message',(_,l,m)=>console.log(m))
 await win.loadURL('data:text/html,'+encodeURIComponent('<html><body><input id="focus"><div class="xterm" style="height:450px">Test</div></body></html>'))
 const js=s=>wc.executeJavaScript(s)
 wc.setZoomFactor(1)
 await new Promise(resolve=>setTimeout(resolve,150))
 const pause=()=>new Promise(r=>setTimeout(r,200))
 await js('document.querySelector("input").focus(); window.log=[]; window.onkeydown=e=>log.push([e.key,e.ctrlKey,e.shiftKey]);window.onwheel=e=>log.push(["wheel",e.deltaY]);window.onclick=e=>log.push(["click",e.target.className]);true')
 const keys=await js('[...document.querySelectorAll("#bb10-keybar button")].map(b=>{const r=b.getBoundingClientRect();return [Math.floor(r.x+10),Math.floor(r.y+10)]})')
 assert.equal(keys.length,14)
 assert.deepEqual(await js('[...document.querySelectorAll("#bb10-keybar button")].slice(8,11).map(b=>b.textContent)'),['→','','Home'])
 for(const i of [0,2,6]) for(const type of ['mouseDown','mouseUp'])wc.sendInputEvent({type,x:keys[i][0],y:keys[i][1],button:'left',clickCount:1})
 await pause()
 console.log('bar',await js('[log,document.activeElement.id]'))
 assert.deepEqual(await js('log[0]'),['ArrowDown',true,true])
 assert.equal(await js('document.activeElement.id'),'focus')
 for(const i of [0,2]) for(const type of ['mouseDown','mouseUp'])wc.sendInputEvent({type,x:keys[i][0],y:keys[i][1],button:'left',clickCount:1})
 await pause()
 for(const type of ['keyDown','keyUp'])wc.sendInputEvent({type,keyCode:'P'})
 await pause()
 assert.deepEqual(await js('log[1].slice(1)'),[true,true])
 assert.equal(await js('document.querySelectorAll("button[aria-pressed=true]").length'),0)
 for (const keyCode of ['/','`',',','=','-','[',']',';',"'","\\",'.']) {
   for(const type of ['mouseDown','mouseUp'])wc.sendInputEvent({type,x:keys[0][0],y:keys[0][1],button:'left',clickCount:1})
   for(const type of ['keyDown','keyUp'])wc.sendInputEvent({type,keyCode})
   await new Promise(resolve=>setTimeout(resolve,70))
   assert.deepEqual(await js('log.at(-1)'),[keyCode,true,false])
   assert.equal(await js('document.querySelectorAll("button[aria-pressed=true]").length'),0)
 }
 for(const type of ['mouseDown','mouseUp'])wc.sendInputEvent({type,x:keys[2][0],y:keys[2][1],button:'left',clickCount:1})
 for(const type of ['keyDown','keyUp'])wc.sendInputEvent({type,keyCode:'/'})
 await pause()
 assert.equal(await js('document.querySelector("input").value'),'?')
 console.log('Ctrl punctuation shortcuts and shifted slash passed')
 for (const mode of [1,0]) {
   for(const type of ['mouseDown','mouseUp'])wc.sendInputEvent({type,x:keys[9][0],y:keys[9][1],button:'left',clickCount:1})
   await pause()
   assert.equal(process.env.BB10_PAD_MOUSE,String(mode))
   assert.equal(await js('document.querySelectorAll("button")[9].querySelector("svg").dataset.mode'),mode?'mouse':'keyboard')
 }
 {
   assert(src.includes("send('PadHold'"))
   const press=async i=>{
     for(const type of ['mouseDown','mouseUp'])wc.sendInputEvent({type,x:keys[i][0],y:keys[i][1],button:'left',clickCount:1})
     await pause()
   }
   const state=async value=>{
     assert.equal(process.env.BB10_PAD_HOLD,String(value))
     assert.equal(await js('document.querySelectorAll("#bb10-keybar button")[13].getAttribute("aria-pressed")'),String(!!value))
   }
   assert.equal(await js('document.querySelectorAll("#bb10-keybar button")[13].querySelector("svg")!==null'),true)
   await press(9)
   wc.debugger.attach()
   const tap=async()=>{
     for(const type of ['touchStart','touchEnd'])await wc.debugger.sendCommand('Input.dispatchTouchEvent',{type,touchPoints:type==='touchStart'?[{x:keys[13][0],y:keys[13][1]}]:[]})
     await pause()
   }
   await tap();await state(1)
   // During a drag, a strip tap must not deliver mouse events at the
   // strip's screen position. The release belongs at the pointer tip.
   await js("window.drag=[];for(const k of ['mousedown','mouseup'])window.addEventListener(k,e=>drag.push([k,e.clientX,e.clientY]),true)")
   wc.sendInputEvent({type:'mouseDown',x:100,y:100,button:'left',clickCount:1})
   wc.sendInputEvent({type:'mouseMove',x:180,y:140,modifiers:['leftButtonDown']})
   await tap();await state(0)
   wc.sendInputEvent({type:'mouseUp',x:180,y:140,button:'left',clickCount:1})
   await pause()
   assert.deepEqual(await js('window.drag'),[['mousedown',100,100],['mouseup',180,140]])
   wc.debugger.detach()
   await press(13);await state(1)
   await press(9);await state(0)
   await press(9);await press(13);await state(1)
   await js("window.dispatchEvent(new Event('blur'))");await pause();await state(0)
   await press(9)
   console.log('Passed drag strip touch press, release, mode exit and blur')
 }
 const before=await js('document.getElementById("bb10-keybar").offsetHeight')
 for(const height of [72,265,0]){
   app.emit('bb10-keyboard-height',height)
   await new Promise(resolve=>setTimeout(resolve,height ? 200 : 360))
   assert.equal(await js('document.getElementById("bb10-keybar").offsetHeight'),before+height)
 }
 // Simulate the final BPS size arriving before the opening animation.
 await js(`window.motion=[];window.addEventListener('resize',()=>motion.push(document.getElementById('bb10-keybar').offsetHeight))`)
 for (const height of [72,0,8,24,51,70,72]) {
   app.emit('bb10-keyboard-height',height)
   await new Promise(resolve=>setTimeout(resolve,35))
 }
 await pause()
 assert.deepEqual(await js('motion'),[before+72])
 app.emit('bb10-keyboard-height',35)
 await pause()
 assert.deepEqual(await js('motion'),[before+72,before+35])
 console.log('Passed single resize during keyboard reveal and settled shrink')
 // BB10 sends physical keyboard height only when its bounds change. Code
 // zoom and a renderer reload must not require another keyboard notification.
 app.emit('bb10-keyboard-height',180)
 await pause()
 const layout=()=>js(`(()=>{
   const bar=document.querySelector('#bb10-keybar')
   const toggle=bar.children[9], rect=toggle.getBoundingClientRect()
   return {width:innerWidth,overflow:bar.scrollWidth-bar.clientWidth,
     clearance:innerHeight-rect.bottom,
     visible:rect.left>=0 && rect.right<=innerWidth+1 &&
       toggle.contains(document.elementFromPoint(rect.left+rect.width/2,rect.top+rect.height/2))}
 })()`)
 for(const zoom of [1.2,1.8,0.8,1]){
   wc.setZoomFactor(zoom)
   await pause()
   const bounds=await layout()
   console.log('Keyboard layout',zoom,bounds)
   assert(Math.abs(bounds.clearance*zoom-180)<=2)
   assert(bounds.visible)
   if(bounds.width>=600)assert.equal(bounds.overflow,0)
   if(bounds.overflow>0){
     await js('document.querySelector("#bb10-keybar").scrollLeft=9999')
     assert((await layout()).visible)
     await js('document.querySelector("#bb10-keybar").scrollLeft=0')
   }
 }
 const loaded=new Promise(resolve=>wc.once('did-finish-load',resolve))
 wc.reload()
 await loaded
 await pause()
 assert.equal((await layout()).clearance,180)
 app.emit('bb10-keyboard-height',0)
 await new Promise(resolve=>setTimeout(resolve,360))
 assert.equal((await layout()).clearance,0)
 await js('window.log=[];window.onwheel=e=>log.push(["wheel",e.deltaY]);window.onclick=e=>log.push(["click",e.target.className]);true')
 wc.debugger.attach()
 const touch=async(type,y)=>{await wc.debugger.sendCommand('Input.dispatchTouchEvent',{type,touchPoints:y?[{x:100,y}]:[]});await new Promise(r=>setTimeout(r,40))}
 await touch('touchStart',220);await touch('touchEnd',0);await pause()
 for(const dir of [-1,1]){
 await touch('touchStart',220)
 for(let n=1;n<5;n++)await touch('touchMove',220+dir*n*32)
 await touch('touchEnd',0);await pause()
 }
 const log=await js('log')
 console.log(log)
 assert.equal(log.filter(e=>e[0]==='click').length,1)
 for(const sign of [-1,1])assert(log.some(e=>e[0]==='wheel'&&sign*e[1]>0))
 app.exit(0)
}).catch(e=>{console.error(e);app.exit(1)})
setTimeout(()=>app.exit(2),25000)
