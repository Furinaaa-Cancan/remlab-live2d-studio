'use strict';
// 桑多涅 desktop app: a menu-bar app with the character floating on the
// desktop and a small native toolbar that appears on hover.
//
// The character window loads a player page unchanged and injects
// page/desktop.js and page/desktop.css. Two pages, two modes:
//   studio  01_Player/index.html  dance, poses, music, voice lines
//   live    01_Player/Live.html   camera: face, body and both hands
// Turning the camera on switches to live; turning it off switches back. This process owns the windows: transparency, moving,
// click-through on transparent pixels, the toolbar, menus, camera permission
// and saved settings.
const {app, BrowserWindow, Menu, Tray, dialog, ipcMain, nativeImage, protocol, screen, powerMonitor, shell, systemPreferences} = require('electron');
const fs = require('node:fs');
const path = require('node:path');

const SELF_CHECK = process.argv.includes('--self-check');
const CHECK_DIR = process.env.REMLAB_DESKTOP_CHECK_DIR || path.join(__dirname, 'check');
// A .y4m file used as the camera, for tests (Chromium's fake capture device).
const FAKE_CAMERA = process.env.REMLAB_DESKTOP_FAKE_CAMERA || '';
// Packaged (tools/package-mac.sh), the player pages are copied into
// Resources/player; in the repository they are read from 01_Player. The
// bundle keeps Electron's executable name, so app.isPackaged stays false and
// cannot tell the two apart.
const BUNDLED = path.join(process.resourcesPath, 'player');
const PACKAGED = fs.existsSync(path.join(BUNDLED, 'index.html'));
const PLAYER_DIR = PACKAGED ? BUNDLED : path.join(__dirname, '..', '01_Player');
const PAGES = {studio: {file: 'index.html', path: '/'}, live: {file: 'Live.html', path: '/live'}};
const ORIGIN = 'remlab://app';

// The player frames 1240 model units vertically, centred on x = 481. Measured
// over every 10th dance frame the character spans x −260 to 1169 (the stills
// alone −111 to 1030), so 1.25 (±775) keeps the dance inside the window. The
// empty sides cost nothing: clicks pass through transparent pixels.
const ASPECT = +process.env.REMLAB_DESKTOP_ASPECT || 1.25;
const SIZES = [['small', '小', 360], ['medium', '中', 480], ['large', '大', 640]];
const MIN_HEIGHT = 240, MAX_HEIGHT = 1200;
const STILLS = [[634, '双手垂下（平时）'], [61, '横扫'], [90, '抬臂'], [132, '比 V'], [153, '屈肘'], [239, '点指'], [317, '贴脸'], [419, '双拳'], [495, '张手'], [598, '收拳']];
const FACES = [['auto', '自动'], ['neutral', '自然'], ['smile', '甜笑'], ['laugh', '眯眼笑'], ['pout', '嘟嘴'], ['wow', '惊讶'], ['wink', '眨单眼'], ['jelly', '果冻眼']];
const RATES = [['auto', '自动（闲置 30，互动 60）'], ['60', '60 帧'], ['30', '30 帧']];
// Toolbar window: a 56 px capsule 14 px from its right and top edges, with
// room on its left for the button names. The capsule stands at 80 % of the
// character window's width, in the empty space to her right.
const BAR = {width: 240, height: 420, capsule: 56, inset: 14, at: 0.80, top: 0.10};

protocol.registerSchemesAsPrivileged([{scheme: 'remlab', privileges: {standard: true, secure: true, supportFetchAPI: true}}]);
// Voice lines start from the toolbar, which is not a gesture inside the page.
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
if (FAKE_CAMERA) {
  app.commandLine.appendSwitch('use-fake-device-for-media-stream');
  app.commandLine.appendSwitch('use-file-for-fake-video-capture', FAKE_CAMERA);
}
if (!SELF_CHECK && !app.requestSingleInstanceLock()) app.quit();

