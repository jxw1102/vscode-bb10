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
        html = html[:start] + """const expectedScript = new URL(swPath, location.href).href;
                    const retryWorkerVersion = () => {
                        const controller = navigator.serviceWorker.controller;
                        if (controller?.scriptURL === expectedScript) {
                            controller.postMessage({ channel: 'version' });
                        } else if (registration.active?.scriptURL === expectedScript) {
                            registration.active.postMessage({ channel: 'bb10-claim' });
                        }
                    };
                    const stopVersionChecks = () => {
                        clearInterval(versionTimer);
                        clearTimeout(versionDeadline);
                        navigator.serviceWorker.removeEventListener('message', versionHandler);
                        navigator.serviceWorker.removeEventListener('controllerchange', retryWorkerVersion);
                    };
                    const versionTimer = setInterval(retryWorkerVersion, 2000);
                    const versionDeadline = setTimeout(() => {
                        stopVersionChecks();
                        reject(new Error('Preview worker did not respond. Reopen this preview to retry.'));
                    }, 30000);""" + html[end:]
        start = html.index('// At this point, either the service worker')
        end = html.index('}).catch(error =>', start)
        html = html[:start] + """navigator.serviceWorker.addEventListener('controllerchange', retryWorkerVersion);
                    retryWorkerVersion();
                """ + html[end:]
        html = html.replace("if (event.data.channel !== 'version')", """if (event.data?.channel !== 'version' ||
                            event.source !== navigator.serviceWorker.controller || event.source?.scriptURL !== expectedScript)""")
        html = html.replace("if (event.data.version === expectedWorkerVersion)", """stopVersionChecks();
                        if (event.data.version === expectedWorkerVersion)""")
        # A literal '+' in ssh-remote+alias must survive URLSearchParams decoding.
        start = html.index('const swPath =')
        end = html.index('\n', start)
        html = html[:start] + """const swPath = 'service-worker.js?' + new URLSearchParams({
                v: expectedWorkerVersion,
                'vscode-resource-base-authority': searchParams.get('vscode-resource-base-authority'),
                remoteAuthority: searchParams.get('remoteAuthority') ?? ''
            });""" + html[end:]
        loading = (Path(__file__).resolve().parents[1] / 'ports/code-oss-1.88.1/markdown-loading.js').read_text()
        html = html.replace('function toContentHtml(data)', loading + '\nfunction toContentHtml(data)')
        html = html.replace('await workerReady;', """const loading = setTimeout(() => {
                            if (currentUpdateId === updateId) showMarkdownText(data);
                        }, 1500);
                        try { await workerReady; } finally { clearTimeout(loading); }""")
        html = html.replace('console.error(`Webview fatal error:', """if (currentUpdateId !== updateId) return;
                        if (document.getElementById('bb10-markdown-text') || showMarkdownText(data)) return;
                        console.error(`Webview fatal error:""")
        html = html.replace("newFrame.setAttribute('id', 'active-frame');",
                            "document.getElementById('bb10-markdown-text')?.remove(); newFrame.setAttribute('id', 'active-frame');")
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
    worker = (app / PRE).with_name('service-worker.js')
    source = worker.read_text()
    if 'case"bb10-claim"' not in source:
        start = source.index('case"version":')
        end = source.index('case"did-load-resource":', start)
        # Reply directly to the requesting client. A second clients.get()
        # lookup can miss a newly created preview during navigation.
        source = source[:start] + 'case"bb10-claim":t.waitUntil(sw.clients.claim());return;case"version":t.source.postMessage({channel:"version",version:VERSION});return;' + source[end:]
        worker.write_text(source)
    replace_script(app / PRE, adapt)


if __name__ == '__main__':
    adapt_preview(Path(sys.argv[1]))
