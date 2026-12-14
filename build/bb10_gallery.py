"""Let Code 1.88.1 show a gallery README while manifest metadata is pending."""
import base64
import hashlib
import json
from pathlib import Path


# Only the preview editor uses this fallback. Installation and compatibility
# checks still use Code's unmodified gallery and extension management services.
# Reuse the stock translated buttons and avoid replacing an open README when
# the manifest arrives. Packs and explicit deep links need their initial tab.
ORIGINAL = '''const Fe=await this.extensionManifest.get().promise;if(Ae.isCancellationRequested)return;Fe&&(we.manifest=Fe),this.renderNavbar(ge,Fe,we,Ie);'''
PREVIEW = '''
const previewCache = this.extensionManifest;
const previewGallery = Le || ge.gallery;
const previewCurrent = () => !Ae.isCancellationRequested &&
    this.extensionManifest === previewCache &&
    this.input?.extension === ge;
const previewPending = previewCache.get().promise.catch(error => {
    if (Ae.isCancellationRequested) return null;
    if (!previewGallery) throw error;
    console.warn('Gallery preview manifest unavailable', ge.identifier.id, error);
    return null;
});
const previewSimple = previewGallery && !ge.local && !this.options?.tab &&
    !ge.extensionPack.length && !previewGallery.properties.extensionPack?.length;
let previewTimer;
const previewSlow = Symbol();
const Fe = previewSimple ? await Promise.race([
    previewPending, new Promise(resolve => { previewTimer = setTimeout(() => resolve(previewSlow), 800); })
]) : await previewPending;
clearTimeout(previewTimer);
if (!previewCurrent()) return;
if (Fe === previewSlow) {
    this.renderNavbar(ge,null,we,Ie);
    previewPending.then(manifest => {
        if (!manifest || !previewCurrent()) return;
        we.manifest = previewCache.bb10Manifest = manifest;
        we.navbar.push("features",(0,h.localize)(12,null),(0,h.localize)(13,null));
        if (manifest.extensionPack?.length) {
            we.navbar.push("extensionPack",(0,h.localize)(18,null),(0,h.localize)(19,null));
        }
    });
} else {
    if (Fe) we.manifest = previewCache.bb10Manifest = Fe;
    this.renderNavbar(ge,Fe,we,Ie);
}
'''


def adapt_gallery(app: Path):
    product_file = app / 'product.json'
    product = json.loads(product_file.read_text())
    name = 'vs/workbench/workbench.desktop.main.js'
    js = app / 'out' / name
    data = js.read_bytes()
    # openDetails is called after renderNavbar. Read the editor's current
    # manifest so a slow lookup cannot block it again or rethrow a rejection.
    changes = [
        (ORIGINAL, PREVIEW),
        ('const ze=await this.extensionManifest.get().promise;return ze&&ze.extensionPack',
         'const ze=this.extensionManifest.bb10Manifest;return ze&&ze.extensionPack'),
    ]
    if product['version'] != '1.88.1' or b'async openDetails(ge,we,Ie)' not in data:
        raise ValueError('Unexpected Code extension editor')
    for before, after in changes:
        if data.count(after.encode()) == 1:
            continue
        if data.count(before.encode()) != 1:
            raise ValueError('Unexpected gallery preview code: '+before)
        data = data.replace(before.encode(), after.encode())
    js.write_bytes(data)
    product['checksums'][name] = base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
    product_file.write_text(json.dumps(product, indent=2)+'\n')


if __name__ == '__main__':
    adapt_gallery(Path('out/code-oss-1.88.1-bb10-app'))