let win = null, bar = null, tray = null, store = null;
let settings = {height: 480, rate: 'auto', top: true, locked: false, x: null, y: null, wide: false};
let page = {face: 'auto', frame: 634, playing: false, sound: false, voice: false, tracking: false, dance: true, voiceLines: true,
            camera: {available: false, running: false, starting: false, error: '', text: '', detail: ''}, wide: false};
let over = false, interactive = false, drag = null, menuOpen = false, watchdog = null;
let mode = 'studio', switching = false, pendingCamera = false, checking = false;

// ---------------------------------------------------------------- settings
function loadSettings() {
  store = path.join(app.getPath('userData'), 'desktop.json');
  if (SELF_CHECK) return;
  try { Object.assign(settings, JSON.parse(fs.readFileSync(store, 'utf8'))); } catch {}
  const preset = SIZES.find(([id]) => id === settings.size);   // older files stored a preset name
  if (preset) settings.height = preset[2];
  delete settings.size;
  settings.height = clampHeight(settings.height);
  if (!RATES.some(([id]) => id === settings.rate)) settings.rate = 'auto';
  settings.wide = !!settings.wide;
}
function saveSettings() {
  if (SELF_CHECK) return;
  try { fs.writeFileSync(store, JSON.stringify(settings, null, 1)); } catch {}
}

// ---------------------------------------------------------------- geometry
function clampHeight(h) {
  const room = screen.getPrimaryDisplay().workArea.height;
  return Math.round(Math.min(Math.max(+h || 480, MIN_HEIGHT), MAX_HEIGHT, room));
}
function sizeOf(height) {
  return {width: Math.round(height * ASPECT), height};
}
// Keep at least a strip of the window on some display, so a pet saved on a
// monitor that has since been unplugged is not lost.
function onScreen(b) {
  const area = screen.getDisplayMatching(b).workArea, keep = 80;
  return {
    ...b,
    x: Math.min(Math.max(b.x, area.x - b.width + keep), area.x + area.width - keep),
    y: Math.min(Math.max(b.y, area.y), area.y + area.height - keep)
  };
}
function homeBounds() {
  const {width, height} = sizeOf(settings.height), area = screen.getPrimaryDisplay().workArea;
  return {x: area.x + area.width - width - 40, y: area.y + area.height - height, width, height};
}
function initialBounds() {
  const {width, height} = sizeOf(settings.height);
  if (settings.x === null || settings.y === null) return homeBounds();
  return onScreen({x: settings.x, y: settings.y, width, height});
}
const inside = (p, b) => p.x >= b.x && p.x < b.x + b.width && p.y >= b.y && p.y < b.y + b.height;

// ---------------------------------------------------------------- files
// The player deletes its model data once parsed, so the per-frame body
// placement (used to find the head before tracking starts) is copied out here.
function bodyRoots(source) {
  const model = source.indexOf('<script id="model"');
  const start = source.indexOf('[', source.indexOf('"root":', model));
  let depth = 0, end = start;
  for (; end < source.length; end++) {
    const c = source.charCodeAt(end);
    if (c === 91) depth++;
    else if (c === 93 && --depth === 0) break;
  }
  const roots = JSON.parse(source.slice(start, end + 1));
  if (!Array.isArray(roots) || roots.some(r => r.length !== 9)) throw new Error('model.root 格式不对');
  return roots;
}
// Read on every load: the pages are 40–60 MB and only one is open at a time.
function playerHtml(m) {
  const file = PAGES[m].file, source = fs.readFileSync(path.join(PLAYER_DIR, file), 'utf8');
  const open = source.indexOf('<head>') + '<head>'.length, close = source.indexOf('</head>');
  if (open < 6 || close < open) throw new Error(file + ' 里找不到 <head>');
  return source.slice(0, open) +
    `\n<script>window.__deskRoots=${JSON.stringify(bodyRoots(source))}${process.env.REMLAB_DESKTOP_TRACE ? ';window.__deskTrace=1' : ''}</script>` +
    `\n<script src="${ORIGIN}/page/desktop.js"></script>` +
    source.slice(open, close) +
    `<link rel="stylesheet" href="${ORIGIN}/page/desktop.css">\n` +
    source.slice(close);
}
const FILES = {
  '/page/desktop.js': ['page/desktop.js', 'text/javascript; charset=utf-8'],
  '/page/desktop.css': ['page/desktop.css', 'text/css; charset=utf-8'],
  '/bar/bar.html': ['bar/bar.html', 'text/html; charset=utf-8'],
  '/bar/bar.js': ['bar/bar.js', 'text/javascript; charset=utf-8'],
  '/bar/bar.css': ['bar/bar.css', 'text/css; charset=utf-8']
};
function serve(request) {
  const url = new URL(request.url);
  if (url.host !== 'app') return new Response('', {status: 404});
  const m = Object.keys(PAGES).find(k => PAGES[k].path === url.pathname);
  if (m) return new Response(playerHtml(m), {headers: {'content-type': 'text/html; charset=utf-8'}});
  const file = FILES[url.pathname];
  if (!file) return new Response('', {status: 404});
  return new Response(fs.readFileSync(path.join(__dirname, file[0])), {headers: {'content-type': file[1]}});
}

