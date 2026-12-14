"""Exercise the BAR's Unix server launcher twice in a disposable Mac home."""
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import zipfile

root = 'native/runtime/resources/app/'
with zipfile.ZipFile(sys.argv[1] if len(sys.argv) > 1 else 'out/Code.bar') as bar:
    product = json.loads(bar.read(root + 'product.json'))
    script = bar.read(root + 'extensions/jeanp413.open-remote-ssh/lib/scripts/server-setup.sh').decode()
commit = product['commit']
assert re.fullmatch('[a-f0-9]{40}', commit)
assert product['serverDataFolderName'] == '.vscode-server-oss'
relative = Path(product['serverDataFolderName']) / 'bin' / commit
installed = Path.home() / relative
assert json.loads((installed / 'product.json').read_text())['commit'] == commit

with tempfile.TemporaryDirectory(dir='/tmp', prefix='bbssh-server-') as name:
    home = Path(name)
    target = home / relative
    target.parent.mkdir(parents=True)
    subprocess.run(['cp', '-cR', installed, target], check=True)
    assert not target.is_symlink() and target.resolve().is_relative_to(home.resolve())
    data = target.parent.parent
    env = dict(HOME=name, PATH='/usr/bin:/bin:/usr/sbin:/sbin', XDG_RUNTIME_DIR=name)
    groups = []

    def launch():
        fields = dict(SEND_ENV_VAR_LINES='', ENV_VAR_LINES='', DISTRO_VERSION=product['version'],
                      DISTRO_COMMIT=commit, DISTRO_QUALITY=product.get('quality', ''),
                      DISTRO_VSCODIUM_RELEASE='', MODIFY_PRODUCT_JSON='false',
                      SERVER_APP_NAME=product['serverApplicationName'], SERVER_INITIAL_EXTENSIONS='',
                      SERVER_LISTEN_FLAG='--port=0', SERVER_DATA_DIR='$HOME/.vscode-server-oss',
                      SERVER_DATA_DIR_FLAG='', SERVER_PLATFORM='darwin', SERVER_ARCH='arm64',
                      SERVER_VALIDATION_FLAG='', SCRIPT_PREVENT_EXIT='0', LOCAL_SERVER_DOWNLOAD='off',
                      SERVER_DOWNLOAD_URL_TEMPLATE='', SERVER_CONNECTION_TOKEN=secrets.token_hex(32),
                      SCRIPT_ID='bbtest')
        body = re.sub(r'%%([A-Z_]+)%%', lambda match: fields[match[1]], script)
        assert '%%' not in body
        proc = subprocess.Popen(['/bin/bash'], env=env, cwd=home, start_new_session=True,
                                text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        groups.append(proc.pid)
        output, _ = proc.communicate(body, timeout=35)
        assert proc.returncode == 0 and 'exitCode==0==' in output, 'Server setup failed'
        assert 'Server script already installed' in output
        port = int(re.search(r'listeningOn==(\d+)==', output)[1])
        pid = int((data / f'.{commit}.pid').read_text())
        assert os.getpgid(pid) in groups
        print('Code server listening on loopback', port, 'PID', pid)
        return port, pid

    try:
        first = launch()
        assert launch() == first, 'Reconnect started another server'
        print('BAR launcher reused the running server')
    finally:
        for group in groups:
            try:
                os.killpg(group, signal.SIGTERM)
            except ProcessLookupError:
                pass
