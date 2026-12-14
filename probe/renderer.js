async function report() {
  const result = document.getElementById('result');
  try {
    const runtime = await window.probeRuntime();
    if (!runtime.renderer.sandboxed || !runtime.renderer.contextIsolated) {
      throw new Error('Electron did not report a sandboxed, isolated preload');
    }
    if (runtime.renderer.preloadHasNodeFileSystem ||
        typeof window.require !== 'undefined' || typeof window.process !== 'undefined') {
      throw new Error('Node access in the renderer exceeded the expected preload API');
    }
    result.textContent = JSON.stringify(runtime, null, 2);
    console.log('ELECTRON_BB10_IPC_OK ' + JSON.stringify(runtime));
  } catch (error) {
    result.textContent = String(error);
    console.error('ELECTRON_BB10_IPC_FAILED ' + String(error));
  }
}

report();

const keyboardInput = document.getElementById('input');
const keyEvent = document.getElementById('key-event');

for (const type of ['keydown', 'keyup']) {
  keyboardInput.addEventListener(type, event => {
    const code = event.code || '(empty code)';
    const modifiers = [
      event.ctrlKey && 'Ctrl',
      event.altKey && 'Alt',
      event.shiftKey && 'Shift',
      event.metaKey && 'Meta',
    ].filter(Boolean);
    const shortcut = [...modifiers, code].join('+');
    const repeat = event.repeat ? ' (repeat)' : '';
    keyEvent.textContent = `${event.type} ${shortcut} ${JSON.stringify(event.key)}${repeat}`;
  });
}
