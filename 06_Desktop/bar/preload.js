'use strict';
// Bridge for the floating toolbar.
const {contextBridge, ipcRenderer} = require('electron');

contextBridge.exposeInMainWorld('bar', {
  ready: () => ipcRenderer.send('bar-ready'),
  action: name => ipcRenderer.send('bar-action', String(name)),
  menu: (name, x, y) => ipcRenderer.send('bar-menu', String(name), +x, +y),
  interactive: on => ipcRenderer.send('bar-interactive', !!on),
  onState: fn => ipcRenderer.on('state', (_e, s) => fn(s)),
  onShow: fn => ipcRenderer.on('show', (_e, on) => fn(!!on))
});