// ---------------------------------------------------------------- windows
function send(command) {
  if (win && !win.isDestroyed()) win.webContents.send('command', command);
}
function setInteractive(value) {
  interactive = value && !settings.locked;
  // The self-check drives the page with synthetic events only; the real
  // pointer of whoever uses the Mac meanwhile must not reach it.
  if (win && !win.isDestroyed()) win.setIgnoreMouseEvents(SELF_CHECK || !interactive, {forward: !SELF_CHECK});
}
function common(contents) {
  contents.on('will-navigate', e => e.preventDefault());
  contents.setWindowOpenHandler(() => ({action: 'deny'}));
  if (SELF_CHECK || process.env.REMLAB_DESKTOP_DEBUG) {
    contents.on('console-message', (e, _level, message) => console.log('[page]', e.message ?? message));
    contents.on('did-fail-load', (_e, code, text, url) => console.log('[load failed]', code, text, url));
    contents.on('render-process-gone', (_e, details) => console.log('[renderer gone]', details.reason));
  }
}

function createWindow() {
  win = new BrowserWindow({
    ...initialBounds(),
    show: false, frame: false, transparent: true, hasShadow: false, backgroundColor: '#00000000',
    resizable: false, maximizable: false, minimizable: false, fullscreenable: false,
    // A non-activating panel: dragging her never takes focus from the app
    // you are typing in, and she can float over full-screen apps.
    type: 'panel', acceptFirstMouse: true,
    skipTaskbar: true, alwaysOnTop: settings.top, title: '桑多涅',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true, sandbox: true, nodeIntegration: false,
      backgroundThrottling: false, spellcheck: false
    }
  });
  win.setAlwaysOnTop(settings.top, 'floating');
  win.setVisibleOnAllWorkspaces(true, {visibleOnFullScreen: true});
  setInteractive(false);
  const contents = win.webContents;
  common(contents);
  // The camera is the only permission, and only for the character page.
  // Both windows share this session: the handlers check which page asks.
  const ses = contents.session;
  ses.setPermissionRequestHandler((wc, permission, done, details) => {
    const ok = wc === win?.webContents && permission === 'media' && (details.mediaTypes || []).every(t => t === 'video');
    TRACE('permission request', permission, details.mediaTypes, ok);
    done(ok);
  });
  ses.setPermissionCheckHandler((wc, permission, _origin, details) => {
    const ok = permission === 'media' && (!wc || wc === win?.webContents) && (details?.mediaType ?? 'video') === 'video';
    TRACE('permission check', permission, details?.mediaType, ok);
    return ok;
  });
  if (SELF_CHECK) watchdog = setTimeout(() => { console.log('[self-check] 页面 90 秒内没有就绪'); app.exit(2); }, 90000);
  win.once('ready-to-show', () => win.showInactive());
  win.on('move', placeBar);
  win.on('resize', placeBar);
  win.on('closed', () => { win = null; });
  load('studio');
}
function load(m) {
  mode = m; switching = true;
  setInteractive(false);
  barState();
  win.loadURL(ORIGIN + PAGES[m].path);
}

