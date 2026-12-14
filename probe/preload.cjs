const { contextBridge, ipcRenderer } = require('electron');

function hasNodeFileSystem() {
  try {
    require('fs');
    return true;
  } catch {
    return false;
  }
}

contextBridge.exposeInMainWorld('probeRuntime', async () => ({
  ...await ipcRenderer.invoke('runtime'),
  renderer: {
    sandboxed: process.sandboxed === true,
    contextIsolated: process.contextIsolated === true,
    preloadHasNodeFileSystem: hasNodeFileSystem(),
  },
}));
