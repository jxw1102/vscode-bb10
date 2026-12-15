"""Recover missed Code 1.88 webview startup events on BB10."""
import base64
import hashlib
from pathlib import Path
import sys

PRE = Path('out/vs/workbench/contrib/webview/browser/pre/index.html')


def digest(html):
    script = html.split('<script async type="module">')[1].split('</script>')[0]
    return 'sha256-' + base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()


def replace_script(path, change):
    html = path.read_text()
    old = digest(html)
    if html.count(old) != 1:
        raise ValueError('Unexpected webview bootstrap script digest')
    html = change(html)
    path.write_text(html.replace(old, digest(html)))


def adapt_preview(app):
    def adapt(html):
        if 'const retryWorkerVersion =' in html:
            return html
        if digest(html) != 'sha256-bQPwjO6bLiyf6v9eDVtAI67LrfonA1w49aFkRXBy4/g=':
            raise ValueError('Expected the Code 1.88.1 webview bootstrap')
        start = html.index('const postVersionMessage =')
        end = html.index('\n', html.index('};', start))
        html = html[:start] + """let versionTimer;
                    const retryWorkerVersion = () => {
                        const controller = navigator.serviceWorker.controller;
                        if (controller?.scriptURL.endsWith(swPath)) {
                            controller.postMessage({ channel: 'version' });
                        }
                    };
                    const postVersionMessage = controller => {
                        clearInterval(versionTimer);
                        versionTimer = setInterval(retryWorkerVersion, 2000);
                        controller.postMessage({ channel: 'version' });
                    };
                    const versionDeadline = setTimeout(() => {
                        clearInterval(versionTimer);
                        navigator.serviceWorker.removeEventListener('message', versionHandler);
                        navigator.serviceWorker.removeEventListener('controllerchange', onControllerChange);
                        reject(new Error('Preview worker did not respond. Reopen this preview to retry.'));
                    }, 30000);
                    const onControllerChange = () => {
                        if (navigator.serviceWorker.controller?.scriptURL.endsWith(swPath)) {
                            navigator.serviceWorker.removeEventListener('controllerchange', onControllerChange);
                            postVersionMessage(navigator.serviceWorker.controller);
                        }
                    };""" + html[end:]
        start = html.index('// At this point, either the service worker')
        end = html.index('}).catch(error =>', start)
        html = html[:start] + """navigator.serviceWorker.addEventListener('controllerchange', onControllerChange);
                    onControllerChange();
                """ + html[end:]
        html = html.replace("if (event.data.channel !== 'version')", """if (event.data?.channel !== 'version' || event.source !== navigator.serviceWorker.controller)""")
        html = html.replace("if (event.data.version === expectedWorkerVersion)", """clearTimeout(versionDeadline);
                        clearInterval(versionTimer);
                        navigator.serviceWorker.removeEventListener('controllerchange', onControllerChange);
                        if (event.data.version === expectedWorkerVersion)""")
        start = html.index("assertIsDefined(newFrame.contentWindow).addEventListener('DOMContentLoaded', e =>")
        end = html.index('});', start) + 3
        html = html[:start] + """// A restored frame can finish before the listener is attached.
                    // Only write to this update's own same-origin placeholder.
                    let pending = true;
                    const finishPlaceholder = () => {
                        if (!pending) return;
                        const stale = currentUpdateId !== updateId || !newFrame.isConnected;
                        const doc = newFrame.contentDocument;
                        if (!stale && (!doc || doc.readyState === 'loading' || doc.URL !== newFrame.src)) return;
                        pending = false;
                        clearInterval(placeholderTimer);
                        clearTimeout(placeholderDeadline);
                        newFrame.removeEventListener('load', finishPlaceholder);
                        if (!stale) onFrameLoaded(doc);
                    };
                    const placeholderTimer = setInterval(finishPlaceholder, 200);
                    const placeholderDeadline = setTimeout(() => {
                        pending = false;
                        clearInterval(placeholderTimer);
                        newFrame.removeEventListener('load', finishPlaceholder);
                        if (currentUpdateId === updateId && newFrame.isConnected) {
                            hostMessaging.postMessage('fatal-error', {message:'Preview frame did not load. Reopen this preview to retry.'});
                        }
                    }, 30000);
                    newFrame.addEventListener('load', finishPlaceholder);
                    assertIsDefined(newFrame.contentWindow).addEventListener('DOMContentLoaded', finishPlaceholder, {once:true});
                    finishPlaceholder();""" + html[end:]
        return html
    replace_script(app / PRE, adapt)


if __name__ == '__main__':
    adapt_preview(Path(sys.argv[1]))
