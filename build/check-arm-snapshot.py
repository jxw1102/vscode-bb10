"""Verify the actual embedded ARM math builtins pass doubles via core registers."""
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile
from pathlib import Path
src = Path(sys.argv[1] if len(sys.argv)>1 else '.work/chromium-build/src/out/BB10/gen/v8/embedded.S').read_text()
objdump = Path('../cloud-projects/bb10-toolchain-arm64/out14-mac/bin/arm-unknown-nto-qnx8.0.0eabi-objdump')
exe = None
if len(sys.argv) > 2:
    with ZipFile(sys.argv[2]) as bar:
        exe = bar.read('native/runtime/electron')
for name, nargs in [('MathPow',2), ('MathAtan2',2), ('MathSin',1), ('MathLog',1)]:
    # Ignore the .type and .size declarations, then decode the .octa data.
    chunk = src.split('Builtins_'+name+':',1)[1].split('\nBuiltins_',1)[0]
    code = bytearray()
    for line in chunk.splitlines():
        if line.strip().startswith('.octa '):
            for word in re.findall(r'0x[0-9a-fA-F]+',line):
                code.extend(int(word,16).to_bytes(16,'little'))
    if exe is not None and (not code or code not in exe):
        sys.exit(f'{name} does not match the Electron executable in the BAR')
    with tempfile.NamedTemporaryFile() as f:
        f.write(code)
        f.flush()
        asm = subprocess.check_output([objdump,'-D','-b','binary','-m','arm',f.name],text=True)
    ops = [' '.join(l.split()[2:]) for l in asm.splitlines() if re.match(r'^\s*[a-f0-9]+:', l)]
    expected = ['vmov r0, r1, d0']
    if nargs==2: expected.append('vmov r2, r3, d1')
    expected.append('vmov d0, r0, r1')
    pos = 0
    for op in expected:
        if op not in ops[pos:]:
            sys.exit(f'{name} missing {op}, got {[s for s in ops if s.startswith("vmov")]}')
        pos = ops.index(op,pos)+1
    print(name, 'softfp argument and return transfers verified')
