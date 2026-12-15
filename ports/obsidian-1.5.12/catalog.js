// Inserted into the community plugin modal, where vX and bX are the
// upstream cached directory and statistics loaders.
t.prototype.loadItems = async function () {
    console.log("BB10 catalog loading");
    const [directory, stats] = await Promise.all([vX(), bX()]);
    if (!directory) {
        new hF(PY.msgFailedLoadPlugins());
        return {};
    }
    const items = {};
    const modal = this;
    const card = {
        get el() {
            const element = createDiv("community-item");
            element.addEventListener("click", () => modal.selectItem(this.id));
            Object.defineProperty(this, "el", {value: element, configurable: true});
            return element;
        }
    };
    for (let index = 0; index < directory.length; ++index) {
        if (index && index % 256 === 0) {
            await new Promise(resolve => setTimeout(resolve, 0));
            if (!this.modalEl.isConnected) return {};
        }
        const plugin = directory[index];
        const id = plugin.id;
        if (!id || id in Object.prototype) continue;
        const counts = stats?.[id];
        items[id] = Object.assign(Object.create(card), {
            id, name: plugin.name, repo: plugin.repo, author: plugin.author,
            description: plugin.description, downloads: counts?.downloads || 0,
            updated: counts?.updated || 0
        });
    }
    if (this.selectedItemId && !items[this.selectedItemId])
        this.search.setValue(this.selectedItemId.split("-").join(" "));
    console.log("BB10 catalog ready", directory.length);
    return items;
};
t.prototype.bb10Page = function (matches) {
    const size = 16;
    const key = JSON.stringify([this.search.getValue(), this.sortOrder, this.installedOnlyToggle.getValue()]);
    const pages = Math.ceil(matches.length / size);
    const page = key === this.bb10Key ? Math.max(0, Math.min(this.bb10Index, pages - 1)) : 0;
    this.bb10Key = key;
    this.bb10Index = page;
    this.bb10Count = matches.length;
    const visible = matches.slice(page * size, (page + 1) * size);
    for (const old of this.bb10Visible || []) {
        if (visible.includes(old)) continue;
        delete old.el;
        old.nameEl = old.authorEl = old.descEl = null;
        old.init = false;
    }
    this.bb10Visible = visible;
    this.bb10Nav?.remove();
    if (pages > 1) {
        const nav = this.bb10Nav = createDiv("bb10-catalog-nav");
        nav.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:4px";
        this.searchSummaryEl.after(nav);
        const button = (text, delta, disabled) => {
            const control = nav.createEl("button", {text});
            control.disabled = disabled;
            control.onclick = () => {
                this.bb10Index += delta;
                this.update();
                this.listEl.parentElement.scrollTop = 0;
            };
        };
        button("Previous", -1, page === 0);
        nav.createSpan({text: (page + 1) + " / " + pages});
        button("Next", 1, page + 1 === pages);
    }
    return visible;
};
