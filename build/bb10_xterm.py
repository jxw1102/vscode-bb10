"""Prepare the two bundled Code 1.88.1 xterm palettes for BB10."""
from pathlib import Path


def adapt_xterm(app: Path):
    # The indexed loop in the xterm colour cube produced undefined
    # channels on the Passport. Iterate over each channel directly. Keep
    # byte counts identical so offsets in the ASAR header remain valid.
    archive = app / 'node_modules.asar'
    data = archive.read_bytes()
    for index, rgb in (('s', 'roi'), ('i', 'srn')):
        r, g, b = rgb
        old = (f'for(let {index}=0;{index}<216;{index}++){{const {r}=t[{index}/36%6|0],'
               f'{g}=t[{index}/6%6|0],{b}=t[{index}%6];').encode()
        new = (f'for(let {r} of t)for(let {g} of t)for(let {b} of t){{').encode()
        if len(new) > len(old) or data.count(old) != 1:
            raise ValueError('Unexpected Code 1.88.1 xterm palette')
        data = data.replace(old, new.ljust(len(old)))
    archive.write_bytes(data)