function createBar() {
  bar = new BrowserWindow({
    width: BAR.width, height: BAR.height, show: false, parent: win,
    frame: false, resizable: false, movable: false, minimizable: false, maximizable: false, fullscreenable: false,
    type: 'panel', acceptFirstMouse: true, skipTaskbar: true,
    // The capsule draws its own glass and shadow; the window is transparent.
    transparent: true, hasShadow: false, backgroundColor: '#00000000',
    webPreferences: {
      preload: path.join(__dirname, 'bar', 'preload.js'),
      contextIsolation: true, sandbox: true, nodeIntegration: false, spellcheck: false
    }
  });
  bar.setAlwaysOnTop(true, 'floating', 1);
  barMouse(false);
  bar.setVisibleOnAllWorkspaces(true, {visibleOnFullScreen: true});
  common(bar.webContents);
  bar.on('closed', () => { bar = null; });
  bar.loadURL(ORIGIN + '/bar/bar.html');
}
// Only the capsule takes the mouse. The self-check uses synthetic events and
// keeps the real pointer out, as for the character window.
function barMouse(on) {
  if (bar && !bar.isDestroyed()) bar.setIgnoreMouseEvents(SELF_CHECK || !on, {forward: !SELF_CHECK});
}
// The capsule stands to her right, kept on screen.
function placeBar() {
  if (!bar || !win) return;
  const b = win.getBounds(), area = screen.getDisplayMatching(b).workArea;
  const left = BAR.width - BAR.inset - BAR.capsule;             // capsule's left edge inside the bar window
  let x = Math.round(b.x + b.width * BAR.at) - left, y = Math.round(b.y + b.height * BAR.top) - BAR.inset;
  x = Math.min(Math.max(x, area.x + 4 - left), area.x + area.width - 4 - BAR.width + BAR.inset);
  y = Math.min(Math.max(y, area.y + 4 - BAR.inset), area.y + area.height - BAR.height + BAR.inset);
  bar.setBounds({x, y, width: BAR.width, height: BAR.height});
}
let barWanted = 0;
function updateBar(now, cursor) {
  if (!bar || !win) return;
  const onBar = bar.isVisible() && cursor && inside(cursor, bar.getBounds());
  const want = onBar || over || drag || menuOpen || page.camera.starting;
  if (want) {
    barWanted = now;
    if (!bar.isVisible()) { placeBar(); bar.showInactive(); bar.webContents.send('show', true); }
  } else if (bar.isVisible() && now - barWanted > 1200) {
    bar.webContents.send('show', false);
    barMouse(false);
    bar.hide();
  }
}
function barState() {
  if (!bar || bar.isDestroyed()) return;
  // While the page reloads, its last report is stale.
  const camera = switching ? {...page.camera, available: false, running: false, starting: mode === 'live', error: '', text: ''} : page.camera;
  bar.webContents.send('state', {...page, camera, mode, switching, locked: settings.locked});
}

// ---------------------------------------------------------------- camera
// On: ask macOS for the camera if needed, switch to the live page and start.
// Off: stop and switch back to the dance page.
async function setCamera(on) {
  if (!on) {
    pendingCamera = false;
    if (mode === 'live') { send({type: 'camera', on: false}); load('studio'); }
    return;
  }
  if (process.platform === 'darwin' && !FAKE_CAMERA) {
    let status = systemPreferences.getMediaAccessStatus('camera');
    if (status === 'not-determined') status = (await systemPreferences.askForMediaAccess('camera')) ? 'granted' : 'denied';
    if (status !== 'granted') {
      const {response} = await dialog.showMessageBox({
        type: 'info', buttons: ['打开系统设置', '取消'], defaultId: 0, cancelId: 1,
        message: '桑多涅还没有摄像头权限',
        detail: '到「系统设置 › 隐私与安全性 › 摄像头」里打开后，再点一次摄像头按钮。画面只在本机识别，不会上传。'
      });
      if (response === 0) shell.openExternal('x-apple.systempreferences:com.apple.preference.security?Privacy_Camera');
      return;
    }
  }
  if (mode === 'live' && !switching) send({type: 'camera', on: true});
  else { pendingCamera = true; if (mode !== 'live') load('live'); }
}

