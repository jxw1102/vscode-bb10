"""Verify the standalone BB10 runtime and compare it with Code's embedded engine."""
from pathlib import Path
import hashlib
import tarfile
import zipfile

kit = 'electron-28.2.0-bb10-armv7'
archive = Path('out') / (kit + '.tar.gz')
with tarfile.open(archive, 'r:gz') as package, zipfile.ZipFile('out/Code.bar') as bar:
    files = {}
    for member in package:
        if member.isdir():
            continue
        assert member.isfile() and member.name.startswith(kit + '/')
        name = member.name[len(kit)+1:]
        assert '..' not in Path(name).parts and name not in files
        data = package.extractfile(member).read()
        files[name] = hashlib.sha256(data).digest()
        if name == 'native/launcher':
            assert member.mode & 0o111 and data[:6] == b'\x7fELF\x01\x01'
            assert b'--disable-threaded-compositing' not in data
            assert b'--force-disable-user-env' not in data
            assert b'--in-process-gpu' in data and b'BB10_CODE_TOUCH_SCROLL' not in data
        elif name == 'package-bb10.py':
            compile(data, name, 'exec')
        elif name.startswith('native/runtime/'):
            assert not name.startswith('native/runtime/resources/app')
            assert files[name] == hashlib.sha256(bar.read(name)).digest(), name
            if name == 'native/runtime/electron':
                assert member.mode & 0o111 and data[18:20] == b'\x28\x00'
                assert b'28.2.0' in data
            if data.startswith(b'\x7fELF'):
                assert data[:6] == b'\x7fELF\x01\x01' and data[18:20] == b'\x28\x00'
    assert {'native/launcher','package-bb10.py','README.md'} <= files.keys()
    for path in ('electron','resources.pak','icudtl.dat','resources/default_app.asar','LICENSE',
                 'LICENSES.chromium.html','libstdc++.so.6','libatomic.so.3','libgcc_s.so.1',
                 'libasound.so.2','bin/bb10-file-picker','bin/bb10-flite'):
        assert 'native/runtime/' + path in files, path
    assert files['native/runtime/LICENSE.bb10'] == hashlib.sha256(Path('LICENSE').read_bytes()).digest()
    print('Verified', len(files), 'files. Shared runtime assets and ARM engine match Code.bar')
