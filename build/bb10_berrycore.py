"""Install the optional local BerryCore terminal profile in Code 1.88.1."""
import base64
import hashlib
import json
from pathlib import Path
import shutil

SOURCE = Path(__file__).resolve().parents[1] / 'ports/code-oss-1.88.1'


def stage_berrycore(app: Path):
    assert json.loads((app / 'package.json').read_text())['version'] == '1.88.1'
    dest = app / 'extensions/cyberberry.berrycore'
    shutil.copytree(SOURCE / 'berrycore', dest, dirs_exist_ok=True)
    shutil.copyfile(SOURCE / 'berrycore-profile.json', dest / 'profile.json')

    # Code can cache an empty list before extensions finish registering.
    # Refresh the contribution list before resolving a configured default.
    # The normal lookup still honors user overrides and hidden profiles.
    name = 'vs/workbench/workbench.desktop.main.js'
    js = app / 'out' / name
    before = b'return this.contributedProfiles.find(I=>I.title===v)'
    after = b'if(v&&!this._contributedProfiles.length)await this._updateContributedProfiles();' + before
    data = js.read_bytes()
    if data.count(before) != 1:
        raise ValueError('Unexpected terminal profile lookup')
    picker = b'async _createAndShow(c){const u=await this._terminalProfileService.getPlatformKey()'
    refreshed = picker.replace(b'{const', b'{await this._terminalProfileService._updateContributedProfiles();const')
    updated = data if after in data else data.replace(before, after)
    if refreshed not in updated:
        if updated.count(picker) != 1:
            raise ValueError('Unexpected terminal picker')
        updated = updated.replace(picker, refreshed)
    # Task terminals have an explicit executable, so Code normally skips
    # contributed profiles. Resolve the local default before task env overrides.
    merge = b'return le&&(q.cwd=le),z.env&&(q.env?'
    task_env = (b'if(U===4&&!this._environmentService.remoteAuthority){'
                b'const resolver=this._terminalProfileResolverService;'
                b'if(!resolver._configurationService.getValue("terminal.integrated.automationProfile.linux")&&'
                b'(await resolver._terminalProfileService.getContributedDefaultProfile({}))?.id==="cyberberry.berrycore.shell"){'
                b'const env=await this._terminalService._commandService.executeCommand("_cyberberry.berrycore.taskEnvironment");'
                b'if(env)q.env={...env,...q.env}}}' + merge)
    if task_env not in updated:
        if updated.count(merge) != 1:
            raise ValueError('Unexpected Code 1.88.1 task terminal environment')
        updated = updated.replace(merge, task_env)
    if updated != data:
        data = updated
        js.write_bytes(data)
        path = app / 'product.json'
        product = json.loads(path.read_text())
        product['checksums'][name] = base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
        path.write_text(json.dumps(product, indent=2) + '\n')


if __name__ == '__main__':
    stage_berrycore(Path('out/code-oss-1.88.1-bb10-app'))