// ---------------------------------------------------------------- menus
function faceMenu() {
  const free = !page.tracking;
  return [
    ...FACES.map(([id, label]) => ({label, type: 'radio', enabled: free, checked: page.face === id, click: () => send({type: 'face', id})})),
    ...(free ? [] : [{type: 'separator'}, {label: '摄像头开着时表情跟着你的脸', enabled: false}])
  ];
}
function motionMenu() {
  if (mode === 'live') return [
    {label: '摄像头模式：身体和双手跟着你动', enabled: false},
    {type: 'separator'},
    {label: '双臂全景（给张开、举高的手留空间）', type: 'checkbox', checked: page.wide, click: () => setOption('wide', !page.wide)},
    {label: '双手复位', click: () => send({type: 'reset'})},
    {type: 'separator'},
    {label: '回到舞蹈模式（关闭摄像头）', click: () => setCamera(false)}
  ];
  const still = !page.playing;
  return [
    {label: page.playing ? '暂停舞蹈' : '播放舞蹈', enabled: page.dance, click: () => send({type: 'play', on: !page.playing})},
    {label: '舞蹈音乐', type: 'checkbox', enabled: page.dance, checked: page.sound, click: () => send({type: 'sound', on: !page.sound})},
    {type: 'separator'},
    ...STILLS.map(([n, label]) => ({label, type: 'radio', enabled: page.dance, checked: still && page.frame === n, click: () => send({type: 'pose', n})})),
    {type: 'separator'},
    {label: '双手复位', click: () => send({type: 'reset'})}
  ];
}
// The wide arm framing is remembered between sessions.
function setOption(name, on) {
  settings[name] = !!on; saveSettings();
  send({type: name, on: !!on});
}
function moreMenu() {
  return [
    {label: '大小（也可以在人物上滚动或双指缩放）', submenu: SIZES.map(([, label, h]) => ({
      label, type: 'radio', checked: settings.height === h, click: () => resize(h)
    }))},
    {label: '帧率', submenu: RATES.map(([id, label]) => ({
      label, type: 'radio', checked: settings.rate === id, click: () => { settings.rate = id; saveSettings(); send({type: 'rate', value: id}); }
    }))},
    {label: '始终置顶', type: 'checkbox', checked: settings.top, click: () => {
      settings.top = !settings.top; saveSettings(); win.setAlwaysOnTop(settings.top, 'floating');
    }},
    {label: '锁定：整个人物点击穿透', type: 'checkbox', checked: settings.locked, click: toggleLock},
    {label: '回到屏幕右下角', click: () => { win.setBounds(homeBounds()); remember(); }},
    // Only the packaged app can register itself as a login item.
    ...(PACKAGED ? [{label: '登录时自动打开', type: 'checkbox', checked: app.getLoginItemSettings().openAtLogin,
                           click: item => app.setLoginItemSettings({openAtLogin: item.checked})}] : []),
    {type: 'separator'},
    {label: '退出桑多涅', role: 'quit'}
  ];
}
function fullMenu() {
  const cam = page.camera;
  return [
    {label: '桑多涅', enabled: false},
    {type: 'separator'},
    {label: mode === 'live' ? '关闭摄像头' : '开启摄像头（面部、身体、双手）', enabled: !switching, click: () => setCamera(mode !== 'live')},
    {label: '重新校准', enabled: cam.running, click: () => send({type: 'calibrate'})},
    {type: 'separator'},
    {label: page.voice ? '停止语音' : '听一句语音', enabled: page.voiceLines && !switching, click: () => send({type: 'voice', on: !page.voice})},
    {label: '表情', submenu: faceMenu()},
    {label: '动作', submenu: motionMenu()},
    {type: 'separator'},
    ...moreMenu()
  ];
}
function popup(template, window, x, y) {
  menuOpen = true;
  Menu.buildFromTemplate(template).popup({window, x, y, callback: () => { menuOpen = false; }});
}
function refreshTray() {
  if (tray) tray.setContextMenu(Menu.buildFromTemplate(fullMenu()));
}
function toggleLock() {
  settings.locked = !settings.locked;
  saveSettings(); setInteractive(over); refreshTray(); barState();
}
function resize(h) {
  const b = win.getBounds(), {width, height} = sizeOf(clampHeight(h));
  settings.height = height;
  // Keep the feet where they were.
  win.setBounds(onScreen({x: Math.round(b.x + b.width / 2 - width / 2), y: b.y + b.height - height, width, height}));
  remember();
}
// Wheel or pinch: scale about the pointer, so the spot under it stays put.
let zoomSave = null;
function zoom(factor, sx, sy) {
  const b = win.getBounds(), {width, height} = sizeOf(clampHeight(b.height * factor));
  if (height === b.height) return;
  const kx = width / b.width, ky = height / b.height;
  win.setBounds({x: Math.round(sx - (sx - b.x) * kx), y: Math.round(sy - (sy - b.y) * ky), width, height});
  settings.height = height;
  clearTimeout(zoomSave);
  zoomSave = setTimeout(() => { win.setBounds(onScreen(win.getBounds())); remember(); }, 400);
}
function remember() {
  const b = win.getBounds();
  settings.x = b.x; settings.y = b.y;
  saveSettings(); refreshTray();
}
function createTray() {
  const icon = nativeImage.createFromPath(path.join(__dirname, 'assets', 'trayTemplate.png'));
  icon.setTemplateImage(true);
  tray = new Tray(icon);
  tray.setToolTip('桑多涅');
  refreshTray();
}

