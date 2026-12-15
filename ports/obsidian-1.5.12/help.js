// Inserted into the pinned renderer, using its Modal and Setting classes.
function openBlackBerryHelp() {
    if (document.querySelector('.bb10-help')) return;
    const dialog = new bF(this);
    dialog.modalEl.addClass('bb10-help');
    dialog.titleEl.setText('Obsidian Help');
    const body = dialog.contentEl;
    function row(name, description, label, action) {
        const setting = new HF(body).setName(name).setDesc(description);
        if (action) setting.addButton(button => button.setButtonText(label).onClick(action));
    }
    row('Notes and links', 'Press Ctrl + N for a new note. Type [[ to link a note or create one.');
    row('Passport controls', 'Swipe the bottom strip for more keys. Tap the keyboard icon to use the physical keyboard as a trackpad. Tap with one finger to click or two to right-click.');
    row('Obsidian Sync', 'Sign in under General, then enable Sync in Core plugins. A Sync subscription is required.', 'Settings', () => {
        dialog.close();
        this.setting.open();
        this.setting.openTabById('about');
    });
    for (const [label, url] of [
        ['Obsidian Help Center', 'https://help.obsidian.md/'],
        ['Community forum', 'https://forum.obsidian.md/'],
        ['Discord', 'https://discord.gg/veuWUTm'],
    ]) {
        row(label, '', 'Visit', () => window.open(url, '_blank'));
    }
    dialog.open();
}
