"""Start the matched server on loopback with isolated state, then stop it."""
from pathlib import Path
import tempfile, subprocess, time, secrets, json, os
app = Path('out/code-oss-1.88.1-bb10-app')
product = json.loads((app / 'product.json').read_text())
server = Path.home() / product['serverDataFolderName'] / 'bin' / product['commit']
exe = server / 'bin' / product['serverApplicationName']
assert subprocess.check_output([exe, '--version'], text=True).splitlines() == ['1.88.1',product['commit'],'arm64']
with tempfile.TemporaryDirectory() as d:
    p = Path(d)
    token = p / 'token'
    token.write_text(secrets.token_hex(32))
    token.chmod(0o600)
    with (p/'log').open('w') as log:
        proc = subprocess.Popen([exe,'--start-server','--host=127.0.0.1','--port=0','--connection-token-file',token,
                                 '--telemetry-level','off','--enable-remote-auto-shutdown','--accept-server-license-terms',
                                 '--server-data-dir',d],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            for _ in range(120):
                output=(p/'log').read_text()
                if 'Extension host agent listening on' in output:
                    print('Code 1.88.1 remote extension host listening on loopback')
                    break
                if proc.poll() is not None: raise RuntimeError(output.replace(token.read_text(),'[redacted]')[:600])
                time.sleep(.15)
            else: raise TimeoutError('Remote host did not start')
        finally:
            if proc.poll() is None: os.killpg(proc.pid,15)
            proc.wait(timeout=10)
