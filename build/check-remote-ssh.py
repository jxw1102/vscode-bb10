"""Mac integration test of the BAR's real resolver with an isolated loopback OpenSSH instance."""
from pathlib import Path
import argparse, json, os, pwd, shutil, signal, socket, subprocess as sp, tempfile, time

from host_code188 import electron, extract_app, write_task_fixture, setup_debug_project

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('bar', nargs='?', default='out/Code.bar')
parser.add_argument('--stage-build', type=int, help='Test pending browser changes with an earlier archive')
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
        adapt_window(app)
        adapt_help(app, args.stage_build)
    product = json.loads((app/'product.json').read_text())
    extension = 'extensions/jeanp413.open-remote-ssh/'
    assert product['version']=='1.88.1'
    relative = Path('.vscode-server-oss/bin')/product['commit']
    assert relative == Path('.vscode-server-oss/bin/e170252f762678dec6ca2cc69aba1570769a5d39')
    server = home/relative
    server.parent.mkdir(parents=True)
    sp.run(['cp','-cR',Path.home()/relative,server],check=True)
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
if(process.env.BB10_TEST_ATTEMPT==='2') app.once('browser-window-created',(_,win)=>{
  (async()=>{
    console.log('REMOTE_TEST: waiting for remote command');
    const state=()=>win.webContents.executeJavaScript('document.visibilityState');
    await until(()=>fs.existsSync(folder+'ready-to-hide'),'remote terminal');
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
      await require('./check.cjs').run();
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
    for args in [['init','-q'],['add','example.js'],['-c','user.name=Test','-c','user.email=test@localhost',
        '-c','commit.gpgsign=false','commit','-qm','Initial']]:
        sp.run(['git',*args],check=True,cwd=folder)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    for name in ['host','client']:
        sp.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',root/name],check=True)
    (root/'known_hosts').write_text(f'[127.0.0.1]:{port} '+(root/'host.pub').read_text())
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
        'remote.SSH.verifyUnknownHosts':'reject'}))
    env = {k:v for k,v in os.environ.items() if k in ('PATH','USER','LANG','TMPDIR','LOGNAME')}
    authority = 'ssh-remote+'+json.dumps({'hostName':alias},separators=(',',':')).encode().hex()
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
                assert result == 0, f'Code exited with status {result}'
                assert report.is_file(), 'Code quit before the test extension ran'
                assert report.read_text()=='passed', report.read_text()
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
                if line.startswith(('REMOTE_TEST:', 'Search Editor', 'Debug response', 'Error:', 'AssertionError', 'TypeError')):
                    print(line)
