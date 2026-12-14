"""Preserve precision wheel input in the Code 1.88.1 desktop workbench."""
import base64
import hashlib
import json
from pathlib import Path


def adapt_wheel(app: Path):
    product_file = app / 'product.json'
    product = json.loads(product_file.read_text())
    assert product['version'] == '1.88.1'
    name = 'vs/workbench/workbench.desktop.main.js'
    js = app / 'out' / name
    source = js.read_bytes()
    # In StandardWheelEvent, Electron can supply deltaX/Y in pixels while
    # wheelDeltaX/Y exist but are zero. Use Code's normal modern wheel branch
    # for that axis only. Preserve the existing conversion of nonzero ticks.
    for axis in ('X', 'Y'):
        old = f'if(typeof d.wheelDelta{axis}<"u")'.encode()
        new = f'if(typeof d.wheelDelta{axis}<"u"&&(d.wheelDelta{axis}||!C.delta{axis}))'.encode()
        if source.count(new) == 1:
            continue
        if source.count(old) != 1 or b'const d=C,i=C,a=C.view?.devicePixelRatio||1;' not in source:
            raise ValueError('Unexpected Code 1.88.1 wheel conversion')
        source = source.replace(old, new)
    js.write_bytes(source)
    product['checksums'][name] = base64.b64encode(hashlib.sha256(source).digest()).decode().rstrip('=')
    product_file.write_text(json.dumps(product, indent=2) + '\n')


if __name__ == '__main__':
    adapt_wheel(Path('out/code-oss-1.88.1-bb10-app'))
