"""Mac integration test of the BAR's real resolver with an isolated loopback OpenSSH instance."""
from pathlib import Path
import json, os, pwd, shutil, signal, socket, subprocess as sp, sys, tempfile, time, zipfile

electron = Path('.work/host-electron/Electron.app/Contents/MacOS/Electron').resolve()
user = pwd.getpwuid(os.getuid()).pw_name
assert os.getuid() != 0
with tempfile.TemporaryDirectory(prefix='bb-ssh-', dir=Path.home()) as tmp:
    root = Path(tmp)
    app = root/'app'
    folder = root/'folder'
    home = root/'home'
    test = root/'test'
    for path in (folder, home, test, root/'profile/User'):
        path.mkdir(parents=True)
    sp.run(['cp','-cR','.work/CodeOSS-qnx-app',app],check=True)
    prefix = 'native/runtime/resources/app/'
    extension = 'extensions/jeanp413.open-remote-ssh/'
    with zipfile.ZipFile(sys.argv[1] if len(sys.argv)>1 else 'out/Code.bar') as bar:
        product = json.loads(bar.read(prefix+'product.json'))
        launcher = bar.read('native/launcher')
        switches = ['--force-disable-user-env','--no-sandbox','--in-process-gpu']
        assert b'--disable-threaded-compositing' not in launcher
        for switch in switches:
            assert switch.encode()+b'\0' in launcher, switch
        for member in bar.namelist():
            include = member.startswith((prefix+extension, prefix+'extensions/cyberberry.berrycore/'))
            include |= member in (prefix+'out/vs/workbench/workbench.desktop.main.js', prefix+'product.json')
            if include and not member.endswith('/'):
                dest = app/member[len(prefix):]
                assert dest.resolve().is_relative_to(app.resolve())
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(bar.read(member))
    assert product['version']=='1.88.1'
    relative = Path('.vscode-server-oss/bin')/product['commit']
    assert relative == Path('.vscode-server-oss/bin/e170252f762678dec6ca2cc69aba1570769a5d39')
    server = home/relative
    server.parent.mkdir(parents=True)
    sp.run(['cp','-cR',Path.home()/relative,server],check=True)
    (test/'package.json').write_text(json.dumps(dict(name='bb10-ssh-test',publisher='local',version='0.0.1',
        engines={'vscode':'^1.88.1'},extensionKind=['ui'])))
    shutil.copy('build/check-remote-folder.cjs',test/'check.cjs')
    shutil.copy('build/check-debug-workbench.cjs',test/'debug.cjs')
    (folder/'calculate.js').write_text('''function calculate(input) {
  const subtotal = input * 2;
  const total = subtotal + 2;
  return total;
}
require('fs').writeFileSync('result.json',JSON.stringify({total:calculate(20),server:process.env.BB10_TEST_SERVER,exe:process.execPath,version:process.version}));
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
                profile = root/f'profile-{attempt}'
                shutil.copytree(root/'profile', profile)
                (folder/'result.txt').unlink(missing_ok=True)
                (folder/'result.json').unlink(missing_ok=True)
                editor = sp.Popen([electron,app,*switches,'--user-data-dir='+str(profile),'--extensions-dir='+str(root/'extensions'),
                    '--extensionDevelopmentPath='+str(test),'--extensionTestsPath='+str(test/'check.cjs'),
                    '--skip-welcome','--skip-release-notes','--disable-updates','--disable-workspace-trust',
                    '--disable-telemetry','--remote='+authority,folder],env=env,stdout=output,stderr=sp.STDOUT,start_new_session=True)
                result = editor.wait(timeout=55)
                assert result == 0, f'Code exited with status {result}'
                assert (folder/'example.js').read_text().count('Saved remotely') == attempt
                assert 'M example.js' in (folder/'result.txt').read_text()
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
                editor.wait(timeout=10)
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
                if line.startswith(('REMOTE_TEST:', 'Debug response', 'Error:', 'AssertionError', 'TypeError')):
                    print(line)
