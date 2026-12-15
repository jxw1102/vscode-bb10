"""Adapt the pinned Code 1.88.1 client and its matching Git extension."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import tempfile

from bb10_window import replace_once
from bb10_controls import adapt_controls

PORT = Path(__file__).resolve().parents[1] / 'ports/code-oss-1.88.1'
GIT_HASH = 'be056c5c5e3bcf6640b9eb50999996005db47c8d340add5d0ef5ea1471bf7d5f'


def git_bundle(original):
    if hashlib.sha256(original).hexdigest() != GIT_HASH:
        raise ValueError('Expected the original Code OSS 1.88.1 Git extension')
    js = original.decode()
    # Gate individual child processes, not commands like stage() which run
    # several Git subprocesses in sequence and would deadlock nested queues.
    calls = [
        ('this.spawn(e,t)', 't'),
        ('this.stream(i,{env:{GIT_OPTIONAL_LOCKS:"0"}})', 'e'),
        ('this.stream(["show","--textconv",e])', None),
        ('this.stream(["hash-object","--stdin","-w","--path",E(e)],{stdio:[null,null,null]})', None),
    ]
    for call, options in calls:
        if js.count(call) != (2 if 'textconv' in call else 1):
            raise ValueError('Unexpected Git spawn site: ' + call)
        check = ('if(' + options + '?.cancellationToken?.isCancellationRequested)'
                 'throw new p.CancellationError;') if options else ''
        js = js.replace(call, '(await bb10GitSlot())(()=>{' + check + 'return ' + call + '})')
    return (PORT/'git-queue.js').read_bytes() + js.encode()


def adapt_git(app):
    path = app/'extensions/git/dist/main.js'
    original = path.read_bytes()
    if original.startswith((PORT/'git-queue.js').read_bytes()):
        return
    data = git_bundle(original)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    staged = Path(tmp.name)
    staged.chmod(path.stat().st_mode & 0o777)
    staged.replace(path)


def adapt_client(app):
    adapt_git(app)
    path = app/'out/vs/workbench/workbench.desktop.main.js'
    data = path.read_bytes()
    start = 'registerFileChangeListeners(){this._register(this.channel.listen("fileChange",'
    data = replace_once(data, start, start.replace('(){', '(){\n' + (PORT/'file-batch.js').read_text()))
    data = replace_once(data, 'this._onDidChange.fire((0,y.reviveFileChanges)(i))',
                        'deliver((0,y.reviveFileChanges)(i))')
    # In 1.88.1 reconnect progress defaults to a blocking dialog (20)
    # unless Quick Input is open. Keep the same actions in a notification
    # (15), including when retries are exhausted. Never auto-reload a draft.
    data = replace_once(data, 'Me||(Me=Oe?15:20),new te(fe,Me,_e,',
                        'Me||(Me=15),new te(fe,Me,_e,')
    data = replace_once(data,
        'be.confirm({type:v.default.Error,message:t.localize(13,null),primaryButton:t.localize(14,null)})'
        '.then(Re=>{Re.confirmed&&Se.executeCommand(p.ReloadWindowAction.ID)})',
        'Fe=Pe(15,[Te],t.localize(13,null))')
    # The built-in disconnect action must not ask the stalled extension
    # host to activate before it can return to a local window.
    data = replace_once(data,
        'E.CommandsRegistry.getCommand(m)?this._extensionService.activationEventIsDone(i)?',
        'E.CommandsRegistry.getCommand(m)?((m==="workbench.action.remote.close"||m==="workbench.action.remote.showMenu")'
        '&&this._extensionService._environmentService?.remoteAuthority?.startsWith("ssh-remote+"))'
        '||this._extensionService.activationEventIsDone(i)?')
    # Only already-registered UI actions can use the immediate dispatch
    # path. Keep activation and the normal wait for remote/extension commands.
    data = replace_once(data, 'this._extensionHostIsReady?(await this._extensionService.activateByEvent(i),',
        'this._extensionHostIsReady&&!(this._extensionService._environmentService?.remoteAuthority?.startsWith("ssh-remote+")'
        '&&/^(?:type|default:type|paste|cut|undo|redo|selectAll|deleteLeft|deleteRight|cursor(?:Left|Right|Up|Down|Home|End|PageUp|PageDown)(?:Select)?|scroll(?:Up|Down|Left|Right|PageUp|PageDown)|workbench\\.action\\.(?:showCommands|quickOpen|toggleSidebarVisibility|togglePanel|focusActiveEditorGroup))$/.test(m))'
        '?(await this._extensionService.activateByEvent(i),')
    # SSH providers already deliver complete Markdown answers. Use the
    # built-in full renderer instead of re-parsing each answer every 50ms.
    data = replace_once(data, '&&(!me.isComplete||me.renderData)&&me.response.value.length)',
                        '&&me.agent?.id!=="cyberberry.agent"&&(!me.isComplete||me.renderData)&&me.response.value.length)')
    # Both the installed-provider action and the extension installer
    # contribute a microphone to Chat. Keep the commands and Send intact.
    for action in ('startVoiceChat', 'installVoiceChat'):
        start = data.index(('workbench.action.chat.' + action + '"').encode())
        end = data.index(b'})}async run(', start)
        begin = data.index(b'menu:[', start, end)
        menu = data[begin:end]
        if menu == b'menu:[]':
            continue
        if b'MenuId.ChatExecute' not in menu or b'terminalChatInput' not in menu:
            raise ValueError('Unexpected voice toolbar for ' + action)
        data = data[:begin] + b'menu:[]' + data[end:]
    # The title menu has its own resize listener. Moving focus to it
    # dismisses the soft keyboard, which produces a synthetic resize from
    # the control strip. Only a native window resize should blur the menu.
    data = replace_once(data, 'O.mainWindow,b.EventType.RESIZE,()=>{this.menubar&&',
                        'O.mainWindow,b.EventType.RESIZE,event=>{event.isTrusted&&this.menubar&&')
    # HTML context menus normally close on every layout, including keyboard
    # changes. Preserve their anchor on resize and signal the isolated preload.
    data = replace_once(data, 'canRelayout:!1,anchorAlignment:S.anchorAlignment',
                        'canRelayout:!0,anchorAlignment:S.anchorAlignment')
    data = replace_once(data, 'render:a=>{this.lastContainer=a;const c=S.getMenuClassName?',
                        'render:a=>{window.dispatchEvent(new Event("bb10-menu-open"));'
                        'this.lastContainer=a;const c=S.getMenuClassName?')
    data = replace_once(data, 'onHide:a=>{S.onHide?.(!!a),this.block&&',
                        'onHide:a=>{window.dispatchEvent(new Event("bb10-menu-close"));'
                        'S.onHide?.(!!a),this.block&&')
    # The backdrop consumes presses. With layout no longer closing the
    # menu, a press outside must dismiss it explicitly.
    data = replace_once(data, 'this.block,t.EventType.MOUSE_DOWN,s=>s.stopPropagation()',
                        'this.block,t.EventType.MOUSE_DOWN,s=>{s.stopPropagation();'
                        'if(s.button===0)this.contextViewService.hideContextView(!0)}')
    path.write_bytes(data)

    name = 'vs/base/parts/sandbox/electron-sandbox/preload.js'
    preload = app/'out'/name
    data = replace_once(preload.read_bytes(), 'let keyboardHeight = 0;',
                        'let keyboardHeight = 0;\n' + (PORT/'menu-inset.js').read_text() + (PORT/'keyboard-motion.js').read_text())
    # CSSOM can normalize clamp() and calc(). Compare the requested inset
    # instead of a serialized style to avoid redundant synthetic resizes.
    data = replace_once(data, 'if (bar.style.paddingBottom === inset) return;',
                        'if (appliedInset === inset) return; appliedInset = inset;')
    data = replace_once(data, "keyboardHeight = height;\n        if (updateInset()) window.dispatchEvent(new Event('resize'));",
                        'keyboardMoved(height);')
    # An inset can arrive before the strip is mounted during workspace reload.
    data = replace_once(data, "window.addEventListener('DOMContentLoaded', () => installBlackBerryBar(",
                        "window.addEventListener('DOMContentLoaded', () => { installBlackBerryBar(")
    data = replace_once(data, "o.send('bb10:keybar', key, mask)), { once: true });",
                        "o.send('bb10:keybar', key, mask)); applyHeight(keyboardHeight); }, { once: true });")
    data = adapt_controls(app, data)
    data = replace_once(data, 'let keyboardHeight = 0;',
                        (PORT/'input-health.js').read_text() +
                        "observeWorkbenchInput((...args) => o.send('bb10:paint', ...args), () => t.recoverQnxFrame?.() === true);\n"
                        "    let keyboardHeight = 0;")
    main = app/'out/vs/code/electron-main/main.js'
    js = replace_once(main.read_bytes(), "contents.once('destroyed', releasePad);", """contents.once('destroyed', releasePad);
    contents.on('ipc-message', (event, channel, count, frames, delay) => {
        if (channel !== 'bb10:paint' || contents.isDestroyed() ||
            event.senderFrame !== contents.mainFrame ||
            ![count, frames, delay].every(Number.isSafeInteger)) return;
        console.log('QNX:paint presses=' + count + ' frames=' + frames + ' delay=' + delay);
    });""")
    js = replace_once(js, 'lastHeight = height;',
                      "if (height !== lastHeight) console.log('QNX:keyboard inset=' + height);\n"
                      "        lastHeight = height;")
    main.write_bytes(js)
    preload.write_bytes(data)
    product = app/'product.json'
    metadata = json.loads(product.read_bytes())
    metadata['checksums'][name] = base64.b64encode(hashlib.sha256(data).digest()).decode().rstrip('=')
    product.write_text(json.dumps(metadata))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    parser.add_argument('--git-only', action='store_true')
    args = parser.parse_args()
    if json.loads((args.app/'product.json').read_text())['version'] != '1.88.1':
        raise ValueError('Expected Code OSS 1.88.1')
    (adapt_git if args.git_only else adapt_client)(args.app)
