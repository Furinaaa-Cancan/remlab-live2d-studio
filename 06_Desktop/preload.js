'use strict';
// The only bridge between the player page and the desktop shell.
const {contextBridge, ipcRenderer} = require('electron');

contextBridge.exposeInMainWorld('desk', {
  setInteractive: on => ipcRenderer.send('interactive', !!on),
  touched: () => ipcRenderer.send('touched'),
  dragStart: (x, y, box, grabX, grabY) => ipcRenderer.send('drag-start', +x, +y, Array.isArray(box) ? box.map(Number) : null, +grabX, +grabY),
  dragMove: (x, y) => ipcRenderer.send('drag-move', +x, +y),
  dragEnd: (x, y) => ipcRenderer.send('drag-end', +x, +y),
  zoom: (factor, x, y) => ipcRenderer.send('zoom', +factor, +x, +y),
  menu: () => ipcRenderer.send('menu'),
  state: s => ipcRenderer.send('state', s),
  ready: () => ipcRenderer.send('ready'),
  onLeft: fn => ipcRenderer.on('left', () => fn()),
  onCursor: fn => ipcRenderer.on('cursor', (_e, x, y) => fn(x, y)),
  onCommand: fn => ipcRenderer.on('command', (_e, command) => fn(command))
});
