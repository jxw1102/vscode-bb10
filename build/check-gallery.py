"""Run packaged Code against a disposable loopback gallery on macOS."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import base64
import hashlib
import io
import zipfile
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

from host_code188 import electron, extract_app


manifest = dict(name='slow', publisher='bbreadme', version='1.0.0', displayName='BBReadme slow',
                engines=dict(vscode='^1.88.0'), main='./extension.js',
                capabilities=dict(untrustedWorkspaces=dict(supported=True)),
                contributes=dict(commands=[dict(command='bbreadme.check', title='Check Gallery Install')]))
payload = io.BytesIO()
with zipfile.ZipFile(payload, 'w', zipfile.ZIP_DEFLATED) as vsix:
    vsix.writestr('extension/package.json', json.dumps(manifest))
    vsix.writestr('extension/README.md', '# Offline copy')
    vsix.writestr('extension/extension.js', '''
const vscode = require('vscode');
exports.activate = context => context.subscriptions.push(
    vscode.commands.registerCommand('bbreadme.check', () => vscode.window.showInformationMessage('Gallery command executed')));
''')


class Gallery(BaseHTTPRequestHandler):
    def reply(self, body, status=200, mime='application/json'):
        data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(status)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', self.headers.get('Access-Control-Request-Headers', '*'))
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.reply('')

    def do_POST(self):
        query = self.rfile.read(int(self.headers['Content-Length']))
        results = []
        if self.path.endswith('/extensionquery') and b'bbreadme' in query.lower():
            for i, name in enumerate(('healthy', 'broken', 'slow'), 1):
                url = base + '/' + name
                version = dict(version='1.0.0', assetUri=url, fallbackAssetUri=url+'/fallback',
                               lastUpdated='2024-01-02T00:00:00Z',
                               files=[dict(assetType='Microsoft.VisualStudio.' + kind)
                                      for kind in ('Code.Manifest', 'Services.Content.Details', 'Services.VSIXPackage')],
                               properties=[dict(key='Microsoft.VisualStudio.Code.Engine', value='^1.88.0')])
                results.append(dict(extensionId=f'00000000-0000-4000-8000-{i:012}', extensionName=name,
                                    displayName='BBReadme '+name, flags='public', versions=[version],
                                    publisher=dict(displayName='BBReadme', publisherName='bbreadme',publisherId='1'),
                                    statistics=[], tags=[], categories=[], releaseDate=version['lastUpdated'],
                                    lastUpdated=version['lastUpdated'], publishedDate=version['lastUpdated']))
        counts = dict(metadataType='ResultCount', metadataItems=[dict(name='TotalCount', count=len(results))])
        self.reply(dict(results=[dict(extensions=results, resultMetadata=[counts])]))

    def do_GET(self):
        name = self.path.split('/')[1]
        if self.path == '/release':
            released.set()
            self.reply('ok',mime='text/plain')
        elif self.path.split('?')[0] == '/slow/fallback/Microsoft.VisualStudio.Services.VSIXPackage':
            downloaded.set()
            self.reply(payload.getvalue(), mime='application/octet-stream')
        elif self.path.endswith('Code.Manifest'):
            if name == 'slow':
                # Release metadata only after the actual README has rendered.
                if not released.wait(12):
                    self.reply('',504)
                    return
                self.reply(manifest)
            elif name == 'broken':
                self.reply('Service unavailable', 503, 'text/plain')
            else:
                self.reply(dict(name=name, publisher='bbreadme', version='1.0.0', engines=dict(vscode='^1.88.0')))
        elif self.path.endswith('Services.Content.Details'):
            self.reply('# Document for '+name, mime='text/plain')
        else:
            self.reply('', 404)


with tempfile.TemporaryDirectory(dir='/tmp',prefix='bb-gallery-') as tmp, ThreadingHTTPServer(('127.0.0.1',0), Gallery) as server:
    downloaded = threading.Event()
    released = threading.Event()
    base = 'http://127.0.0.1:'+str(server.server_port)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root = Path(tmp)
    app = root/'app'
    switches = extract_app(sys.argv[1] if len(sys.argv)>1 else 'out/Code.bar', app)
    original_product = (app/'product.json').read_bytes()
    product = json.loads(original_product)
    assert product['extensionsGallery']['serviceUrl']=='https://open-vsx.org/vscode/gallery'
    # Allow exactly this loopback origin in the disposable desktop fixture.
    name = 'vs/code/electron-sandbox/workbench/workbench.html'
    html = app/'out'/name
    original_html = html.read_bytes()
    data = original_html.replace(b'connect-src',b'connect-src '+base.encode(),1)
    html.write_bytes(data)
    product['checksums'][name] = base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
    product['extensionsGallery'] = dict(serviceUrl=base, itemUrl=base+'/item')
    (app/'product.json').write_text(json.dumps(product))
    package = json.loads((app/'package.json').read_text())
    package['main'] = './gallery.cjs'
    (app/'package.json').write_text(json.dumps(package))
    shutil.copy('build/check-gallery.cjs', app/'gallery.cjs')
    (root/'home').mkdir()
    env = {k:v for k,v in os.environ.items() if k in ('PATH','USER','LANG','TMPDIR','LOGNAME')}
    env['BB_GALLERY'] = base
    env['HOME'] = str(root/'home')
    for phase in ('install', 'offline'):
        env['BB_PHASE'] = phase
        rules = '(version 1)(allow default)(deny network-outbound (remote ip "*:*"))'
        if phase == 'install':
            rules += '(allow network-outbound (remote tcp "localhost:*"))'
        else:
            assert downloaded.is_set()
            server.shutdown()
            html.write_bytes(original_html)
            (app/'product.json').write_bytes(original_product)
        result = subprocess.run(['sandbox-exec','-p',rules,electron,app,*switches,
            '--user-data-dir='+str(root/'profile'),'--extensions-dir='+str(root/'extensions'),
            '--skip-welcome','--skip-release-notes','--disable-updates','--disable-telemetry'],
            env=env,timeout=60,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
        print(result.stdout,flush=True)
        result.check_returncode()
        assert (root/(phase+'-passed')).read_text()=='ok'
        assert 'onDidChangeRunningExtensions' not in result.stdout, 'Unexpected lookup for running extension'
