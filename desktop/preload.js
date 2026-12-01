const { contextBridge } = require('electron');
contextBridge.exposeInMainWorld('zhixuDesktop', { platform: process.platform, version: process.versions.electron });
