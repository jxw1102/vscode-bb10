"""Bundle Open Remote - SSH offline with Code - OSS 1.88.1."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

VSIX = Path(__file__).resolve().parents[1] / 'ports/code-oss-1.88.1/vendor/open-remote-ssh-0.6.2.vsix'
TARGET_HELPER = VSIX.parent.parent / 'ssh-target.cjs'
DIGEST = '0ef955eb76d553663be16e27a1814fa4eca5f9760cbc7c95874e485c7f336248'
ID = 'jeanp413.open-remote-ssh'
COMMIT = 'e170252f762678dec6ca2cc69aba1570769a5d39'


AGENT_FILES = ('agent-host.cjs', 'agent-channel.cjs')

def adapted_file(name: str, data: bytes, agents=True) -> bytes:
    # BB10 has one Navigator app card. Preserve command IDs for callers but
    # show only one connection action and always reuse the active workbench.
    if name == 'extension/package.json':
        manifest = json.loads(data)
        if agents:
            assert manifest.pop("api") == "none"
        menus = manifest['contributes']['menus']
        add = 'openremotessh.explorer.add'
        for command in manifest['contributes']['commands']:
            if command['command'] == add:
                command.update(title='Add New SSH Host...', category='Remote-SSH')
        manifest['activationEvents'].append('onCommand:' + add)
        menus['commandPalette'] = [i for i in menus['commandPalette'] if i['command'] != add]
        # Code 1.88.1 filters invalid remote indicator groups. Place Add just
        # after Connect in each of the extension's three connection states.
        indicator = menus['statusBar/remoteIndicator']
        for item in list(indicator):
            if item['command'] == 'openremotessh.openEmptyWindow':
                group, order = item['group'].rsplit('@', 1)
                indicator.append(dict(item, command=add, group=f'{group}@{int(order) + 1}'))
        hidden = 'openremotessh.openEmptyWindowInCurrentWindow'
        menus['statusBar/remoteIndicator'] = [
            i for i in menus['statusBar/remoteIndicator'] if i['command'] != hidden]
        menus['commandPalette'].append({'command': hidden, 'when': 'false'})
        menus['view/item/context'] = [
            i for i in menus['view/item/context'] if not i['command'].endswith('InNewWindow')]
        return json.dumps(manifest, indent=2).encode()
    if name == 'extension/lib/scripts/server-setup.sh':
        # SSH commands normally have no controlling TTY. Darwin ps without
        # -p can omit the existing server or truncate its full script path.
        old = b'ps -o pid,args | grep $SERVER_PID | grep $SERVER_SCRIPT'
        new = (b'if [[ $SERVER_PID =~ ^[1-9][0-9]*$ ]]; then '
               b'ps -ww -p "$SERVER_PID" -o args= 2>/dev/null | grep -F -- "$SERVER_SCRIPT"; fi')
        if data.count(old) != 1:
            raise ValueError('Unexpected server process check')
        data = data.replace(old, new)
    if name == 'extension/lib/extension.js':
        for old, new in [(b'reuseWindow:t})', b'reuseWindow:!0})'),
                         (b'{forceNewWindow:!r}', b'{forceReuseWindow:!0}')]:
            if data.count(old) != 1:
                raise ValueError('Unexpected SSH window command')
            data = data.replace(old, new)
        if agents:
            for old, new in [
                (b'async()=>{const e=await b.default.loadFromFS();try{return await this.connect(s,e)}',
                 b'async()=>{const cfg=await b.default.loadFromFS();try{const resolved=await this.connect(s,cfg);this.agentAuthority=e;return resolved}'),
                (b'openremotessh.showLog",()=>n.show()))},t.deactivate',
                 b'openremotessh.showLog",()=>n.show()));return require("./agent-channel.cjs")(a,i)},t.deactivate')]:
                if data.count(old) != 1:
                    raise ValueError('Unexpected SSH resolver activation')
                data = data.replace(old,new)
        start = data.index(b't.addNewHost=async function()')
        end = data.index(b';const c=o(r(1398))', start)
        data = (data[:start] +
                b't.addNewHost=async function(){return require("./ssh-target.cjs").addHost(c,(0,u.getSSHConfigPath)(),u.default)},'
                b't.openSSHConfigFile=async function(){const e=(0,u.getSSHConfigPath)();await require("./ssh-target.cjs").ensureConfig(e);'
                b'return c.commands.executeCommand("vscode.open",c.Uri.file(e))}' + data[end:])
    return data


def stage_remote_ssh(app: Path):
    product = json.loads((app / 'product.json').read_text())
    if product.get('version') != '1.88.1' or product.get('commit') != COMMIT:
        raise ValueError('Remote server must match the Code 1.88.1 client')
    if hashlib.sha256(VSIX.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected Open Remote SSH archive')
    with ZipFile(VSIX) as vsix:
        manifest = json.loads(vsix.read('extension/package.json'))
        assert manifest['publisher'] + '.' + manifest['name'] == ID
        assert manifest['version'] == '0.6.2'
        assert set(manifest['enabledApiProposals']) == {'resolvers', 'contribViewsRemote'}
        # Built-ins receive their declared proposals without a global API flag.
        # Keep host verification and server version validation at upstream defaults.
        dest = app / 'extensions' / ID
        for member in vsix.namelist():
            if not member.startswith('extension/') or member.endswith('/'):
                continue
            target = dest / member[len('extension/'):]
            if not target.resolve().is_relative_to(dest.resolve()):
                raise ValueError(member)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(adapted_file(member, vsix.read(member)))
        for name in AGENT_FILES:
            (dest/'lib'/name).write_bytes((TARGET_HELPER.parent/name).read_bytes())
        (dest / "lib/ssh-target.cjs").write_bytes(TARGET_HELPER.read_bytes())


if __name__ == '__main__':
    import sys
    stage_remote_ssh(Path(sys.argv[1] if len(sys.argv)>1 else 'out/code-oss-1.88.1-bb10-app'))
