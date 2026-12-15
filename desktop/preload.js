const { contextBridge, ipcRenderer } = require('electron');
let appVersion = '';
try { appVersion = require('./package.json').version || ''; } catch (_) {}
contextBridge.exposeInMainWorld('zhixuDesktop', {
  platform: process.platform,
  version: process.versions.electron,
  appVersion,
  hasInPageUpdater: true,
  menuBarRemoved: true,
  unsignedUpdaterOk: true,
  cmd: (action, params) => {
    try { ipcRenderer.send('zx:tool-cmd', String(action || ''), params && typeof params === 'object' ? params : {}); } catch (_) {}
  }
});
