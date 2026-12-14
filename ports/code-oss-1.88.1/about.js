// Called only by the About dialog. Keep the image local and the link fixed.
function renderAuthor(parent, services, load) {
    const { FileAccess } = load('vs/base/common/network');
    const { INativeHostService } = load('vs/platform/native/common/native');
    const host = services.invokeFunction(accessor => accessor.get(INativeHostService));
    const doc = parent.ownerDocument;
    const url = 'https://www.patreon.com/cw/CyberBerry';
    const link = doc.createElement('a');
    link.href = url;
    link.title = 'Open CyberBerry on Patreon';
    link.setAttribute('aria-label', 'BlackBerry 10 port by CyberBerry. Open Patreon in BlackBerry Browser');
    link.style.cssText = 'display:inline-flex;align-items:center;gap:12px;margin:12px 0 2px;color:var(--vscode-textLink-foreground);text-decoration:none';
    const icon = doc.createElement('img');
    icon.src = FileAccess.asBrowserUri('vs/CyberBerry.png').toString(true);
    icon.alt = '';
    icon.width = icon.height = 44;
    icon.style.borderRadius = '50%';
    const credit = doc.createElement('span');
    const label = doc.createElement('span');
    label.textContent = 'BlackBerry 10 port by';
    label.style.cssText = 'display:block;color:var(--vscode-descriptionForeground);font-size:12px';
    const name = doc.createElement('strong');
    name.textContent = 'CyberBerry';
    name.style.cssText = 'font-size:15px;line-height:21px;text-decoration:underline';
    credit.append(label, name);
    link.append(icon, credit);
    const status = doc.createElement('div');
    status.setAttribute('role', 'status');
    let opening = false;
    link.addEventListener('click', async event => {
        event.preventDefault();
        event.stopPropagation();
        if (opening) return;
        opening = true;
        status.textContent = '';
        try {
            if (!await host.openExternal(url)) status.textContent = 'Could not open BlackBerry Browser.';
        } catch {
            status.textContent = 'Could not open BlackBerry Browser.';
        } finally {
            opening = false;
        }
    });
    parent.append(link, status);
}