// ---------------------------------------------------------------- messages
// Every message must come from our own page in the expected window.
const from = (event, w) => w && event.sender === w.webContents && event.senderFrame?.url.startsWith(ORIGIN + '/');
const num = v => typeof v === 'number' && Number.isFinite(v);
const TRACE = process.env.REMLAB_DESKTOP_TRACE ? (...a) => console.log('[trace]', ...a) : () => {};

ipcMain.on('interactive', (e, value) => {
  if (!from(e, win)) return;
  over = !!value; TRACE('interactive', over);
  if (!drag) setInteractive(over);
});
ipcMain.on('drag-start', (e, x, y) => {
  if (!from(e, win) || !num(x) || !num(y)) return;
  const [wx, wy] = win.getPosition();
  drag = {dx: x - wx, dy: y - wy}; TRACE('drag-start', x, y, wx, wy);
  setInteractive(true);
});
ipcMain.on('drag-move', (e, x, y) => {
  if (!from(e, win) || !drag || !num(x) || !num(y)) return;
  win.setPosition(Math.round(x - drag.dx), Math.round(y - drag.dy)); TRACE('drag-move', x, y, win.getPosition());
});
ipcMain.on('drag-end', e => {
  if (!from(e, win) || !drag) return;
  drag = null; TRACE('drag-end', win.getBounds());
  win.setBounds(onScreen(win.getBounds()));
  remember();
});
ipcMain.on('zoom', (e, factor, x, y) => {
  if (from(e, win) && !drag && num(factor) && factor > 0.5 && factor < 2 && num(x) && num(y)) zoom(factor, x, y);
});
ipcMain.on('menu', e => { if (from(e, win)) popup(fullMenu(), win); });
ipcMain.on('state', (e, s) => {
  if (!from(e, win) || !s || typeof s !== 'object') return;
  const c = s.camera || {};
  page = {
    face: FACES.some(([id]) => id === s.face) ? s.face : page.face,
    frame: num(s.frame) ? s.frame : page.frame,
    playing: !!s.playing, sound: !!s.sound, voice: !!s.voice, tracking: !!s.tracking,
    dance: !!s.dance, voiceLines: !!s.voiceLines,
    camera: {available: !!c.available, running: !!c.running, starting: !!c.starting, error: String(c.error || '').slice(0, 80),
             text: String(c.text || '').slice(0, 80), detail: String(c.detail || '').slice(0, 120)},
    wide: !!s.wide
  };
  refreshTray(); barState();
});
ipcMain.on('ready', e => {
  if (!from(e, win)) return;
  switching = false;
  send({type: 'rate', value: settings.rate});
  if (mode === 'live') {
    send({type: 'wide', on: settings.wide});
    if (pendingCamera) { pendingCamera = false; send({type: 'camera', on: true}); }
  }
  barState();
  clearTimeout(watchdog);
  if (SELF_CHECK && !checking) {
    checking = true;
    require(process.env.REMLAB_DESKTOP_PROBE || './self-check.js').run({
      win, bar: () => bar, dir: CHECK_DIR, sizes: SIZES, sizeOf, stills: STILLS, aspect: ASPECT,
      isInteractive: () => interactive, camera: setCamera, fakeCamera: !!FAKE_CAMERA, mode: () => mode
    }).catch(err => { console.error(err); app.exit(1); });
  }
});

