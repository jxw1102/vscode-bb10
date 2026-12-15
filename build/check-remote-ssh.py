"""Mac integration test of the BAR's real resolver with an isolated loopback OpenSSH instance."""
from pathlib import Path
import argparse, json, os, pwd, shutil, signal, socket, subprocess as sp, tempfile, time

from host_code188 import electron, extract_app, write_task_fixture, setup_debug_project

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('bar', nargs='?', default='out/Code.bar')
parser.add_argument('--stage-build', type=int, help='Test pending browser changes with an earlier archive')
parser.add_argument('--ollama-model', help='Also exercise live Chat with a local Ollama model')
parser.add_argument('--ollama-port', type=int, default=11434)
args = parser.parse_args()
user = pwd.getpwuid(os.getuid()).pw_name
assert os.getuid() != 0
with tempfile.TemporaryDirectory(prefix='bb-ssh-', dir=Path.home()) as tmp:
    root = Path(tmp)
    app = root/'app'
    folder = root/'folder'
    home = root/'home'
    test = app/'extensions/local.bb10-ssh-test'
    for path in (folder, home, test, root/'profile/User'):
        path.mkdir(parents=True)
    switches = extract_app(args.bar, app)
    if args.stage_build:
        from bb10_help import adapt_help
        from bb10_window import adapt_window
        if args.stage_build >= 58:
            shutil.copytree('ports/code-oss-1.88.1/ssh-agents', app/'extensions/cyberberry.ssh-agents',dirs_exist_ok=True)
        if args.stage_build >= 61:
            from bb10_remote_ssh import stage_remote_ssh
            stage_remote_ssh(app)
        if args.stage_build >= 63:
            from bb10_performance import adapt_client
            adapt_client(app)
            switches.extend(['--enable-features=NonBlockingCommit','--num-raster-threads=2'])
        adapt_window(app)
        adapt_help(app, args.stage_build)
        canvas = '--disable-features=CanvasFreeMemoryWhenHidden'
        if args.stage_build >= 55 and canvas not in switches:
            switches.append(canvas)
    product = json.loads((app/'product.json').read_text())
    if product.get('bb10Build',0) >= 80:
        # Instrument only the disposable client. Pause the actual SSH workspace
        # protocol and drive the long-outage UI without waiting for its deadline.
        import base64, hashlib
        name='vs/workbench/workbench.desktop.main.js'
        workbench=app/'out'/name
        code=workbench.read_text()
        for old,new in [
            # Use Code's custom context menus on the Mac test host too.
            ('!d.isMacintosh&&!(0,m.hasNativeTitlebar)(_)','true'),
            ('K._instances.push(this),','K._instances.push(this),globalThis.__bb10TestConnections=K._instances,'),
            ('Le.onDidStateChange(Me=>{switch(Fe?.stopTimer()', '(globalThis.__bb10Commands=Se,Le).onDidStateChange(globalThis.__bb10State=Me=>{switch(Fe?.stopTimer()')]:
            assert code.count(old)==1,old
            code=code.replace(old,new)
        workbench.write_text(code)
        product['checksums'][name]=base64.b64encode(hashlib.sha256(workbench.read_bytes()).digest()).decode().rstrip('=')
        (app/'product.json').write_text(json.dumps(product))
        shutil.copy('build/check-ssh-interruption.cjs',app/'interruption.cjs')
    if product.get('bb10Build',0) >= 58:
        # Keep test sessions away from the user's real CLI accounts. Only the
        # copied extension sees this temporary path and disposable fake CLI.
        bridge = app/'extensions/cyberberry.ssh-agents/extension.cjs'
        js = bridge.read_text()
        start = js.index('PATH="$HOME/.local/bin:')
        end = js.index('; export PATH',start)
        tools = root/'agent-bin'
        tools.mkdir()
        if product.get('bb10Build',0) >= 61:
            host=app/'extensions/jeanp413.open-remote-ssh/lib/agent-host.cjs'
            code=host.read_text()
            host_start=code.index('env.PATH = [')
            host_end=code.index("  env.NO_COLOR",host_start)
            host.write_text(code[:host_start]+'env.PATH = '+json.dumps(str(tools))+';\n'+code[host_end:])
        for name in ('copilot','claude','codex','grok'):
            cli = tools/name
            cli.write_text("""#!/bin/sh
test "$BB10_TEST_SERVER" = loopback || exit 1
if ! test -t 0; then
    for last in "$@"; do :; done
    case "$last" in
      *"Perform the latest user request"*"Run the sample test suite"*)
        case " $* " in *" --available-tools "*|*" --allow-all-tools "*) exit 42 ;; esac
        /bin/sh ./sample-test.sh || exit 43
        echo 'Sample tests passed' ;;
      *"Complete the source"*) echo inline > ../inline-invoked; echo 'return 42;' ;;
      *"Organize the sample project"*"old text"*)
        echo '{"action":"workspace","operations":[{"op":"move","path":"sample-folder","to":"projects/sample-folder"},{"op":"create","path":"new/created.txt","text":"created"},{"op":"move","path":"old.txt","to":"renamed.txt"},{"op":"copy","path":"copy-source.txt","to":"copied.txt"},{"op":"edit","path":"other.txt","changes":[{"before":"old text","after":"changed text"}]}]}' ;;
      *"Organize the sample project"*) echo '{"action":"inspect","list":["."],"read":["other.txt"]}' ;;
      *"Change the first comment directly"*"nearCursor"*) echo direct > ../direct-invoked; echo '{"action":"edit","changes":[{"before":"// Mac fixture","after":"// Plain message"}]}' ;;
      *"Replace only the selected"*) echo '// Edited in chat' ;;
      *"question"*"What is the result?"*"Mac fixture"*) echo 'SSH_CHAT_ANSWER' ;;
      *) exit 12 ;;
    esac
    exit 0
fi
name=${0##*/}
if test "$name" = copilot && test -n "$COPILOT_PROVIDER_BASE_URL"; then
    test "$COPILOT_MODEL" = fixture-model || exit 2
    name=custom
fi
if test "$name" = copilot && test "$#" = 2 && test "$1" = --interactive; then
    printf '%s' "$2" > .agent-prompt
    echo waiting > .agent-session
    read answer
    test "$answer" = approve || exit 3
    echo '// Reviewed edit' >> example.js
    echo edited > .agent-session
    exit 0
fi
echo "$name $#" > .agent-session
read answer
test "$answer" = approve && echo "approved $name" > .agent-session
""")
            cli.chmod(0o700)
        bridge.write_text(js[:start]+'COPILOT_PROVIDER_BASE_URL=http://127.0.0.1:1; COPILOT_MODEL=fixture-model; '
                          'export COPILOT_PROVIDER_BASE_URL COPILOT_MODEL; PATH="'+str(tools)+'"'+js[end:])
    extension = 'extensions/jeanp413.open-remote-ssh/'
    assert product['version']=='1.88.1'
    relative = Path('.vscode-server-oss/bin')/product['commit']
    assert relative == Path('.vscode-server-oss/bin/e170252f762678dec6ca2cc69aba1570769a5d39')
    server = home/relative
    server.parent.mkdir(parents=True)
    sp.run(['cp','-cR',Path.home()/relative,server],check=True)
    if product.get('bb10Build',0) >= 63:
        from bb10_performance import adapt_git
        adapt_git(server)
    # Drive real Mac window visibility around one remote terminal operation.
    # Limit the wrapper to this temporary app and the second (restored) launch.
    package = json.loads((app/'package.json').read_text())
    assert package['main'] in ('./out/main','./out/main.js')
    package['main'] = './visibility.cjs'
    (app/'package.json').write_text(json.dumps(package))
    (app/'visibility.cjs').write_text(r'''const {app,shell}=require('electron');
const fs=require('node:fs');
const folder=__dirname+'/../folder/';
// Stand in for the OS browser only at Electron's last handoff. Fetch the
// forwarded page so a URL generated without a working tunnel cannot pass.
shell.openExternal=async value=>{
  const url=new URL(value);
  if(url.protocol!=='http:' || !['localhost','127.0.0.1'].includes(url.hostname))
    throw Error('Unexpected non-loopback browser request');
  const response=await new Promise((resolve,reject)=>{
    const req=require('node:http').get(url,{family:4,agent:false},res=>{
      let body='';
      res.on('data',chunk=>body+=chunk);
      res.on('end',()=>resolve(body));
    });
    req.setTimeout(5000,()=>req.destroy(Error('Preview request timed out')));
    req.on('error',reject);
  });
  fs.writeFileSync(folder+'browser-result.json',JSON.stringify({url:value,response}));
};
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function until(check,label) {
  for(let i=0;i<900;i++) {
    if(await check()) return;
    await wait(50);
  }
  throw Error('Timed out waiting for '+label);
}
if(process.env.BB10_TEST_ATTEMPT==='recent'){
  let windows=0;
  app.on('browser-window-created',(_,win)=>{
    if(++windows>1)return app.exit(3);
    win.webContents.once('did-finish-load',async()=>{
      try{
        win.setContentSize(720,720);
        await until(()=>win.webContents.executeJavaScript(`(()=>{
          const row=document.querySelector('.gettingStartedContainer li .path')?.closest('li');
          const path=row?.querySelector('.path');
          if(!path?.offsetWidth)return false;
          path.click();
          return true;
        })()`),'remote Recent row');
        if(process.env.BB10_TEST_CLOSE_REMOTE==='yes'){
          const marker=process.env.BB10_TEST_REPORT+'.ready';
          await until(()=>fs.existsSync(marker),'restored SSH workspace');
          await until(()=>win.webContents.executeJavaScript(
            '!!globalThis.__bb10Commands && globalThis.__bb10TestConnections?.length>=2'
          ),'ready SSH command service and both connections');
          const started=Date.now();
          const submitted=await win.webContents.executeJavaScript(`(()=>{
            const connections=globalThis.__bb10TestConnections;
            if(!globalThis.__bb10Commands || connections.length<2)return false;
            for(const c of connections)c.protocol.pauseSocketWriting();
            globalThis.__bb10State({type:0,millisSinceLastIncomingData:45000});
            globalThis.__bb10Commands.executeCommand('workbench.action.remote.close');
            return true;
          })()`);
          if(!submitted)throw Error('Missing active SSH connection or command service');
          await until(()=>fs.existsSync(process.env.BB10_TEST_REPORT),'local window after interrupted SSH');
          console.log('REMOTE_TEST: local window after paused SSH close in '+(Date.now()-started)+'ms');
        }
      }catch(e){console.error(e);app.exit(1)}
    });
  });
}
if(process.env.BB10_TEST_FINGERPRINT && process.env.BB10_TEST_ATTEMPT==='1')
app.once('browser-window-created',(_,win)=>{
  (async()=>{
    await until(async()=>{
      try {
        return await win.webContents.executeJavaScript(`(()=>{
          const dialog=document.querySelector('.monaco-dialog-box');
          if(!dialog?.innerText.includes('127.0.0.1') ||
             !dialog.innerText.includes(${JSON.stringify(process.env.BB10_TEST_FINGERPRINT)})) return false;
          const buttons=Array.from(dialog.querySelectorAll('.monaco-button'));
          const connect=buttons.find(b=>b.innerText.trim()==='Connect');
          if(!connect || !buttons.some(b=>b.innerText.trim()==='Cancel'))return false;
          connect.click();
          return true;
        })()`);
      }catch{return false;}
    },'verified loopback host fingerprint dialog');
    fs.writeFileSync(folder+'../verified-loopback','passed');
    if(process.env.BB10_TEST_INTERRUPTION==='yes')
      await require('./interruption.cjs')(win,folder,until,wait);
    console.log('REMOTE_TEST: SSH dialog displayed the expected host and fingerprint, Connect and Cancel');
  })().catch(error=>{console.error(error);app.exit(1);});
});
if(process.env.BB10_TEST_AGENT==='yes' && process.env.BB10_TEST_ATTEMPT==='1')
app.once('browser-window-created',(_,win)=>{
  (async()=>{
    for(const label of ['Claude Code','Codex','Grok Build','Custom API','GitHub Copilot']){
      const title=label==='GitHub Copilot'?'Choose an agent for this file':'SSH coding agents';
      await until(async()=>{
        try {
          return await win.webContents.executeJavaScript(`(()=>{
            const widget=document.querySelector('.quick-input-widget');
            if(!widget || !widget.offsetHeight || !widget.innerText.includes(${JSON.stringify(title)}))return false;
            const rows=Array.from(widget.querySelectorAll('.monaco-list-row'));
            const row=rows.find(r=>r.innerText.includes(${JSON.stringify(label)}));
            if(!row)return false;
            row.dispatchEvent(new MouseEvent('mousedown',{bubbles:true}));
            row.dispatchEvent(new MouseEvent('mouseup',{bubbles:true}));
            row.click();
            return true;
          })()`);
        }catch{return false;}
      },label+' in agent picker');
      console.log('REMOTE_TEST: selected '+label);
    }
    await until(()=>win.webContents.executeJavaScript(`(()=>{
      const widget=document.querySelector('.quick-input-widget');
      return Boolean(widget?.offsetHeight && widget.innerText.includes('example.js lines 1–1') &&
        widget.contains(document.activeElement) && document.activeElement.tagName==='INPUT');
    })()`),'selection prompt');
    await win.webContents.insertText('Add a comment & preserve "this" line');
    for(const type of ['keyDown','keyUp'])win.webContents.sendInputEvent({type,keyCode:'Enter'});
    if(require('./product.json').bb10Build>=61){
      const inUI=async selector=>win.webContents.executeJavaScript('document.querySelector('+JSON.stringify(selector)+')?.innerText || ""');
      let attempts=0;
      await until(async()=>{
        const ui=await inUI('.interactive-session');
        if(++attempts%60===0)console.log('REMOTE_TEST: Chat status '+JSON.stringify(ui.slice(-400)));
        return ui.includes('SSH_CHAT_ANSWER');
      },'native SSH chat answer');
      if(process.env.BB10_TEST_TEXT_CHAT) {
        await until(async()=>win.webContents.executeJavaScript(
          '!!document.querySelector(".interactive-session .codicon-send")'),'chat send button');
        if(await win.webContents.executeJavaScript(
          '!!document.querySelector(".interactive-session .codicon-mic")')) throw Error('Voice chat button visible');
        console.log('REMOTE_TEST: Send visible without voice chat button');
      }
      win.focus();
      fs.writeFileSync(folder+'../chat-tested','passed');
      await until(async()=> (await inUI('.monaco-editor .ghost-text'))?.length>0 ||
        await win.webContents.executeJavaScript('!!document.querySelector(".ghost-text, .ghost-text-decoration, .ghost-text-view-zone")'),'inline suggestion');
      fs.writeFileSync(folder+'../inline-tested','passed');
      await until(async()=>win.webContents.executeJavaScript(`(()=>{
        const button=Array.from(document.querySelectorAll('.interactive-session .monaco-button')).find(el=>el.innerText==='Review changes');
        if(!button)return false;
        button.click();return true;
      })()`),'review change button');
      await until(async()=>win.webContents.executeJavaScript(`(()=>{
        if(!document.querySelector('.monaco-diff-editor'))return false;
        const apply=Array.from(document.querySelectorAll('.notifications-toasts .monaco-button')).find(el=>el.innerText==='Apply');
        if(!apply)return false;
        apply.click();return true;
      })()`),'apply diff');
      fs.writeFileSync(folder+'../diff-tested','passed');
      console.log('REMOTE_TEST: SSH Chat, ghost text and diff controls verified');
      if(process.env.BB10_TEST_MODEL){
        await until(async()=> (await inUI('.quick-input-widget')).includes('Chat and inline suggestions'),'provider menu');
        const enter=()=>{for(const type of ['keyDown','keyUp'])win.webContents.sendInputEvent({type,keyCode:'Enter'});};
        await win.webContents.insertText('Ollama');
        await wait(300);
        enter();
        for(const [label,value] of [['Ollama model',process.env.BB10_TEST_MODEL],['Ollama port',process.env.BB10_TEST_PORT]]){
          await until(async()=> (await inUI('.quick-input-widget')).includes(label),label);
          await win.webContents.executeJavaScript('document.activeElement.select()');
          await win.webContents.insertText(value);
          await wait(300);
          enter();
        }
        let count=0;
        await until(async()=>{
          const ui=await inUI('.interactive-session');
          if(++count%50===0)console.log('REMOTE_TEST: live '+ui.slice(-190));
          return ui.includes('23 plus 19') && ui.split('23 plus 19').pop().includes('42');
        },'live model answer');
        fs.writeFileSync(folder+'../live-tested','passed');
        console.log('REMOTE_TEST: local Ollama model answered 42 in SSH Chat');
        await until(async()=>win.webContents.executeJavaScript('!!document.querySelector(".ghost-text, .ghost-text-decoration, .ghost-text-view-zone")'),'live inline completion');
        fs.writeFileSync(folder+'../live-inline','passed');
      }
    }
  })().catch(error=>{console.error(error);app.exit(1);});
});
if(process.env.BB10_TEST_ATTEMPT==='2') app.once('browser-window-created',(_,win)=>{
  (async()=>{
    console.log('REMOTE_TEST: waiting for remote command');
    const state=()=>win.webContents.executeJavaScript('document.visibilityState');
    await until(()=>fs.existsSync(folder+'ready-to-hide'),'remote terminal');
    if(require('./product.json').bb10Build>=55 &&
       !app.commandLine.getSwitchValue('disable-features').split(',').includes('CanvasFreeMemoryWhenHidden'))
      throw Error('Code lost the hidden canvas workaround');
    await win.webContents.executeJavaScript(`new Promise(resolve=>{
      const canvas=document.createElement('canvas');
      canvas.id='bb10-restore-test';
      canvas.width=canvas.height=512;
      canvas.style.cssText='position:fixed;top:0;left:0;z-index:100000;width:32px;height:32px';
      document.body.appendChild(canvas);
      const ctx=canvas.getContext('2d');
      ctx.fillStyle='#13579b';
      ctx.fillRect(0,0,512,512);
      requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true)));
    })`);
    console.log('REMOTE_TEST: hiding page');
    // Mac hide alone leaves Chromium visible on some displays. In
    // Chromium 120, Frozen calls WasHidden, then Active clears only the
    // freeze. Verify document visibility before letting the shell proceed.
    win.hide();
    const protocol=win.webContents.debugger;
    protocol.attach();
    for(const state of ['frozen','active'])
      await protocol.sendCommand('Page.setWebLifecycleState',{state});
    await until(async()=>await state()==='hidden','hidden page');
    fs.writeFileSync(folder+'hidden','');
    console.log('REMOTE_TEST: allowed remote write');
    await until(()=>fs.readFileSync(folder+'example.js','utf8').split('// Terminal edit').length===3,'remote edit while hidden');
    if(await state()!=='hidden') throw Error('Editor became visible too early');
    console.log('REMOTE_TEST: confirmed remote write');
    win.show();
    // Cocoa may not emit an occlusion change on a headless Mac. Drive the
    // foreground transition through Chromium and check the page actually paints.
    await protocol.sendCommand('Emulation.setFocusEmulationEnabled',{enabled:true});
    await until(async()=>await state()==='visible','visible page');
    await win.webContents.executeJavaScript('new Promise(resolve=>requestAnimationFrame(()=>resolve(true)))');
    const pixel=await win.webContents.executeJavaScript(`(()=>{
      const canvas=document.getElementById('bb10-restore-test');
      const value=Array.from(canvas.getContext('2d').getImageData(100,100,1,1).data);
      canvas.remove();
      return value.join(',');
    })()`);
    if(pixel!=='19,87,155,255') throw Error('Lost canvas contents on restore: '+pixel);
    console.log('REMOTE_TEST: canvas survived hide and restore');
    fs.writeFileSync(folder+'shown','');
    console.log('REMOTE_TEST: SSH terminal edited a file while the page was hidden');
  })().catch(error=>{console.error(error);app.exit(1);});
});
require('./out/main');
''')
    (test/'package.json').write_text(json.dumps(dict(name='bb10-ssh-test',publisher='local',version='0.0.1',
        engines={'vscode':'^1.88.1'},extensionKind=['ui'],main='./startup.cjs',
        activationEvents=['onStartupFinished'])))
    # Code excludes extension development windows from normal session restore.
    # Run a temporary built-in UI extension and quit through the workbench.
    (test/'startup.cjs').write_text(r'''const vscode = require('vscode');
const fs = require('node:fs');
exports.activate = () => {
  setImmediate(async () => {
    const report = process.env.BB10_TEST_REPORT;
    try {
      if(process.env.BB10_TEST_ATTEMPT==='recent'){
        const uri=vscode.workspace.workspaceFolders?.[0]?.uri;
        if(!uri && process.env.BB10_TEST_CLOSE_REMOTE==='yes' && fs.existsSync(report+'.ready')){
          if(vscode.env.remoteName)throw Error('Remote authority retained after close');
          console.log('REMOTE_TEST: closed disconnected SSH workspace to local window');
          fs.writeFileSync(report,'passed');
          await vscode.commands.executeCommand('workbench.action.quit');
          return;
        }
        if(uri?.scheme==='file'){
          await vscode.commands.executeCommand('workbench.action.openWalkthrough');
          return;
        }
        if(uri?.scheme!=='vscode-remote'||uri.authority!==process.env.BB10_RECENT_AUTHORITY ||
           !(await vscode.workspace.fs.readFile(vscode.Uri.joinPath(uri,'example.js'))).length)
          throw Error('Recent link did not open the original remote folder');
        if(process.env.BB10_TEST_CLOSE_REMOTE==='yes'){
          fs.writeFileSync(report+'.ready','ready');
          return;
        }
      }else await require('./check.cjs').run();
      fs.writeFileSync(report,'passed');
    } catch (error) {
      fs.writeFileSync(report,String(error.stack || error));
    }
    await vscode.commands.executeCommand('workbench.action.quit');
  });
};
''')
    shutil.copy('build/check-remote-folder.cjs',test/'check.cjs')
    shutil.copy('build/check-debug-workbench.cjs',test/'debug.cjs')
    shutil.copy('build/check-search-editor.cjs',test/'search.cjs')
    shutil.copy('build/check-workspace-task.cjs',test/'task.cjs')
    (folder/'calculate.js').write_text('''function calculate(input) {
  const subtotal = input * 2;
  const total = subtotal + 2;
  return total;
}
require('fs').writeFileSync('result.json',JSON.stringify({total:calculate(20),platform:process.env.BB_DEBUG_PLATFORM,server:process.env.BB10_TEST_SERVER,exe:process.execPath,version:process.version}));
''')
    setup_debug_project(app, folder, server/'node')
    (folder/'draft.txt').write_text('original\n')
    (folder/'preview.cjs').write_text(r'''const fs=require('node:fs');
const http=require('node:http');
if(process.env.BB10_TEST_SERVER!=='loopback')throw Error('Missing remote environment');
const server=http.createServer((request,response)=>{
  response.end('Orbit '+request.url);
  server.close();
});
server.listen(0,'127.0.0.1',()=>fs.writeFileSync('preview-port',String(server.address().port)));
setTimeout(()=>server.close(),20000).unref();
''')
    (folder/'example.js').write_text('// Mac fixture\n')
    for git_args in [['init','-q'],['add','example.js'],['-c','user.name=Test','-c','user.email=test@localhost',
        '-c','commit.gpgsign=false','commit','-qm','Initial']]:
        sp.run(['git',*git_args],check=True,cwd=folder)
    if product.get('bb10Build',0) >= 63:
        # Keep the root repository active and 66 unopened neighbours idle.
        for n in range(66):
            sp.run(['git','init','-q',folder/f'idle-{n}'],check=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    for name in ['host','client']:
        sp.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',root/name],check=True)
    prompt = product.get('bb10Build',0) >= 57
    (root/'known_hosts').write_text('' if prompt else f'[127.0.0.1]:{port} '+(root/'host.pub').read_text())
    (root/'sshd_config').write_text(f'''ListenAddress 127.0.0.1
Port {port}
HostKey {root}/host
PidFile {root}/sshd.pid
AuthorizedKeysFile {root}/client.pub
AllowUsers {user}
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
AllowAgentForwarding no
AllowTcpForwarding local
PermitOpen 127.0.0.1:* localhost:*
SetEnv HOME={home} ZDOTDIR={home} BB10_TEST_SERVER=loopback
''')
    # Use the actual target parser from the shipping BAR.
    target = json.loads(sp.check_output(['node','-e',
        'console.log(JSON.stringify(require(process.argv[1]).parseTarget(process.argv[2])))',
        app/extension/'lib/ssh-target.cjs', f'ssh -p {port} {user}@127.0.0.1'],text=True))
    alias = target['alias']
    (root/'config').write_text(target['block'] + f'''    IdentityFile {root}/client
    IdentitiesOnly yes
    UserKnownHostsFile {root}/known_hosts
''')
    (root/'profile/User/settings.json').write_text(json.dumps({
        'typescript.disableAutomaticTypeAcquisition':True,
        'remote.SSH.configFile':str(root/'config'),'remote.SSH.enableAgentForwarding':False,
        'remote.SSH.serverInstallPath':{alias:str(home/'.vscode-server-oss')},
        'remote.SSH.verifyUnknownHosts':'ask' if prompt else 'reject'}))
    env = {k:v for k,v in os.environ.items() if k in ('PATH','USER','LANG','TMPDIR','LOGNAME')}
    authority = 'ssh-remote+'+json.dumps({'hostName':alias},separators=(',',':')).encode().hex()
    if prompt:
        env['BB10_TEST_FINGERPRINT'] = sp.check_output(
            ['ssh-keygen','-lf',root/'host.pub','-E','sha256'],text=True).split()[1]
    if product.get('bb10Build',0) >= 58:
        env['BB10_TEST_AGENT']='yes'
        if product.get('bb10Build',0)>=61:
            env['BB10_TEST_CHAT']='yes'
            if product.get('bb10Build',0) >= 72:
                env['BB10_TEST_DIRECT']='yes'
            if product.get('bb10Build',0) >= 73:
                env['BB10_TEST_PROJECT']='yes'
            if product.get('bb10Build',0) >= 74:
                env['BB10_TEST_TEXT_CHAT']='yes'
            if product.get('bb10Build',0) >= 78:
                env['BB10_TEST_HOST_TOOLS']='yes'
            if product.get('bb10Build',0)>=80:
                env['BB10_TEST_INTERRUPTION']='yes'
            if product.get('bb10Build',0)>=63:
                env['BB10_TEST_LIMITS']='yes'
            if args.ollama_model:
                env.update(BB10_TEST_MODEL=args.ollama_model, BB10_TEST_PORT=str(args.ollama_port))
    env.update(HOME=str(home), BB10_TEST_AUTHORITY=authority, BB10_TEST_SERVER_NODE=str(server/'node'))
    with (root/'daemon.log').open('w') as log, (root/'client.log').open('w') as output:
        daemon = sp.Popen(['/usr/sbin/sshd','-D','-e','-f',root/'sshd_config'],env=env,stderr=log)
        editor = None
        try:
            time.sleep(.25)
            assert daemon.poll() is None, 'Test SSH daemon exited'
            pids = []
            for attempt in (1, 2):
                env['BB10_TEST_ATTEMPT'] = str(attempt)
                write_task_fixture(folder, server/'node', 'process' if attempt == 1 else 'shell')
                profile = root/'profile'
                (folder/'result.txt').unlink(missing_ok=True)
                (folder/'result.json').unlink(missing_ok=True)
                for name in ('preview-port', 'browser-result.json'):
                    (folder/name).unlink(missing_ok=True)
                report = root/f'report-{attempt}'
                env['BB10_TEST_REPORT'] = str(report)
                target_args = ['--remote='+authority,folder] if attempt == 1 else []
                editor = sp.Popen([electron,*switches,'--user-data-dir='+str(profile),'--extensions-dir='+str(root/'extensions'),
                    '--skip-welcome','--skip-release-notes','--disable-updates','--disable-workspace-trust',
                    '--disable-telemetry',*target_args],env=env,stdout=output,stderr=sp.STDOUT,start_new_session=True)
                result = editor.wait(timeout=55)
                assert result == 0, report.read_text() if report.exists() else f'Code exited with status {result}'
                assert report.is_file(), 'Code quit before the test extension ran'
                assert report.read_text()=='passed', report.read_text()
                if attempt==1 and 'BB10_TEST_AGENT' in env:
                    assert (root/'agents-tested').read_text()=='copilot claude codex grok custom'
                    assert (folder/'example.js').read_text().count('// Reviewed edit')==1
                    if 'BB10_TEST_HOST_TOOLS' in env:
                        assert (folder/'sample-result').read_text().strip()=='passed'
                        print('Verified default SSH chat ran a project test script with a disposable host agent')
                    if 'BB10_TEST_PROJECT' in env:
                        assert (folder/'new/created.txt').read_text()=='created'
                        assert (folder/'copied.txt').read_text()=='copy source'
                        assert (folder/'renamed.txt').read_text()=='move source'
                        assert not (folder/'old.txt').exists()
                        assert not (folder/'sample-folder').exists()
                        assert (folder/'projects/sample-folder/sub/file.txt').read_text()=='folder contents'
                        assert (folder/'other.txt').read_text()=='old text'
                        print('Verified plain chat project inspection, folder move, create, file move, copy and unsaved cross-file edit')
                    if 'BB10_TEST_DIRECT' in env:
                        assert (root/'direct-invoked').read_text().strip()=='direct'
                        print('Verified direct SSH chat edit without selection, unsaved buffer and Undo')
                    print('Verified five interactive agent routes, saved selection and approved edit with disposable remote CLIs')
                if prompt:
                    assert (root/'verified-loopback').read_text()=='passed'
                    assert (root/'host.pub').read_text().split()[1] in (root/'known_hosts').read_text()
                preview = json.loads((folder/'browser-result.json').read_text())
                assert preview['response']=='Orbit /orbit/flight?name=Aurora'
                print('Confirmed remote page at remapped browser URL', preview['url'])
                assert (folder/'draft.txt').read_text() == ('original\n' if attempt==1 else 'unsaved\noriginal\n')
                if attempt == 2:
                    assert (folder/'shown').is_file()
                    print('Restored SSH workspace and recovered an unsaved draft without host or folder arguments')
                assert (folder/'build input.txt').read_text()=='status\n  ready\n'
                assert (folder/'example.js').read_text().count('Saved remotely') == attempt
                assert (folder/'example.js').read_text().count('Terminal edit') == attempt
                assert not (folder/'created.js').exists() and not (folder/'renamed.js').exists()
                tracked = sp.check_output(['git','diff','--cached','--name-only'],cwd=folder,text=True)
                assert tracked.splitlines() == ['example.js'], tracked
                staged = sp.check_output(['git','show',':example.js'],cwd=folder)
                assert staged == (folder/'example.js').read_bytes(), 'Remote index has stale contents'
                print('Verified remote Git index after SSH session', attempt)
                debug = json.loads((folder/'result.json').read_text())
                assert debug['server']=='loopback' and debug['total']==42
                assert Path(debug['exe']).samefile(server/'node')
                assert (root/'daemon.log').read_text().count('Accepted publickey') >= attempt
                pid = int((home/'.vscode-server-oss'/f".{product['commit']}.pid").read_text())
                pids.append(pid)
            if product.get('bb10Build',0)>=68:
                local = root/'local'
                local.mkdir()
                report = root/'recent-result'
                if product.get('bb10Build',0)>=83:
                    env['BB10_TEST_CLOSE_REMOTE']='yes'
                env.update(BB10_TEST_ATTEMPT='recent',BB10_TEST_REPORT=str(report),
                           BB10_RECENT_AUTHORITY=authority)
                editor = sp.Popen([electron,*switches,'--user-data-dir='+str(profile),
                    '--extensions-dir='+str(root/'extensions'),'--skip-release-notes','--disable-updates',
                    '--disable-workspace-trust','--disable-telemetry',local],env=env,stdout=output,
                    stderr=sp.STDOUT,start_new_session=True)
                result = editor.wait(timeout=55)
                if result or not report.is_file():
                    print('Recent session exit',result,'remote opened',Path(str(report)+'.ready').exists())
                    print((root/'client.log').read_text(errors='replace')[-950:])
                assert result==0 and report.is_file() and report.read_text()=='passed', (
                    report.read_text() if report.is_file() else 'Remote Recent link failed')
                print('Opened SSH folder from a local Welcome page and read a file in the same window')
            if 'BB10_TEST_LIMITS' in env:
                logs = (home/'.vscode-server-oss').rglob('Git.log')
                opened = [line.split('Open repository: ',1)[1]
                          for log_file in logs for line in log_file.read_text().splitlines()
                          if 'Open repository: ' in line]
                assert opened and all(Path(name).samefile(folder) for name in opened), opened[:5]
                print('Opened only the workspace root with 66 idle nested repositories')
            assert pids[0] == pids[1], f'Reconnect replaced the server {pids}'
            print('Reused Code server PID', pids[0], 'across two SSH connections')
            print('Passed SSH transport, folder edit, search and Git terminal')
        finally:
            if editor and editor.poll() is None:
                os.killpg(editor.pid,signal.SIGTERM)
                try:
                    editor.wait(timeout=10)
                except sp.TimeoutExpired:
                    os.killpg(editor.pid,signal.SIGKILL)
                    editor.wait(timeout=5)
            # Shut down only the disposable Code server and its launcher.
            table = sp.check_output(['ps','-axww','-o','pid=,command='], text=True)
            for row in table.splitlines():
                parts = row.strip().split(None, 1)
                if len(parts) == 2 and (str(server/'out/server-main.js') in parts[1] or
                                        str(server/'bin/code-server-oss') in parts[1]):
                    try:
                        os.kill(int(parts[0]),signal.SIGTERM)
                    except ProcessLookupError:
                        pass
            daemon.terminate()
            daemon.wait(timeout=5)
            # Let the server's terminal and workspace helpers finish flushing
            # their files before TemporaryDirectory removes the test home.
            for _ in range(50):
                commands = sp.check_output(['ps','-axww','-o','command='], text=True)
                if str(root) not in commands:
                    break
                time.sleep(.1)
            else:
                raise RuntimeError('Test workspace still has active helpers')
            for line in (root/'client.log').read_text(errors='replace').splitlines():
                if 'cyberberry.ssh-agents' in line or line.startswith(('REMOTE_TEST:', 'Search Editor', 'Debug response', 'Error:', 'AssertionError', 'TypeError')):
                    print(line)
