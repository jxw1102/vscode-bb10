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
        if int(version) >= 76:
            images = [item.text for item in descriptor.findall('{*}splashScreens/{*}image')]
            require(sorted(images) == ['splash-1440x1440.png', 'splash-720x720.png'],
                    'Unexpected Code splash screens')
            manifest = archive.read('META-INF/MANIFEST.MF').decode().splitlines()
            splash = next(line for line in manifest if line.startswith('Entry-Point-Splash-Screen:'))
            for size in (720, 1440):
                name = f'splash-{size}x{size}.png'
                require(f'{{{size}x{size}}}native/{name}' in splash, 'Unregistered ' + name)
                png = archive.read('native/' + name)
                require(png.startswith(b'\x89PNG\r\n\x1a\n') and
                        png[16:24] == size.to_bytes(4, 'big') * 2, 'Invalid ' + name)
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
        if int(version) >= 60:
            require(b'BB10_CODE_RUNTIME' in engine and b'BB10_CODE_RUNTIME' in launcher,
                    'Missing Code keyboard viewport handling')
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
        if int(version) >= 67:
            strip = archive.read(root + 'out/' + preload)
            main = archive.read(root + 'out/vs/code/electron-main/main.js')
            require(b'BB10_PAD_HOLD' in engine and b'BB10_PAD_HOLD' in main and
                    b"send('PadHold'" in strip and b"'F5'" not in strip, 'Missing hold button')
            for event in (b'bb10-menu-open', b'bb10-menu-close'):
                require(event in js and event in strip, 'Missing menu inset event')
        if int(version) >= 81:
            require(b'BB10_CODE_NATIVE_PANEL' in launcher and b'BB10_CODE_PANEL_2X' in engine
                    and b'QNX:Code panel render' in engine, 'Missing Passport native rendering')
        if int(version) >= 80:
            require(b'Me||(Me=15),new te(fe,Me,_e,' in js and b'Fe=Pe(15,[Te],t.localize(13,null))' in js
                    and b'Me=Oe?15:20' not in js, 'Blocking SSH reconnect dialog')
            require(b'__bb10TestConnections' not in js, 'Unexpected test hooks')
        if int(version) >= 75:
            require(b'b.EventType.RESIZE,event=>{event.isTrusted&&this.menubar&&' in js,
                    'Keyboard resize would dismiss the title menu')
            require(b'QNX:activation ack' in engine, 'Missing activation acknowledgement')
        if int(version) >= 74:
            for action in (b'startVoiceChat', b'installVoiceChat'):
                start = js.index(b'workbench.action.chat.' + action + b'"')
                require(js[start:js.index(b'})}async run(', start)].endswith(b'menu:[]'),
                        'Unexpected voice chat button')
        if int(version) >= 70:
            require(b'recoverQnxFrame' in engine and b'QNX:sink lost' in engine and
                    b't.recoverQnxFrame' in strip, 'Missing compositor recovery')
        if int(version) >= 69:
            require(b'BB10_CODE_INPUT_HEALTH' in launcher and b'QNX:IPC stalled read' in engine
                    and b'QNX:input presses=' in engine, 'Missing native input health support')
            require(b'bb10:paint' in strip and b'bb10:paint' in main, 'Missing frame reporting')
        if int(version) >= 65:
            for flag in (b'--disable-gpu', b'--disable-gpu-compositing',
                         b'--disable-accelerated-2d-canvas'):
                require(flag + b'\0' in launcher, 'Missing software rendering flag ' + str(flag))
        if int(version) >= 63:
            from bb10_performance import PORT
            for flag in (b'--num-raster-threads=2', b'--enable-features=NonBlockingCommit'):
                require(flag + b'\0' in launcher, 'Missing launcher flag ' + str(flag))
            require(b'QNX:worker mask=' in engine, 'Missing thread-pool affinity')
            require((PORT/'file-batch.js').read_bytes() in js, 'Missing watcher batching')
            require(b'me.agent?.id!=="cyberberry.agent"' in js, 'Missing full Chat response rendering')
            git = archive.read(root+'extensions/git/dist/main.js')
            require(git.startswith((PORT/'git-queue.js').read_bytes()) and git.count(b'await bb10GitSlot()')==5,
                    'Git concurrency queue missing or incomplete')
            check_script('git/dist/main.js',git)
        if int(version) >= 58:
            agent = root + 'extensions/cyberberry.ssh-agents/'
            members = ['package.json', 'extension.cjs', 'LICENSE.txt']
            if int(version) >= 61:
                members.append('chat.cjs')
                check_script('ssh-agents/chat.cjs',archive.read(agent+'chat.cjs'))
            if int(version) >= 73:
                members.append('project.cjs')
                check_script('ssh-agents/project.cjs',archive.read(agent+'project.cjs'))
            for member in members:
                source = Path(__file__).resolve().parents[1] / 'ports/code-oss-1.88.1/ssh-agents' / member
                require(archive.read(agent + member) == source.read_bytes(), 'Incorrect agent file ' + member)
            check_script('ssh-agents/extension.cjs', archive.read(agent + 'extension.cjs'))
        if int(version) >= 57:
            from bb10_preview import PRE, digest
            preview = archive.read(root + str(PRE)).decode()
            require(digest(preview) in preview and 'const retryWorkerVersion =' in preview and
                    'const finishPlaceholder =' in preview, 'Missing preview recovery or stale script digest')
            require(b'"window.dialogStyle":{type:"string",enum:["native","custom"],default:"custom"' in js,
                    'Host verification needs in-editor dialogs')
        if int(version) >= 55:
            if int(version) >= 59:
                require(b'BB10 GPU flush delayed, waiting for ordered reply' in engine and
                        b'BB10 GPU flush timed out, closing stalled channel' not in engine,
                        'Expected GPU fence recovery without forced channel closure')
            else:
                require(b'BB10 GPU flush timed out' in engine, 'Missing bounded GPU flush recovery')
            require(b'--disable-features=CanvasFreeMemoryWhenHidden\0' in launcher,
                    'Missing BB10 hidden canvas workaround')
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
