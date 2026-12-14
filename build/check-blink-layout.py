"""Compare the ARMv7 NodeRareData bit fields across both Blink translation units."""
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

root = Path('.work/chromium-build/src/out/BB10')
for obj in ('core/node.o', 'core_hot/element.o', 'core/element_rare_data_vector.o'):
    target = 'obj/third_party/blink/renderer/core/' + obj
    command = subprocess.check_output(['ninja', '-t', 'commands', '-s', target], cwd=root, text=True)
    flags = shlex.split(command)
    # A layout check must never touch Ninja's object or dependency outputs.
    for flag in ('-MF', '-o'):
        index = flags.index(flag)
        del flags[index:index+2]
    flags.remove('-MD')
    flags.remove('-c')
    flags.extend(['-fsyntax-only', '-Xclang', '-fdump-record-layouts'])
    with tempfile.TemporaryFile(mode='w+') as dump:
        subprocess.run(['build/run-builder.sh', 'bash', '-ec', 'cd out/BB10; exec "$@"', 'clang',
                        *flags], stdout=dump, check=True)
        dump.seek(0)
        layout = {}
        for line in dump:
            if line.strip() == '0 | class blink::NodeRareData':
                for field in dump:
                    if '[sizeof=' in field:
                        break
                    match = re.match(r'\s*(\d+:\d+-\d+) \|   uint16_t (\w+)', field)
                    if match:
                        layout[match[2]] = match[1]
                break
        if layout != {'connected_frame_count_': '16:0-9', 'element_flags_': '17:2-7'}:
            raise RuntimeError(f'{target} has incompatible NodeRareData packing: {layout}')
        print(obj,layout,flush=True)
