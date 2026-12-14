"""Avoid a second gallery query in the renderer for a local Code 1.88.1 VSIX."""
import base64
import hashlib
import json
from pathlib import Path


def adapt_vsix(app: Path):
    product_file = app / 'product.json'
    product = json.loads(product_file.read_text())
    name = 'vs/workbench/workbench.desktop.main.js'
    js = app / 'out' / name
    data = js.read_bytes()
    # InstallVSIXTask already refreshes metadata in the background. Preserve
    # gallery installs, dependency resolution and the control manifest check.
    source = b'he=ae&&u.URI.isUri(ae)?ae:void 0'
    before = b'pe&&pe.local&&!pe.gallery&&pe.local.source!=="resource"&&await this.syncInstalledExtensionWithGallery(pe)'
    after = b'he?.scheme!=="file"&&' + before
    start = data.rfind(b'async onDidInstallExtensions(', 0, data.find(before))
    if (product['version'] != '1.88.1' or data.count(before) != 1 or start < 0
            or source not in data[start:data.index(before)]):
        raise ValueError('Unexpected Code 1.88.1 VSIX install handler')
    if after not in data:
        data = data.replace(before, after)
        js.write_bytes(data)
    product['checksums'][name] = base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
    product_file.write_text(json.dumps(product, indent=2) + '\n')


if __name__ == '__main__':
    adapt_vsix(Path('out/code-oss-1.88.1-bb10-app'))
