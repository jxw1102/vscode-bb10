"""Use the one BB10 application window for Code 1.88.1 workspace changes."""
from pathlib import Path
import base64
import hashlib
import json


def replace_once(data, old, new):
    if data.count(new.encode()) == 1:
        return data
    if data.count(old.encode()) != 1:
        raise ValueError('Unexpected Code 1.88.1 window implementation: ' + old)
    return data.replace(old.encode(), new.encode())


def method(data, start, end, expected, body):
    begin = data.index(start.encode()) + len(start)
    stop = data.index(end.encode(), begin)
    if body.encode() == data[begin:stop]:
        return data
    if expected.encode() not in data[begin:stop]:
        raise ValueError('Unexpected Code 1.88.1 method: ' + start)
    return data[:begin] + body.encode() + data[stop:]


def split_labels(data):
    # Keep command IDs and keybindings stable. Both localized text and the
    # original command titles appear in the English Command Palette.
    for old, new in (('into New Window', 'into New Split'),
                     ('Open Chat in New Window', 'Open Chat in New Split'),
                     ('Open Output in New Window', 'Open Output in New Split'),
                     ('New Empty Editor Window', 'New Empty Editor Group')):
        data = data.replace((old + '"').encode(), (new + '"').encode())
    return data


def adapt_window(app: Path):
    product_file = app / 'product.json'
    product = json.loads(product_file.read_text())
    if product['version'] != '1.88.1':
        raise ValueError('Expected Code 1.88.1')
    main = app / 'out/vs/code/electron-main/main.js'
    data = main.read_bytes()
    # Keep save/backup approval independent of the final renderer teardown.
    finish = (Path(__file__).resolve().parents[1] / 'ports/code-oss-1.88.1/quit-window.js').read_text()
    data = replace_once(data,
        'R.validatedIpcMain.once(o,()=>a()),u.send("vscode:onWillUnload",{replyChannel:o,reason:d})',
        finish + 'finishCodeUnload(R.validatedIpcMain,u,o,d,a)')
    data = replace_once(data, 'u.send("vscode:onBeforeUnload",{okChannel:o,cancelChannel:r,reason:d})',
        'd===2&&console.log("QNX:quit requesting approval"),'
        'u.send("vscode:onBeforeUnload",{okChannel:o,cancelChannel:r,reason:d})')
    # Use Code's own reuse path so a dirty workspace can still veto unloading.
    # openInBrowserWindow also handles cross-authority opens which bypass the
    # preference check and explicitly request a new BrowserWindow.
    data = method(data, 'shouldOpenNewWindow(A){', '}async openExtensionDevelopmentHostWindow(',
                  'openFolderInNewWindow:!!G', 'return {openFolderInNewWindow:false,openFilesInNewWindow:false}')
    data = replace_once(data, '!A.forceNewWindow&&!A.forceNewTabbedWindow&&(G=A.windowToUse||Z,G&&G.focus())',
                        'G=A.windowToUse||Z;if(G)G.focus()')
    # Restore the most recent session only. A CLI folder takes priority over
    # stale workspace records. Do not delete the other workspaces or backups.
    data = method(data, 'getRestoreWindowsSetting(){', '}async resolveOpenable(',
                  'this.lifecycleMainService.wasRestarted',
                  'return this.configurationService.getValue("window")?.restoreWindows==="none"?"none":"one"')
    data = method(data, 'N=N.filter(q=>!le(q))}}}', 'return N}async doExtractPathsFromAPI(',
                  'restoreWindows==="preserve"', '')
    data = replace_once(data,
        ',A.initialStartup?(G.push(...this.workspacesManagementMainService.getUntitledWorkspaces()),'
        're.push(...G),H.push(...this.backupMainService.getEmptyWindowBackups())):H.length=0;',
        ';if(!A.initialStartup)H.length=0;'
        'else if(!re.length&&!Z.length&&!j&&!H.length&&!A.forceEmpty&&!A.remoteAuthority&&'
        'this.getRestoreWindowsSetting()!=="none"){'
        'const backup=this.backupMainService.getEmptyWindowBackups()[0];'
        'if(backup)H.push(backup);else{const untitled=this.workspacesManagementMainService.getUntitledWorkspaces()[0];'
        'if(untitled){G.push(untitled);re.push(untitled)}}}')
    main.write_bytes(data)
    # Code's move/copy-to-window and drag-out actions only consume activeGroup.
    # Give them an editor split without constructing an auxiliary OS window.
    name = 'vs/workbench/workbench.desktop.main.js'
    js = app / 'out' / name
    data = js.read_bytes()
    data = method(data, 'async createAuxiliaryEditorPart(s){', '}registerPart(s){',
                  'createInstance(y.AuxiliaryEditorPart,this)', 'return {activeGroup:this.addGroup(this.activeGroup,3)}')
    data = method(data, 'async restoreState(s){', '}get hasRestorableState(){',
                  's.auxiliary.length', 'await this.mainPart.whenReady')
    # Recent renders a name button and a sibling path. Handle the bubbling
    # click once on the row, including keyboard activation of the button.
    data = replace_once(data,
        'me.addEventListener("click",Ce=>{this.telemetryService.publicLog2("gettingStarted.ActionExecuted",{command:"openRecent"',
        'Pe.style.cursor="pointer",Pe.style.minHeight="32px",Pe.style.lineHeight="32px",'
        'Pe.addEventListener("click",Ce=>{this.telemetryService.publicLog2("gettingStarted.ActionExecuted",{command:"openRecent"')
    data = replace_once(data,
        'this.hostService.openWindow([Fe],{forceNewWindow:Ce.ctrlKey||Ce.metaKey,remoteAuthority:Le.remoteAuthority||null})',
        'this.hostService.openWindow([Fe],{forceReuseWindow:true,remoteAuthority:Le.remoteAuthority||null})')
    data = split_labels(data)
    js.write_bytes(data)
    labels = js.with_suffix('.nls.js')
    labels.write_bytes(split_labels(labels.read_bytes()))
    product['checksums'][name] = base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
    product_file.write_text(json.dumps(product, indent=2) + '\n')


if __name__ == '__main__':
    import sys
    adapt_window(Path(sys.argv[1]))
