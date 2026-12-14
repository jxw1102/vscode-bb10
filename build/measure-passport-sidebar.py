"""Time tap to visible blue activity indicator on the Passport desktop layout."""
import argparse
import io
import statistics
import struct
import subprocess
import time

from PIL import Image


def selected(image):
    if image.size != (720, 720):
        raise ValueError('Expected the 720px Passport capture')
    active = []
    for name, center in [('Explorer', 58), ('Search', 106)]:
        colors = [image.getpixel((0, y)) for y in range(center - 14, center + 15)]
        if sum(b > 150 and b - r > 110 and g > 65 for r, g, b in colors) >= 23:
            active.append(name)
    return active[0] if len(active) == 1 else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pid', type=int, help='Foreground Code OSS PID')
    parser.add_argument('--ssh', default='out/passport-ssh.sh')
    parser.add_argument('--pairs', type=int, default=3)
    args = parser.parse_args()
    guard = (f'grep -q "fullscreen::{args.pid}$" /pps/services/navigator/state '
             f'&& pidin -p {args.pid} -F "%N" | grep -q "/runtime/electron[[:space:]]*$" || exit 17')
    shell = subprocess.Popen([args.ssh, 'cd /var/rootdata/bb10-control || exit 1; '
                              f'while read y; do {guard}; case "$y" in 116|212) ./inject tap 46 "$y" >/dev/null || exit 2;; 0) ;; *) exit 3;; esac; echo 720 | ./stream; done'],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def capture(tap=None):
        shell.stdin.write(f'{tap or 0}\n'.encode())
        shell.stdin.flush()
        if shell.stdout.read(5) != b'B10R\n':
            raise RuntimeError('Check that Code OSS is still in the foreground')
        magic, width, height, size = struct.unpack('>4sIII', shell.stdout.read(16))
        if magic != b'B10J' or (width, height) != (1440, 1440):
            raise ValueError('Unexpected capture format or display dimensions')
        return selected(Image.open(io.BytesIO(shell.stdout.read(size))))

    try:
        current = capture()
        if not current:
            raise RuntimeError('Start in Explorer or Search with no menus or overlays')
        times = []
        for _ in range(2 * args.pairs):
            target, y = ('Search', 212) if current == 'Explorer' else ('Explorer', 116)
            start = time.monotonic()
            result = capture(y)
            while result != target:
                if time.monotonic() - start > 60:
                    raise TimeoutError(target)
                time.sleep(0.12)
                result = capture()
            times.append(time.monotonic() - start)
            print(f'{current} to {target}: {times[-1]:.3f}s', flush=True)
            current = result
            time.sleep(1)
            if capture() != current:
                raise RuntimeError('Sidebar changed unexpectedly')
        print(f'Median including SSH, 120ms touch and capture: {statistics.median(times):.3f}s')
    finally:
        shell.stdin.close()
        shell.wait(timeout=10)


if __name__ == '__main__':
    main()
