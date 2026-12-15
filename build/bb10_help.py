"""Keep Code 1.88.1 Help available offline on BB10."""
import argparse
import base64
import hashlib
import json
import shutil
from pathlib import Path


def adapt_help(app: Path, build_id: int):
    product_file = app / 'product.json'
    product = json.loads(product_file.read_text())
    if product['version'] != '1.88.1':
        raise ValueError('Expected Code 1.88.1')
    workbench = 'vs/workbench/workbench.desktop.main.js'
    js = app / 'out' / workbench
    data = js.read_bytes()
    # Use the packaged AMD module's local require and FileAccess. It resolves
    # the installed app directory even when the workspace is on an SSH host.
    root = Path(__file__).resolve().parents[1]
    author = (root / 'ports/code-oss-1.88.1/about.js').read_text()
    changes = [
        # The BB10 native message box dismisses modal warnings immediately.
        ('"window.dialogStyle":{type:"string",enum:["native","custom"],default:"native"',
         '"window.dialogStyle":{type:"string",enum:["native","custom"],default:"custom"'),
        ('navigator.userAgent),n=s(!0),r=s(!1),{button:f}=await this.doShow(',
         '(()=>{const versions=Y("vs/base/parts/sandbox/electron-sandbox/globals").process.versions;'
         'return "Chromium "+versions.chrome+"\\nElectron: "+versions.electron+'
         '"\\nNode.js: "+versions.node+"\\nV8: "+versions.v8})()),n=s(!0),r=s(!1),{button:f}=await this.doShow('),
        ('(0,t.localize)(2,null)],n,1);f===0&&this.clipboardService.writeText(r)',
         '(0,t.localize)(2,null)],n,1,void 0,void 0,{bb10Author:true});f===0&&this.clipboardService.writeText(r)'),
        ('k=p?L=>{L.classList.add(...p.classes||[])',
         'k=p?L=>{if(p.bb10Author)(' + author + ')(L,this.instantiationService,Y);L.classList.add(...p.classes||[])'),
        ('if(!await this.nativeHostService.openExternal(ze)){const me=E.URI.parse(ze);',
         'if(!await this.nativeHostService.openExternal(ze)){const me=E.URI.parse(ze);'
         'if(me.scheme==="https"||me.scheme==="http"){'
         'this.notificationService.error("Could not open BlackBerry Browser.");return false}'),
        ('h=T.isWeb?f.serverLicenseUrl:f.licenseUrl;if(h)if(T.language)',
         'h=T.isWeb?f.serverLicenseUrl:f.licenseUrl;'
         'if(f.bb10Build)return l.open(Y("vs/base/common/network").FileAccess.asFileUri("vs/Code-Licenses.txt"),'
         '{editorOptions:{pinned:true}});if(h)if(T.language)'),
        ('else this.useCustomDialog?await this.browserImpl.value.about():await this.nativeImpl.value.about()',
         'else await this.browserImpl.value.about()'),
        ('async about(){const s=l=>(0,t.localize)(0,null,this.productService.version||"Unknown",',
         'async about(){const s=l=>(0,t.localize)(0,null,'
         'this.productService.version+" (BlackBerry 10, build "+this.productService.bb10Build+")",'),
    ]
    for old, new in changes:
        if data.count(new.encode()) == 1:
            continue
        if data.count(old.encode()) != 1:
            raise ValueError('Unexpected Code 1.88.1 Help implementation: ' + old)
        data = data.replace(old.encode(), new.encode())
    # Code 1.88 returns success before Electron delivers the request. Report
    # failure from the native Browser without logging potentially private URLs.
    main = app / 'out/vs/code/electron-main/main.js'
    old = b'async openExternal(_,U){return this.environmentMainService.unsetSnapExportedVariables(),R.shell.openExternal(U),'
    new = (b'async openExternal(_,U){if(/^https?:/i.test(U)){try{await R.shell.openExternal(U);return true}'
           b'catch{return false}}return this.environmentMainService.unsetSnapExportedVariables(),R.shell.openExternal(U),')
    source = main.read_bytes()
    if source.count(new) != 1:
        if source.count(old) != 1:
            raise ValueError('Unexpected Code 1.88.1 external URL handler')
        main.write_bytes(source.replace(old, new))
    shutil.copyfile(root / 'packaging/CyberBerry.png', app / 'out/vs/CyberBerry.png')
    licenses = app / 'out/vs/Code-Licenses.txt'
    licenses.write_text('Code - OSS 1.88.1\n\n' + (app / 'LICENSE.txt').read_text().strip() +
                        '\n\nBlackBerry 10 port\n\n' +
                        (Path(__file__).resolve().parents[1] / 'LICENSE').read_text())
    js.write_bytes(data)
    product['bb10Build'] = build_id
    product['checksums'][workbench] = base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
    product_file.write_text(json.dumps(product, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    parser.add_argument('build_id', type=int)
    args = parser.parse_args()
    adapt_help(args.app, args.build_id)
