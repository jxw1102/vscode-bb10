// The Markdown extension already supplied rendered HTML. Show the text while
// Chromium starts its resource worker, without running any extension content.
function showMarkdownText(data) {
    if (getActiveFrame() || searchParams.get('extensionId') !== 'vscode.markdown-language-features') return false;
    const template = document.createElement('template');
    template.innerHTML = data.contents;
    const source = template.content.querySelector('.markdown-body');
    if (!source || !template.content.querySelector('#vscode-markdown-preview-data')) return false;
    const allowed = new Set('h1 h2 h3 h4 h5 h6 p br hr ol ul li blockquote pre code strong em del table thead tbody tr th td div span b i sub sup'.split(' '));
    const text = document.createElement('main');
    // Copy only text and known tags. Never copy attributes or resource URLs.
    function copy(from, to) {
        for (const node of from.childNodes) {
            if (node.nodeType === Node.TEXT_NODE) {
                to.append(node.data);
            } else if (node.nodeType === Node.ELEMENT_NODE) {
                const tag = node.localName;
                if (['script','style','iframe','object','svg','template'].includes(tag)) continue;
                if (tag === 'img') {
                    to.append(node.getAttribute('alt') || '');
                } else if (allowed.has(tag)) {
                    const el = document.createElement(tag);
                    to.append(el);
                    copy(node, el);
                } else {
                    copy(node, to);
                }
            }
        }
    }
    copy(source, text);
    const frame = document.createElement('iframe');
    frame.id = 'bb10-markdown-text';
    frame.title = 'Markdown text preview';
    frame.setAttribute('sandbox', '');
    frame.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;border:0';
    frame.srcdoc = `<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
        <style>body{background:#1e1e1e;color:#ddd;margin:1em;font:14px/1.5 sans-serif;overflow-wrap:anywhere}
        pre,code{background:#303030}pre{padding:.75em;white-space:pre-wrap}h1,h2{border-bottom:1px solid #555}
        blockquote{margin:0;padding-left:1em;border-left:3px solid #3794ff}td,th{border:1px solid #555;padding:.35em}
        table{border-collapse:collapse}</style>` + text.outerHTML;
    document.getElementById(frame.id)?.remove();
    document.body.appendChild(frame);
    return true;
}