// Toolbar buttons.
ipcMain.on('bar-ready', e => { if (from(e, bar)) barState(); });
ipcMain.on('bar-interactive', (e, on) => { if (from(e, bar)) barMouse(!!on); });
ipcMain.on('bar-action', (e, name) => {
  if (!from(e, bar)) return;
  const cam = page.camera;
  switch (name) {
    case 'camera':
      if (switching) break;
      // In live mode a camera that failed to start is retried, not closed.
      if (mode === 'live' && !cam.running && !cam.starting && cam.error) setCamera(true);
      else setCamera(mode !== 'live');
      break;
    case 'calibrate': if (cam.running) send({type: 'calibrate'}); break;
    case 'wide': setOption('wide', !page.wide); break;
    case 'voice': if (page.voiceLines && !switching) send({type: 'voice', on: !page.voice}); break;
    case 'lock': toggleLock(); break;
  }
});
ipcMain.on('bar-menu', (e, name, x, y) => {
  if (!from(e, bar) || !num(x) || !num(y)) return;
  const template = name === 'face' ? faceMenu() : name === 'motion' ? motionMenu() : name === 'more' ? moreMenu() : null;
  if (template) popup(template, bar, Math.round(x), Math.round(y));
});

// ---------------------------------------------------------------- pointer
// Eyes follow the pointer anywhere on the desktop. Inside the window the page
// receives forwarded mouse moves itself; outside, report the position for a
// few seconds after it last moved, then let the eyes drift back.
let lastCursor = {x: NaN, y: NaN}, movedAt = 0;
function tick() {
  if (!win || win.isDestroyed()) return;
  const now = Date.now();
  // The self-check drives the page with synthetic events; the real pointer
  // would interfere with them.
  const p = SELF_CHECK ? null : screen.getCursorScreenPoint();
  if (p && !drag) {
    const b = win.getContentBounds();
    if (p.x !== lastCursor.x || p.y !== lastCursor.y) { lastCursor = p; movedAt = now; }
    if (!inside(p, b)) {
      // A missed mouseleave must not leave the transparent area catching clicks.
      if (over) { over = false; setInteractive(false); }
      if (now - movedAt < 2500) win.webContents.send('cursor', p.x - b.x, p.y - b.y);
    }
  }
  updateBar(now, p);
}

app.whenReady().then(() => {
  loadSettings();
  protocol.handle('remlab', serve);
  if (process.platform === 'darwin' && app.dock) app.dock.hide();
  createWindow();
  createBar();
  if (!SELF_CHECK) createTray();
  setInterval(tick, 50);
  for (const name of ['lock-screen', 'suspend']) powerMonitor.on(name, () => send({type: 'pause', on: true}));
  for (const name of ['unlock-screen', 'resume']) powerMonitor.on(name, () => send({type: 'pause', on: false}));
});
app.on('second-instance', () => { if (win) win.showInactive(); });
app.on('window-all-closed', () => app.quit());
