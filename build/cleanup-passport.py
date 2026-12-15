"""Remove verified Code staging archives after a successful Passport install."""
from pathlib import Path
import subprocess
import sys
import time

script = Path(__file__).with_name('cleanup-passport-bars.sh').read_bytes()
for action in ('--delete', '--list'):
    for attempt in range(3):
        result = subprocess.run([sys.argv[1], '/bin/sh -s -- ' + action],
                                input=script, stdout=subprocess.PIPE)
        if result.returncode != 255:
            break
        time.sleep(5)
    print(result.stdout.decode(), end='', flush=True)
    result.check_returncode()
if b'--list matched 0 Code and Electron installers' not in result.stdout.splitlines():
    sys.exit('Code installer cleanup incomplete')
