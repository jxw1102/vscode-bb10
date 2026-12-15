from bb10_remote_ssh import COMMIT, ID, VSIX, DIGEST, adapted_file, TARGET_HELPER, AGENT_FILES
import json, hashlib, zipfile, sys

assert hashlib.sha256(VSIX.read_bytes()).hexdigest() == DIGEST
root = 'native/runtime/resources/app/'
with zipfile.ZipFile(sys.argv[1]) as bar, zipfile.ZipFile(VSIX) as ext:
    product = json.loads(bar.read(root+'product.json'))
    assert product['commit'] == COMMIT and product['version'] == '1.88.1'
    assert product['serverApplicationName'] == 'code-server-oss'
    assert product['serverDataFolderName'] == '.vscode-server-oss'
    agents = product.get('bb10Build',0) >= 61
    if agents:
        for helper in AGENT_FILES:
            assert bar.read(root+'extensions/'+ID+'/lib/'+helper)==(TARGET_HELPER.parent/helper).read_bytes()
    for name in ext.namelist():
        if name.startswith('extension/') and not name.endswith('/'):
            assert adapted_file(name, ext.read(name), agents) == bar.read(root+'extensions/'+ID+'/'+name.split('/',1)[1]), name
    p = json.loads(bar.read(root+'extensions/'+ID+'/package.json'))
    menu = p['contributes']['menus']
    assert not any(i['command'].endswith('InNewWindow') for i in menu['view/item/context'])
    assert all(i['command'] != 'openremotessh.openEmptyWindowInCurrentWindow' for i in menu['statusBar/remoteIndicator'])
    add = 'openremotessh.explorer.add'
    entries = [i for i in menu['statusBar/remoteIndicator'] if i['command'] == add]
    assert {i['group'] for i in entries} == {'remote_20_ssh_1general@2', 'remote_20_ssh_3local@2', 'remote_20_ssh_3local@6'}
    assert any(i['when'] == '!remoteName && !virtualWorkspace' for i in entries)
    assert 'onCommand:' + add in p['activationEvents']
    assert not any(i['command'] == add and i.get('when') == 'false' for i in menu['commandPalette'])
    js = bar.read(root+'extensions/'+ID+'/lib/extension.js')
    assert bar.read(root+'extensions/'+ID+'/lib/ssh-target.cjs') == TARGET_HELPER.read_bytes()
    assert b'reuseWindow:!0' in js and b'forceReuseWindow:!0' in js
    desktop = bar.read(root+'out/vs/workbench/workbench.desktop.main.js')
    assert b's.isQNX||(0,T.registerAction2)(F)' in desktop
    assert b'i.isQNX||(0,A.hasNativeTitlebar)(this.configurationService,this.titleBarStyle)' in desktop
    assert 'onResolveRemoteAuthority:ssh-remote' in p['activationEvents']
    assert 'openremotessh.openEmptyWindowInCurrentWindow' in [item['command'] for item in p['contributes']['commands']]
    cfg = p['contributes']['configuration']['properties']
    assert cfg['remote.SSH.serverValidation']['default'] == 'strict'
    assert cfg['remote.SSH.connectionBackend']['default'] == 'ssh2'
    print('Verified Open Remote SSH',p['version'],'and matching server metadata')
