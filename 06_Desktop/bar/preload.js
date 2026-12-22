'use strict';
// Bridge for the floating toolbar.
const {contextBridge, ipcRenderer} = require('electron');

contextBridge.exposeInMainWorld('bar', {
  ready: () => ipcRenderer.send('bar-ready'),
  action: name => ipcRenderer.send('bar-action', String(name)),
  set: (name, value) => ipcRenderer.send('bar-set', String(name), typeof value === 'number' || typeof value === 'boolean' || typeof value === 'string' ? value : null),
  panel: on => ipcRenderer.send('bar-panel', !!on),
  interactive: on => ipcRenderer.send('bar-interactive', !!on),
  onLeft: fn => ipcRenderer.on('left', () => fn()),
  onState: fn => ipcRenderer.on('state', (_e, s) => fn(s)),
  onShow: fn => ipcRenderer.on('show', (_e, on) => fn(!!on)),
  onSide: fn => ipcRenderer.on('side', (_e, side) => fn(String(side)))
});
