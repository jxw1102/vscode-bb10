// Fixed window: continuous writes cannot keep postponing delivery.
const pending = [];
let timer;
const flush = () => {
  clearTimeout(timer);
  timer = undefined;
  if (pending.length) this._onDidChange.fire(pending.splice(0));
};
this._register((0,D.toDisposable)(() => {
  clearTimeout(timer);
  pending.length = 0;
}));
const deliver = changes => {
  if (changes.length + pending.length > 512) flush();
  if (changes.length >= 512) {
    this._onDidChange.fire(changes);
    return;
  }
  for (const change of changes) pending.push(change);
  if (timer === undefined) timer = setTimeout(flush, 80);
};
