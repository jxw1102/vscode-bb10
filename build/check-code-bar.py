"""Check the staged Code 1.88.1 BAR locally before replacing the previous build."""
import argparse
import base64
import hashlib
import json
import re
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_script(name, data):
    # A bad minified replacement can leave all the expected markers intact.
    result = subprocess.run(['node', '--check', '-'], input=data, capture_output=True)
    if result.returncode:
        # Keep the entire minified source line out of the build log.
        lines = result.stderr.decode(errors='replace').splitlines()
        error = next((line[:200] for line in lines if line.startswith('SyntaxError:')), 'Node check failed')
        raise ValueError(f'{name}: {error}')


def verify(bar, version, icon):
    root = 'native/runtime/resources/app/'
    with zipfile.ZipFile(bar) as archive:
        entries = archive.namelist()
        require(len(entries) == len(set(entries)), 'Duplicate BAR entry')
        descriptor = ET.fromstring(archive.read('native/bar-descriptor.xml'))
        for key, expected in {
            'id': 'org.codeoss.bb10.legacy', 'name': 'Code', 'author': 'CyberBerry',
            'versionNumber': '1.88.1', 'buildId': version,
        }.items():
            require(descriptor.findtext('{*}' + key) == expected, 'Unexpected descriptor ' + key)
        if int(version) >= 55:
            description = Path(__file__).resolve().parents[1] / 'packaging/Code-description.txt'
            require(descriptor.findtext('{*}description') == description.read_text().rstrip('\n'),
                    'Unexpected Code description')
        if int(version) >= 46:
            license_file = Path(__file__).resolve().parents[1] / 'LICENSE'
            notice = archive.read('native/runtime/LICENSE.bb10')
            current = license_file.read_bytes()
            if int(version) == 48:
                # The build 48 archive used a different copyright attribution.
                archived = '120cb373c763b960c3f2c9a4b627b1b4f221129c7e1ac9aaf42d6d2f80f9bdbc'
                require(hashlib.sha256(notice).hexdigest() == archived, 'Incorrect archived license')
            else:
                require(notice == current, 'Incorrect BB10 port license')
        if icon:
            require(archive.read('native/icon.png') == icon.read_bytes(), 'Incorrect Code icon')
        launcher = archive.read('native/launcher')
        for switch in (b'--force-disable-user-env', b'BB10_CODE_TOUCH_SCROLL'):
            require(switch in launcher, f'Missing launcher option {switch!r}')
        engine = archive.read('native/runtime/electron')
        for flag in (b'bb10-keyboard-height', b'BB10_PAD_MOUSE', b'BB10_CODE_TOUCH_SCROLL'):
            require(flag in engine, f'Missing BB10 input support {flag!r}')
        product = json.loads(archive.read(root + 'product.json'))
        checksums = product['checksums']
        workbench = 'vs/workbench/workbench.desktop.main.js'
        preload = 'vs/base/parts/sandbox/electron-sandbox/preload.js'
        require({workbench, preload} <= checksums.keys(), 'Missing workbench checksums')
        for name, expected in checksums.items():
            content = archive.read(root + 'out/' + name)
            digest = base64.b64encode(hashlib.sha256(content).digest()).decode().rstrip('=')
            require(digest == expected, 'Checksum mismatch for ' + name)
        js = archive.read(root + 'out/' + workbench)
        if int(version) >= 55:
            main = archive.read(root + 'out/vs/code/electron-main/main.js')
            check_script('electron-main/main.js', main)
            check_script(workbench, js)
            labels = archive.read(root + 'out/vs/workbench/workbench.desktop.main.nls.js')
            check_script('workbench.desktop.main.nls.js', labels)
            require(b'Copy Editor into New Split' in labels, 'Unexpected BB10 split command label')
            require(b'openFolderInNewWindow:false,openFilesInNewWindow:false' in main and
                    b'G=A.windowToUse||Z;if(G)G.focus()' in main and
                    b'restoreWindows==="none"?"none":"one"' in main,
                    'Code should reuse a single BB10 workspace window')
            require(b'return {activeGroup:this.addGroup(this.activeGroup,3)}' in js,
                    'Editor tear-off should use an editor split')
            require(product.get('bb10Build') == int(version), 'About build differs from the BAR')
            require(b'else await this.browserImpl.value.about()' in js and b'BlackBerry 10, build ' in js,
                    'About does not use the BB10 workbench dialog')
            icon_path = Path(__file__).resolve().parents[1] / 'packaging/CyberBerry.png'
            require(archive.read(root + 'out/vs/CyberBerry.png') == icon_path.read_bytes(),
                    'Incorrect CyberBerry author icon')
            require(b'https://www.patreon.com/cw/CyberBerry' in js and b'bb10Author:true' in js,
                    'Missing About author link')
            require(b'sys.browser' in engine and b'bb.action.OPEN' in engine, 'Missing BB10 browser target')
            licenses = archive.read(root + 'out/vs/Code-Licenses.txt').decode().replace('\r\n', '\n')
            require(b'vs/Code-Licenses.txt' in js, 'View License does not open the offline file')
            for source in (root + 'LICENSE.txt', 'native/runtime/LICENSE.bb10'):
                require(archive.read(source).decode().replace('\r\n', '\n').strip() in licenses,
                        'Missing license text from ' + source)
        if int(version) >= 50:
            require(re.search(rb'QNX:[\w$]+\._shellQuotes\.bash\b', js), 'Missing QNX task shell quoting rules')
        if int(version) >= 51:
            command = '_cyberberry.berrycore.taskEnvironment'
            berry = root + 'extensions/cyberberry.berrycore/'
            manifest = json.loads(archive.read(berry+'package.json'))
            require('onCommand:'+command in manifest['activationEvents'] and
                    command.encode() in archive.read(berry+'extension.cjs') and
                    command.encode() in js, 'Incomplete BerryCore task integration')
        for marker in (b'bb10-keybar', b'default:"welcomePage"', b'isQNX?"DejaVu Sans Mono"'):
            require(marker in js, f'Missing workbench setting {marker!r}')
        for name in (preload, 'vs/code/electron-main/main.js'):
            require(b'bb10:wheel' in archive.read(root + 'out/' + name), 'Missing scroll handler in ' + name)
        require(archive.getinfo('native/runtime/bin/curl').file_size > 0, 'Empty curl executable')
        require(b'BEGIN CERTIFICATE' in archive.read('native/runtime/share/git-core/cacert.pem'),
                'Missing CA certificates')
        bad_entry = archive.testzip()
        require(bad_entry is None, f'Invalid BAR entry {bad_entry}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bar', type=Path)
    parser.add_argument('build_id')
    parser.add_argument('--icon', type=Path)
    args = parser.parse_args()
    verify(args.bar, args.build_id, args.icon)
    print(f'Verified Code 1.88.1.{args.build_id} BAR contents')
