"""Close the gap between a workspace edit and Code 1.88.1's delayed file tracker."""
import base64
import hashlib
import json
from pathlib import Path


def adapt_save_all(app: Path):
    product_file = app / 'product.json'
    product = json.loads(product_file.read_text())
    assert product['version'] == '1.88.1'
    name = 'vs/workbench/workbench.desktop.main.js'
    js = app / 'out' / name
    data = js.read_bytes()
    # TextFileEditorTracker normally waits 800 ms to open new dirty files.
    # Ask the same tracker to open pending file-backed models before Save All
    # enumerates tabs. Keep ordinary single-file saves and untitled tabs alone.
    changes = [
        ('this.ensureDirtyFilesAreOpenedWorker=this._register(new w.RunOnceWorker(',
         'this.editorService.bb10PendingFiles=async()=>{'
         'const pending=this.textFileService.files.models.filter(model=>'
         'model.isDirty()&&!model.hasState(2)&&!this.workingCopyEditorService.findEditor(model));'
         'if(pending.length)await this.ensureDirtyTextFilesAreOpened(pending.map(model=>model.resource),true);'
         'return pending},'
         'this.ensureDirtyFilesAreOpenedWorker=this._register(new w.RunOnceWorker('),
        ('ensureDirtyTextFilesAreOpened(g){this.doEnsureDirtyTextFilesAreOpened(',
         'ensureDirtyTextFilesAreOpened(g,explicit=false){return this.doEnsureDirtyTextFilesAreOpened('),
        ('o.scheme!==m.Schemas.untitled&&!s?.hasState(5)&&this.filesConfigurationService.hasShortAutoSaveDelay(o)',
         '!explicit&&o.scheme!==m.Schemas.untitled&&!s?.hasState(5)&&this.filesConfigurationService.hasShortAutoSaveDelay(o)'),
        ('doEnsureDirtyTextFilesAreOpened(g){g.length&&this.editorService.openEditors(',
         'doEnsureDirtyTextFilesAreOpened(g){return g.length&&this.editorService.openEditors('),
        ('saveAll(P){return this.save(this.getAllModifiedEditors(P),P)}',
         'async saveAll(P){const pending=await this.bb10PendingFiles?.();'
         'const result=await this.save(this.getAllModifiedEditors(P),P);'
         'return pending?.some(model=>!model.isDisposed()&&model.isDirty())?{...result,success:false}:result}'),
    ]
    for old, new in changes:
        if data.count(new.encode()) == 1:
            continue
        if data.count(old.encode()) != 1:
            raise ValueError('Unexpected Code 1.88.1 Save All implementation: '+old)
        data = data.replace(old.encode(), new.encode())
    js.write_bytes(data)
    product['checksums'][name] = base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
    product_file.write_text(json.dumps(product, indent=2) + '\n')


if __name__ == '__main__':
    adapt_save_all(Path('out/code-oss-1.88.1-bb10-app'))
