'use strict';
// REM Lab Studio (until 0.2 called 桑多涅), the desktop app for macOS and
// Windows: it lives in the menu bar (Windows: the notification area), with a
// character floating on the desktop and a small toolbar that appears on hover. Two characters,
// one on the desktop at a time, switched from the toolbar's avatar button:
//   桑多涅    studio 01_Player/index.html     standing with both hands down
//             live   01_Player/Live.html      camera: face, body and both hands
//   哥伦比娅  build/site/columbina/index.html  both: the website's page
//             (tools/prepare-columbina.py), with the camera built in
// The character window loads a player page (unchanged but for PAGE_CHANGES)
// and injects page/desktop.js and page/desktop.css. For 桑多涅 turning the
// camera on switches to her live page and off switches back; 哥伦比娅's page
// turns its own camera on and off. This process owns the windows: transparency, moving,
// click-through on transparent pixels, the toolbar, menus, camera permission
// and saved settings.
const {app, BrowserWindow, Menu, Tray, dialog, ipcMain, nativeImage, nativeTheme, protocol, screen, powerMonitor, shell, systemPreferences} = require('electron');
const fs = require('node:fs');
const path = require('node:path');

// One source for both systems; what differs is marked with WIN.
const WIN = process.platform === 'win32';
const SELF_CHECK = process.argv.includes('--self-check');
const CHECK_DIR = process.env.REMLAB_DESKTOP_CHECK_DIR || path.join(__dirname, 'check');
// A .y4m file used as the camera, for tests (Chromium's fake capture device).
const FAKE_CAMERA = process.env.REMLAB_DESKTOP_FAKE_CAMERA || '';
// Packaged (tools/package-mac.sh, tools/package-win.mjs), the player pages are
// copied into Resources/player; in the repository they are read from 01_Player. The
// bundle keeps Electron's executable name, so app.isPackaged stays false and
// cannot tell the two apart.
const BUNDLED = path.join(process.resourcesPath, 'player');
const PACKAGED = fs.existsSync(path.join(BUNDLED, 'index.html'));
const PLAYER_DIR = PACKAGED ? BUNDLED : path.join(__dirname, '..', '01_Player');
// 哥伦比娅 is the website's build of her page (tools/prepare-columbina.py):
// columbina/index.html and the model and recognition files it loads from
// the folder above it.
const SITE_DIR = PACKAGED ? path.join(BUNDLED, 'site') : path.join(__dirname, 'build', 'site');
// Characters: their pages (studio without camera, live with) as [folder,
// file, address], the window's width for its height, and where she is in
// the window before the page measures it [left, top, right, bottom]
// (fractions). 桑多涅's window is wide: her dance and camera-driven arms reach
// far out. 哥伦比娅's page frames her for any window shape; a little wider
// than her portrait leaves room for her hands.
const CHARACTERS = {
  sandrone: {name: '桑多涅', note: '摄像头跟随面部、身体、双手',
             pages: {studio: [PLAYER_DIR, 'index.html', '/'], live: [PLAYER_DIR, 'Live.html', '/live']},
             aspect: +process.env.REMLAB_DESKTOP_ASPECT || 1.25, box: [0.245, 0.077, 0.762, 1]},
  columbina: {name: '哥伦比娅', note: '摄像头跟随面部、身体、双手 · 点头顶扇翅膀',
              pages: {studio: [SITE_DIR, 'columbina/index.html', '/columbina/'], live: [SITE_DIR, 'columbina/index.html', '/columbina/']},
              aspect: 0.9, box: [0.1, 0.06, 0.94, 1]}
};
const ROUTES = Object.entries(CHARACTERS).flatMap(([id, c]) => Object.entries(c.pages).map(([m, [dir, file, route]]) => ({id, m, dir, file, route})));
// A character whose page has not been built (哥伦比娅 from the repository
// before tools/prepare-columbina.py) is listed but cannot be picked.
const available = id => Object.values(CHARACTERS[id].pages).every(([dir, file]) => fs.existsSync(path.join(dir, file)));
// Where the app keeps settings and Chromium's caches:
// - a 「REM Lab Studio 数据」 folder next to REM Lab Studio.app, if there is
//   one: a portable copy, e.g. on an external drive, writes nothing to the
//   Mac's own disk. A copy set up before the rename has 「桑多涅数据」
//   there instead, which is used the same way;
// - otherwise (installed from the DMG into Applications) the usual
//   ~/Library/Application Support/REM Lab Studio, which takes over
//   ~/Library/Application Support/桑多涅 the first time (the name until 0.2).
//   On Windows the folder goes next to REM Lab Studio.exe, and without it the
//   settings are in %APPDATA%\REM Lab Studio;
// - from the repository: 06_Desktop/.data; the self-check: check/data;
//   REMLAB_DESKTOP_DATA overrides all of these.
// On a removable volume macOS first asks whether the app may use its files
// (again after every ad-hoc rebuild); the first access waits for the answer.
// A portable folder that cannot be used (access refused) never falls back to
// ~/Library: she runs once from a throwaway folder in the system's
// temporary space and says how to allow access.
const APP_NAME = 'REM Lab Studio', OLD_NAME = '桑多涅';
// The folder the app sits in: the .app is three levels above its executable.
const APP_FOLDER = path.dirname(WIN ? process.execPath : path.resolve(process.execPath, '../../..'));
const BESIDE = [`${APP_NAME} 数据`, `${OLD_NAME}数据`].map(name => path.join(APP_FOLDER, name));
let dataError = null;
function portableFolder() {
  for (const dir of BESIDE) {
    try { if (fs.statSync(dir).isDirectory()) return dir; }
    catch (err) { if (err.code !== 'ENOENT') { dataError = err; return dir; } }
  }
  return null;
}
const DATA_DIR = process.env.REMLAB_DESKTOP_DATA || (SELF_CHECK ? path.join(CHECK_DIR, 'data') :
  PACKAGED ? portableFolder() : path.join(__dirname, '.data'));
let dataDir = DATA_DIR;
if (DATA_DIR && !dataError) {
  try {
    fs.mkdirSync(DATA_DIR, {recursive: true});
    fs.accessSync(DATA_DIR, fs.constants.W_OK);
    // Windows says yes to every folder here; only writing shows it.
    if (WIN) {
      const probe = path.join(DATA_DIR, `.write-test-${process.pid}`);
      fs.writeFileSync(probe, ''); fs.rmSync(probe, {force: true});
    }
  } catch (err) { dataError = err; }
}
if (dataError) {
  const tmp = require('node:os').tmpdir(), name = 'remlab-studio-';
  // What an earlier such run could not remove (see 'quit' below).
  for (const old of fs.readdirSync(tmp).filter(f => f.startsWith(name))) {
    const dir = path.join(tmp, old);
    try { if (Date.now() - fs.statSync(dir).mtimeMs > 7 * 864e5) fs.rmSync(dir, {recursive: true, force: true}); } catch { /* next time */ }
  }
  dataDir = fs.mkdtempSync(path.join(tmp, name));
}
// Settings saved under the old name move to the new one, once (Electron names
// the folder after productName).
if (PACKAGED && !dataDir) {
  const appData = app.getPath('appData'), now = path.join(appData, APP_NAME), old = path.join(appData, OLD_NAME);
  try { if (!fs.existsSync(now) && fs.statSync(old).isDirectory()) fs.renameSync(old, now); } catch { /* nothing to take over */ }
}
if (dataDir) {
  app.setPath('userData', dataDir);
  app.setPath('sessionData', dataDir);
  app.setPath('crashDumps', path.join(dataDir, 'Crashpad'));
  app.setAppLogsPath(path.join(dataDir, 'logs'));
}
// Windows does not remove files that are still open, as the cache is here.
if (dataError) app.on('quit', () => { try { fs.rmSync(dataDir, {recursive: true, force: true}); } catch { /* a later run removes it */ } });
// Names the login item in the registry too; the uninstaller removes it by
// this name (tools/installer.nsi).
if (WIN) app.setAppUserModelId('com.remlab.sandrone-desktop');
const ORIGIN = 'remlab://app';

// The player frames 1240 model units vertically, centred on x = 481. Measured
// over every 10th dance frame the character spans x −260 to 1169 (the stills
// alone −111 to 1030), so 1.25 (±775) keeps the dance inside the window. The
// empty sides cost nothing: clicks pass through transparent pixels.
const SIZES = [['small', '小', 360], ['medium', '中', 480], ['large', '大', 640]];
const MIN_HEIGHT = 240, MAX_HEIGHT = 1200;
// Dance frames the self-check fits in the window (camera-driven arms reach as far).
const STILLS = [[634, '双手垂下（平时）'], [61, '横扫'], [90, '抬臂'], [132, '比 V'], [153, '屈肘'], [239, '点指'], [317, '贴脸'], [419, '双拳'], [495, '张手'], [598, '收拳']];
const RATES = [['auto', '自动（闲置 30，互动 60）'], ['60', '60 帧'], ['30', '30 帧']];
// Toolbar window: a 56 px capsule 254 px from its left edge and 14 from its
// top, with room on both sides for the button names and the settings panel
// (bar/bar.css uses the same numbers). The capsule stands 22 px beside her,
// on the side with room for the panel; names and panel open away from her.
const BAR = {width: 564, height: 440, capLeft: 254, capsule: 56, inset: 14, panel: 236, gap: 10, space: 22, top: 0.10};

protocol.registerSchemesAsPrivileged([{scheme: 'remlab', privileges: {standard: true, secure: true, supportFetchAPI: true}}]);
// Voice lines start from the toolbar, which is not a gesture inside the page.
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
// Windows: once another window has covered her completely, Chromium puts away
// the part of her window that takes the clicks, and it does not come back when
// she is uncovered (electron/electron#56379). She is drawn all the time
// anyway, so it need not look. For the same reason never hide() her there.
if (WIN) app.commandLine.appendSwitch('disable-features', 'CalculateNativeWinOcclusion');
if (FAKE_CAMERA) {
  app.commandLine.appendSwitch('use-fake-device-for-media-stream');
  app.commandLine.appendSwitch('use-file-for-fake-video-capture', FAKE_CAMERA);
}
// Opened while it already runs: that copy hears of it ('second-instance'), and
// this one quits. Electron only gets to that once it has started and has
// nothing left to do, so nothing may be started here (whenReady below).
const SECOND = !SELF_CHECK && !app.requestSingleInstanceLock();
if (SECOND) app.quit();

let win = null, bar = null, tray = null, store = null;
// wind: the players' wind in her hair, ribbons and skirt (on, as in the
// players; the settings can turn it off). character: who is on the desktop.
let settings = {character: 'sandrone', height: 480, rate: 'auto', top: true, wind: true, locked: false, x: null, y: null, wide: false};
let page = {tracking: false,
            camera: {available: false, running: false, starting: false, error: '', text: '', detail: ''}, wide: false};
// over: the page says the pointer is on her, since overAt.
let over = false, overAt = 0, drawn = false, interactive = false, drag = null, menuOpen = false, watchdog = null;
// The pointer is on the capsule or the open settings panel; the panel is open
// (the toolbar then stays where it is, so a slider being dragged does not run
// away from the pointer when she changes size).
let barHover = false, panelOpen = false, barSide = '';
let mode = 'studio', switching = false, pendingCamera = false, checking = false;

// ---------------------------------------------------------------- settings
function loadSettings() {
  store = path.join(app.getPath('userData'), 'desktop.json');
  // Tests can start with a given character.
  const start = process.env.REMLAB_DESKTOP_CHARACTER;
  if (start && CHARACTERS[start] && available(start)) { settings.character = start; herBox = [...cur().box]; }
  if (SELF_CHECK) return;
  try { Object.assign(settings, JSON.parse(fs.readFileSync(store, 'utf8'))); } catch {}
  const preset = SIZES.find(([id]) => id === settings.size);   // older files stored a preset name
  if (preset) settings.height = preset[2];
  delete settings.size;
  settings.height = clampHeight(settings.height);
  if (!RATES.some(([id]) => id === settings.rate)) settings.rate = 'auto';
  settings.wide = !!settings.wide;
  settings.wind = settings.wind !== false;
  if (start && CHARACTERS[start] && available(start)) settings.character = start;
  if (!CHARACTERS[settings.character] || !available(settings.character)) settings.character = 'sandrone';
  herBox = [...cur().box];
}
const cur = () => CHARACTERS[settings.character];
function saveSettings() {
  if (SELF_CHECK) return;
  try { fs.writeFileSync(store, JSON.stringify(settings, null, 1)); } catch {}
}

// ---------------------------------------------------------------- geometry
function clampHeight(h) {
  const room = screen.getPrimaryDisplay().workArea.height;
  return Math.round(Math.min(Math.max(+h || 480, MIN_HEIGHT), MAX_HEIGHT, room));
}
function sizeOf(height, c = cur()) {
  return {width: Math.round(height * c.aspect), height};
}
// Where she is inside the window, as fractions of its size [left, top, right,
// bottom]: the window's sides are empty. This is the standing pose; the page
// measures the frame actually drawn whenever a drag starts.
let herBox = [...CHARACTERS.sandrone.box];
// Screen edges are worked out from her, not from the window: her head can
// reach just under the menu bar, and at least about a third of her stays on
// the display her middle is over (also when a monitor has been unplugged).
function fit(b, box = herBox) {
  const l = b.width * box[0], t = b.height * box[1], r = b.width * box[2], bottom = b.height * box[3];
  const bw = r - l, bh = bottom - t;
  const area = screen.getDisplayNearestPoint({x: Math.round(b.x + (l + r) / 2), y: Math.round(b.y + (t + bottom) / 2)}).workArea;
  const keepW = Math.min(bw, Math.max(60, bw * 0.35)), keepH = Math.min(bh, Math.max(80, bh * 0.35));
  return {
    ...b,
    x: Math.round(Math.min(Math.max(b.x, area.x + keepW - r), area.x + area.width - keepW - l)),
    y: Math.round(Math.min(Math.max(b.y, area.y - t), area.y + area.height - keepH - t))
  };
}
function homeBounds() {
  const {width, height} = sizeOf(settings.height), area = screen.getPrimaryDisplay().workArea;
  return {x: area.x + area.width - width - 40, y: area.y + area.height - height, width, height};
}
function initialBounds() {
  const {width, height} = sizeOf(settings.height);
  if (settings.x === null || settings.y === null) return homeBounds();
  return fit({x: settings.x, y: settings.y, width, height});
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
// Changes to a page's own code for the desktop, each of which must match
// exactly once (a rebuilt page that no longer matches fails to load, and the
// self-check with it). 哥伦比娅 left alone slowly sways her head on the
// website; on the desktop she stands still like 桑多涅 unless you or the
// camera move her (her eyes still follow the pointer and she blinks).
const PAGE_CHANGES = {
  columbina: [['const idle=reduced||manual?0:smooth((t-lastControl-2.1)/1.25);', 'const idle=0;']]
};
// Read on every load: the pages are 1–60 MB and only one is open at a time.
function playerHtml({id, dir, file}) {
  let source = fs.readFileSync(path.join(dir, file), 'utf8');
  for (const [from, to] of PAGE_CHANGES[id] || []) {
    const at = source.indexOf(from);
    if (at < 0 || source.indexOf(from, at + 1) >= 0) throw new Error(`${file} 的代码和桌面版预期的不一致：${from}`);
    source = source.slice(0, at) + to + source.slice(at + from.length);
  }
  const open = source.indexOf('<head>') + '<head>'.length, close = source.indexOf('</head>');
  if (open < 6 || close < open) throw new Error(file + ' 里找不到 <head>');
  // What the page needs before its first frame: who she is, whether the
  // wind blows, and (桑多涅) the body placement of every dance frame.
  const desk = {character: id, wind: settings.wind, ...(id === 'sandrone' ? {roots: bodyRoots(source)} : {}),
                ...(process.env.REMLAB_DESKTOP_TRACE ? {trace: true} : {})};
  return source.slice(0, open) +
    `\n<script>window.__desk0=${JSON.stringify(desk)}</script>` +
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
  '/bar/bar.css': ['bar/bar.css', 'text/css; charset=utf-8'],
  ...Object.fromEntries(Object.keys(CHARACTERS).map(id => [`/assets/avatar-${id}.png`, [`assets/avatar-${id}.png`, 'image/png']]))
};
function serve(request) {
  const url = new URL(request.url);
  if (url.host !== 'app') return new Response('', {status: 404});
  const route = ROUTES.find(r => r.id === settings.character && r.route === url.pathname);
  if (route) {
    try { return new Response(playerHtml(route), {headers: {'content-type': 'text/html; charset=utf-8'}}); }
    catch (err) {
      console.error(err);
      return new Response(`<meta charset="utf-8"><p style="font:14px system-ui;color:#c00;background:#fff">${String(err.message).replace(/</g, '&lt;')}</p>`,
                          {status: 500, headers: {'content-type': 'text/html; charset=utf-8'}});
    }
  }
  // 哥伦比娅's model and recognition files (name-hash.bin beside her page).
  const asset = /^\/([a-z]+-[0-9a-f]{16}\.bin)$/.exec(url.pathname);
  if (asset && fs.existsSync(path.join(SITE_DIR, asset[1])))
    return new Response(fs.readFileSync(path.join(SITE_DIR, asset[1])), {headers: {'content-type': 'application/octet-stream'}});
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

// Both windows float without ever becoming the active window: dragging her or
// pressing a toolbar button never takes focus from the app you are typing in.
// macOS: a non-activating panel, which can also be over full-screen apps and
// takes the first click. Windows: a window that cannot be activated, kept out
// of Alt+Tab, without the system's frame, shadow and rounded corners.
const FLOATING = WIN ? {type: 'toolbar', focusable: false, thickFrame: false, roundedCorners: false}
                     : {type: 'panel', acceptFirstMouse: true};
// How high "always on top" is: on macOS over other windows, under the Dock. On
// Windows the levels below 'pop-up-menu' put the window behind the taskbar,
// and that drops it from the top altogether while the taskbar itself is not
// there (a full-screen video or game), so she uses the plain topmost level.
const TOP = WIN ? 'pop-up-menu' : 'floating';

function createWindow() {
  win = new BrowserWindow({
    ...initialBounds(),
    show: false, frame: false, transparent: true, hasShadow: false, backgroundColor: '#00000000',
    resizable: false, maximizable: false, minimizable: false, fullscreenable: false,
    ...FLOATING,
    // Without this macOS keeps the window's top edge under the menu bar, and
    // her head (which starts lower down in the window) could not go up there.
    enableLargerThanScreen: true,
    skipTaskbar: true, alwaysOnTop: settings.top, title: cur().name,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true, sandbox: true, nodeIntegration: false,
      backgroundThrottling: false, spellcheck: false
    }
  });
  // At 125 % and the like a new Windows window comes out a few points too large.
  if (WIN) win.setBounds(initialBounds());
  // Windows keeps a white ground behind her for good when she is not on top as
  // she is first shown. So she opens on top, and takes the level chosen in the
  // settings once she has been drawn ('ready').
  win.setAlwaysOnTop(WIN || settings.top, TOP);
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
  win.on('move', () => { if (bar?.isVisible()) placeBar(); });
  win.on('resize', () => { if (bar?.isVisible()) placeBar(); });
  win.on('closed', () => { win = null; if (WIN) bar?.destroy(); });
  load('studio');
}
// Load the character's page for a mode. 哥伦比娅 has one page for both:
// changing mode there does not reload, the page turns its camera on or off.
let loaded = '';
function load(m) {
  const url = ORIGIN + cur().pages[m][2], same = url === loaded;
  mode = m;
  if (same) { barState(); return false; }
  loaded = url; switching = true;
  setInteractive(false);
  barState();
  win.loadURL(url);
  return true;
}
// Switch character. Her feet stay where they were: same height and bottom,
// same middle; the width follows the new character. The camera goes off.
function setCharacter(id) {
  if (!CHARACTERS[id] || id === settings.character || !win || switching || !available(id)) return;
  pendingCamera = false;
  if (mode === 'live') send({type: 'camera', on: false});
  const b = herWindow(), middle = b.x + b.width * (herBox[0] + herBox[2]) / 2;
  settings.character = id;
  herBox = [...cur().box];
  const {width, height} = sizeOf(b.height);
  win.setBounds(fit({x: Math.round(middle - width * (herBox[0] + herBox[2]) / 2), y: b.y + b.height - height, width, height}));
  win.setTitle(cur().name);
  if (tray) tray.setToolTip(cur().name);
  remember();
  load('studio');
}

function createBar() {
  bar = new BrowserWindow({
    width: BAR.width, height: BAR.height, show: false,
    // On macOS her child window. Not on Windows: with a child on top of all
    // windows, switching her own always-on-top off and on again can fail.
    ...(WIN ? {} : {parent: win}),
    frame: false, resizable: false, movable: false, minimizable: false, maximizable: false, fullscreenable: false,
    ...FLOATING, skipTaskbar: true,
    // The capsule draws its own glass and shadow; the window is transparent.
    transparent: true, hasShadow: false, backgroundColor: '#00000000',
    webPreferences: {
      preload: path.join(__dirname, 'bar', 'preload.js'),
      contextIsolation: true, sandbox: true, nodeIntegration: false, spellcheck: false
    }
  });
  bar.setAlwaysOnTop(true, TOP, 1);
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
// The capsule stands beside her, measured from her outline (herBox), on her
// right if the panel fits there, else on her left, else where there is more
// room; kept on screen. The side is chosen when the toolbar appears and kept
// while it shows, so it does not jump across her.
function placeBar(chooseSide = false) {
  if (!bar || !win || panelOpen) return;
  const b = win.getBounds(), area = screen.getDisplayMatching(b).workArea, left = BAR.capLeft;
  const herL = b.x + b.width * herBox[0], herR = b.x + b.width * herBox[2];
  if (chooseSide || !barSide) {
    const need = BAR.space + BAR.capsule + BAR.gap + BAR.panel + 4;
    const roomR = area.x + area.width - herR, roomL = herL - area.x;
    const side = roomR >= need ? 'right' : roomL >= need ? 'left' : roomR >= roomL ? 'right' : 'left';
    if (side !== barSide) bar.webContents.send('side', barSide = side);
  }
  const capX = barSide === 'right' ? herR + BAR.space : herL - BAR.space - BAR.capsule;
  let x = Math.round(capX) - left, y = Math.round(b.y + b.height * BAR.top) - BAR.inset;
  x = Math.min(Math.max(x, area.x + 4 - left), area.x + area.width - 4 - left - BAR.capsule);
  y = Math.min(Math.max(y, area.y + 4 - BAR.inset), area.y + area.height - BAR.height + BAR.inset);
  bar.setBounds({x, y, width: BAR.width, height: BAR.height});
}
let barWanted = 0;
function updateBar(now, cursor) {
  if (!bar || !win) return;
  const onBar = bar.isVisible() && barHover;
  // A missed mouseleave must not keep the toolbar there.
  if (onBar && cursor && !inside(cursor, bar.getBounds())) bar.webContents.send('left');
  // Out of the way while she is being dragged; back once she is put down.
  if (drag) return hideBar();
  // Not always on top, she may be under another window, and on Windows she
  // hears of the pointer there too. She then takes the mouse and Windows
  // tells her at once that it is not on her: wait until she has kept it.
  const onHer = over && (!WIN || settings.top || now - overAt > 200);
  const want = onBar || onHer || menuOpen || page.camera.starting;
  if (want) {
    barWanted = now;
    if (!bar.isVisible()) { placeBar(true); bar.showInactive(); raiseBar(); bar.webContents.send('show', true); }
  } else if (now - barWanted > 1200) hideBar();
}
// Not a child window on Windows, the toolbar has to be put above her itself.
function raiseBar() { if (WIN && bar?.isVisible()) bar.moveTop(); }
function hideBar() {
  if (!bar || bar.isDestroyed() || !bar.isVisible()) return;
  bar.webContents.send('show', false);
  barMouse(false);
  barHover = panelOpen = false;
  bar.hide();
}
// What the settings panel shows. The login item is read once and after
// each change (asking the system is not free).
let loginOn = null;
function prefs() {
  if (loginOn === null && PACKAGED && !SELF_CHECK) loginOn = app.getLoginItemSettings().openAtLogin;
  return {height: settings.height, min: MIN_HEIGHT, max: clampHeight(1e9), sizes: SIZES.map(([, label, h]) => [label, h]),
          rate: settings.rate, top: settings.top, wind: settings.wind, login: PACKAGED ? !!loginOn : null};
}
function barState() {
  if (!bar || bar.isDestroyed()) return;
  // While the page reloads, its last report is stale.
  const camera = switching ? {...page.camera, available: false, running: false, starting: mode === 'live', error: '', text: ''} : page.camera;
  bar.webContents.send('state', {...page, camera, mode, switching, locked: settings.locked, prefs: prefs(),
    character: settings.character, characters: Object.entries(CHARACTERS).map(([id, c]) => ({id, name: c.name, note: available(id) ? c.note : '还没生成：运行 python3 tools/prepare-columbina.py', available: available(id)}))});
}

// ---------------------------------------------------------------- camera
// On: ask macOS for the camera if needed (Windows has no such question, only a
// setting that turns the camera off for all desktop apps), switch to the live
// page and start.
// Off: stop and switch back to the dance page (哥伦比娅: stop).
async function setCamera(on) {
  if (!on) {
    pendingCamera = false;
    if (mode === 'live') {
      send({type: 'camera', on: false});
      // 哥伦比娅 stays on her page: back to the standard framing.
      if (!load('studio')) send({type: 'wide', on: false});
    }
    return;
  }
  if (!FAKE_CAMERA) {
    let status = systemPreferences.getMediaAccessStatus('camera');
    if (!WIN && status === 'not-determined') status = (await systemPreferences.askForMediaAccess('camera')) ? 'granted' : 'denied';
    if (WIN ? ['denied', 'restricted'].includes(status) : status !== 'granted') {
      const {response} = await dialog.showMessageBox({
        type: 'info', buttons: [WIN ? '打开设置' : '打开系统设置', '取消'], defaultId: 0, cancelId: 1, noLink: true,
        message: `${APP_NAME} 还没有摄像头权限`,
        detail: (WIN ? '到「设置 › 隐私和安全性 › 摄像头」里打开「摄像头访问」和「让桌面应用访问你的摄像头」后，再点一次摄像头按钮。'
                     : '到「系统设置 › 隐私与安全性 › 摄像头」里打开后，再点一次摄像头按钮。') + '画面只在本机识别，不会上传。'
      });
      if (response === 0) shell.openExternal(WIN ? 'ms-settings:privacy-webcam' : 'x-apple.systempreferences:com.apple.preference.security?Privacy_Camera');
      return;
    }
  }
  // 桑多涅's camera page loads first; 哥伦比娅's page is already there.
  const reloads = mode !== 'live' && load('live');
  if (!reloads && !switching) { send({type: 'wide', on: settings.wide}); send({type: 'camera', on: true}); }
  else pendingCamera = true;   // started when the page is ready
}

// ---------------------------------------------------------------- menus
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
      label, type: 'radio', checked: settings.rate === id, click: () => { setRate(id); barState(); }
    }))},
    {label: '始终置顶', type: 'checkbox', checked: settings.top, click: () => { setTop(!settings.top); barState(); }},
    {label: '风吹动头发和衣摆', type: 'checkbox', checked: settings.wind, click: () => { setWind(!settings.wind); barState(); }},
    {label: '锁定：整个人物点击穿透', type: 'checkbox', checked: settings.locked, click: toggleLock},
    {label: '回到屏幕右下角', click: () => { win.setBounds(homeBounds()); remember(); }},
    // Only the packaged app can register itself as a login item.
    ...(PACKAGED ? [{label: '登录时自动打开', type: 'checkbox', checked: app.getLoginItemSettings().openAtLogin,
                           click: item => { app.setLoginItemSettings({openAtLogin: item.checked}); loginOn = item.checked; barState(); }}] : []),
    {type: 'separator'},
    {label: `退出 ${APP_NAME}`, role: 'quit'}
  ];
}
function fullMenu() {
  const cam = page.camera;
  return [
    {label: cur().name, enabled: false},
    {label: '换角色', submenu: Object.entries(CHARACTERS).map(([id, c]) => ({
      label: c.name, type: 'radio', checked: id === settings.character, enabled: !switching && available(id), click: () => setCharacter(id)
    }))},
    {type: 'separator'},
    {label: mode === 'live' ? '关闭摄像头' : '开启摄像头（面部、身体、双手）', enabled: !switching, click: () => setCamera(mode !== 'live')},
    {label: '重新校准', enabled: cam.running, click: () => send({type: 'calibrate'})},
    ...(mode === 'live' ? [{label: '双臂全景（给张开、举高的手留空间）', type: 'checkbox', checked: page.wide, enabled: !switching, click: () => setOption('wide', !page.wide)}] : []),
    {type: 'separator'},
    ...moreMenu()
  ];
}
// The menu at the pointer. On Windows it is shown through the notification-area
// icon, which can be the active window for a moment: a menu opened from a
// window that cannot be would not close when you click elsewhere. The icon does
// not keep the menu alive, so it is kept here until the next one.
let trayMenu = null;
function popup(template, window) {
  const menu = Menu.buildFromTemplate(template);
  if (WIN && tray) {
    menu.on('menu-will-show', () => { menuOpen = true; TRACE('menu shown'); });
    menu.on('menu-will-close', () => { menuOpen = false; TRACE('menu closed'); });
    TRACE('menu');
    tray.popUpContextMenu(trayMenu = menu);
    return;
  }
  menuOpen = true;
  menu.popup({window, callback: () => { menuOpen = false; }});
}
// Windows makes the icon's menu when it is clicked (createTray).
function refreshTray() {
  if (tray && !WIN) tray.setContextMenu(Menu.buildFromTemplate(fullMenu()));
}
function toggleLock() {
  settings.locked = !settings.locked;
  saveSettings(); setInteractive(over); refreshTray(); barState();
}
// Her window. At display scales like 125 % Windows reports a size up to a few
// points too large; setting that again and again would make her grow. Her
// height is known, so use that when the two all but agree.
function herWindow() {
  const b = win.getBounds(), size = sizeOf(settings.height), near = WIN ? 6 : 2;
  return Math.abs(b.height - size.height) <= near && Math.abs(b.width - size.width) <= near ? {...b, ...size} : b;
}
function resize(h, save = true) {
  const b = herWindow(), {width, height} = sizeOf(clampHeight(h));
  settings.height = height;
  // Keep the feet where they were.
  if (height !== b.height) win.setBounds(fit({x: Math.round(b.x + b.width / 2 - width / 2), y: b.y + b.height - height, width, height}));
  if (save) remember();
}
function setRate(id) { settings.rate = id; saveSettings(); send({type: 'rate', value: id}); }
function setTop(on) { settings.top = on; saveSettings(); win.setAlwaysOnTop(on, TOP); raiseBar(); }
function setWind(on) { settings.wind = on; saveSettings(); send({type: 'wind', on}); }
// Wheel or pinch: scale about the pointer, so the spot under it stays put.
let zoomSave = null;
function zoom(factor, sx, sy) {
  const b = herWindow(), {width, height} = sizeOf(clampHeight(b.height * factor));
  if (height === b.height) return;
  const kx = width / b.width, ky = height / b.height;
  win.setBounds({x: Math.round(sx - (sx - b.x) * kx), y: Math.round(sy - (sy - b.y) * ky), width, height});
  settings.height = height;
  clearTimeout(zoomSave);
  zoomSave = setTimeout(() => { win.setBounds(fit(herWindow())); remember(); }, 400);
}
function remember() {
  const b = win.getBounds();
  settings.x = b.x; settings.y = b.y;
  saveSettings(); refreshTray(); barState();
}
// macOS recolours a template image for its menu bar. Windows does not: a white
// moon for a dark taskbar, a dark one for a light taskbar.
function trayIcon() {
  if (WIN) return path.join(__dirname, 'assets', nativeTheme.shouldUseDarkColorsForSystemIntegratedUI ? 'tray-white.ico' : 'tray-dark.ico');
  const icon = nativeImage.createFromPath(path.join(__dirname, 'assets', 'trayTemplate.png'));
  icon.setTemplateImage(true);
  return icon;
}
function createTray() {
  tray = new Tray(trayIcon());
  if (WIN) {
    nativeTheme.on('updated', () => tray.setImage(trayIcon()));
    for (const click of ['click', 'right-click']) tray.on(click, () => popup(fullMenu()));
  }
  tray.setToolTip(cur().name);
  refreshTray();
}

// ---------------------------------------------------------------- messages
// Every message must come from our own page in the expected window.
const from = (event, w) => w && event.sender === w.webContents && event.senderFrame?.url.startsWith(ORIGIN + '/');
const num = v => typeof v === 'number' && Number.isFinite(v);
const TRACE = process.env.REMLAB_DESKTOP_TRACE ? (...a) => console.log('[trace]', Date.now(), ...a) : () => {};

ipcMain.on('interactive', (e, value) => {
  if (!from(e, win)) return;
  over = !!value; overAt = Date.now(); TRACE('interactive', over);
  if (!drag) setInteractive(over);
});
// Dragging her. The page's pointer events say when to move; where to comes
// from the real pointer, because the page's screenX is worked out from where
// the page last heard the window was and lags while it moves, which made her
// shake. Edges apply during the drag, so nothing jumps on release. The
// self-check moves no real pointer: it says where its pretend pointer is.
let testPointer = null;
const pointer = (x, y) => SELF_CHECK ? (testPointer || {x, y}) : screen.getCursorScreenPoint();
function dragTo({x, y}) {
  const b = fit({...drag.size, x: Math.round(x - drag.dx), y: Math.round(y - drag.dy)}, drag.box), [wx, wy] = win.getPosition();
  // Windows: position and size together, always the size she was picked up
  // with. It drifts otherwise (see herWindow), and a second display with
  // another scale changes it on the way.
  if (WIN) win.setBounds(b);
  else if (b.x !== wx || b.y !== wy) win.setPosition(b.x, b.y);
  TRACE('drag-move', x, y, [b.x, b.y], win.getBounds());
}
ipcMain.on('drag-start', (e, x, y, box, grabX, grabY) => {
  if (!from(e, win) || !num(x) || !num(y)) return;
  const p = pointer(x, y), [wx, wy] = win.getPosition(), [w, h] = win.getSize(), c = win.getContentBounds();
  // Her box in window points, measured by the page from the frame drawn now.
  if (Array.isArray(box) && box.length === 4 && box.every(num) && box[2] - box[0] > 20 && box[3] - box[1] > 20 &&
      box[0] > -2 && box[1] > -2 && box[2] < w + 2 && box[3] < h + 2)
    herBox = [box[0] / w, box[1] / h, box[2] / w, box[3] / h];
  // The point of her that was grabbed, in window points, from the press
  // itself. The pointer is read only when this message arrives: if the page
  // was slow to handle the press it has moved on by then, and taking it as
  // the grab point made her slip under the pointer and follow only the rest
  // of the drag.
  const grabbed = num(grabX) && num(grabY) && grabX >= 0 && grabY >= 0 && grabX <= c.width && grabY <= c.height;
  const {width, height} = herWindow();
  drag = {...(grabbed ? {dx: c.x - wx + grabX, dy: c.y - wy + grabY} : {dx: p.x - wx, dy: p.y - wy}), box: herBox, size: {width, height}};
  TRACE('drag-start', p.x, p.y, wx, wy, grabbed ? [grabX, grabY] : null, herBox.map(v => +v.toFixed(3)));
  setInteractive(true);
  hideBar();
  // Catch up with a pointer that has already moved.
  if (Math.round(p.x - drag.dx) !== wx || Math.round(p.y - drag.dy) !== wy) dragTo(p);
});
ipcMain.on('drag-move', (e, x, y) => {
  if (from(e, win) && drag && num(x) && num(y)) dragTo(pointer(x, y));
});
ipcMain.on('drag-end', (e, x, y) => {
  if (!from(e, win) || !drag) return;
  if (num(x) && num(y)) dragTo(pointer(x, y));
  drag = null; TRACE('drag-end', win.getBounds());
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
    tracking: !!s.tracking,
    camera: {available: !!c.available, running: !!c.running, starting: !!c.starting, error: String(c.error || '').slice(0, 80),
             text: String(c.text || '').slice(0, 80), detail: String(c.detail || '').slice(0, 120)},
    wide: !!s.wide
  };
  refreshTray(); barState();
});
ipcMain.on('ready', e => {
  if (!from(e, win)) return;
  if (WIN && !drawn) {
    drawn = true;
    if (!settings.top) setTimeout(() => { if (win) win.setAlwaysOnTop(settings.top, TOP); }, 500);
  }
  switching = false;
  send({type: 'rate', value: settings.rate});
  send({type: 'wind', on: settings.wind, now: true});
  if (mode === 'live') {
    send({type: 'wide', on: settings.wide});
    if (pendingCamera) { pendingCamera = false; send({type: 'camera', on: true}); }
  }
  barState();
  clearTimeout(watchdog);
  if (SELF_CHECK && !checking) {
    checking = true;
    require(process.env.REMLAB_DESKTOP_PROBE || './self-check.js').run({
      win, bar: () => bar, dir: CHECK_DIR, pointerAt: p => { testPointer = p; }, herBox: () => herBox, quitAsked: () => quitAsked, sizes: SIZES, sizeOf, stills: STILLS, aspect: () => cur().aspect, character: () => settings.character, setCharacter, characters: Object.keys(CHARACTERS),
      isInteractive: () => interactive, barKept: () => ({over, barHover, panelOpen, menuOpen, drag: !!drag, starting: page.camera.starting, since: Date.now() - barWanted}), camera: setCamera, fakeCamera: !!FAKE_CAMERA, mode: () => mode
    }).catch(err => { console.error(err); app.exit(1); });
  }
});

// Toolbar buttons.
ipcMain.on('bar-ready', e => { if (from(e, bar)) barState(); });
ipcMain.on('bar-interactive', (e, on) => { if (from(e, bar)) { barHover = !!on; barMouse(barHover); } });
let quitAsked = 0;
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
    case 'lock': toggleLock(); break;
    case 'quit': quitAsked++; if (!SELF_CHECK) app.quit(); break;
  }
});
ipcMain.on('bar-set', (e, name, value) => {
  if (!from(e, bar)) return;
  switch (name) {
    case 'size': if (num(value)) resize(value, false); break;      // while the slider moves
    case 'size-done': if (num(value)) resize(value, true); break;  // released: saved
    case 'rate': if (RATES.some(([id]) => id === value)) setRate(value); break;
    case 'top': setTop(!!value); break;
    case 'wind': setWind(!!value); break;
    case 'character': setCharacter(value); break;
    case 'login':
      if (PACKAGED && !SELF_CHECK) { app.setLoginItemSettings({openAtLogin: !!value}); loginOn = app.getLoginItemSettings().openAtLogin; }
      break;
    case 'home': win.setBounds(homeBounds()); remember(); break;
  }
  barState();
});
ipcMain.on('bar-panel', (e, on) => {
  if (!from(e, bar)) return;
  panelOpen = !!on;
  if (!panelOpen) placeBar();   // she may have changed size meanwhile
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
      if (over) { over = false; setInteractive(false); win.webContents.send('left'); }
      if (now - movedAt < 2500) win.webContents.send('cursor', p.x - b.x, p.y - b.y);
    }
  }
  updateBar(now, p);
}

app.whenReady().then(() => {
  if (SECOND) return;
  if (dataError && !SELF_CHECK) {
    const why = `（${dataError.code || dataError.message}）`;
    if (WIN) dialog.showMessageBoxSync({
      type: 'warning', buttons: ['继续'], message: `${APP_NAME} 没能存设置`,
      detail: `设置和缓存存在「${DATA_DIR}」，这个文件夹现在写不进去。这次先不保存；换一个能写的位置，或者删掉这个文件夹（设置改存在当前用户的 AppData 里），再重新打开。\n\n${why}`
    });
    const choice = WIN ? 1 : dialog.showMessageBoxSync({
      type: 'warning', buttons: ['打开系统设置', '这次先不保存，继续'], defaultId: 0, cancelId: 1,
      message: `${APP_NAME} 没能在移动硬盘上存设置`,
      detail: `设置和缓存存在「${DATA_DIR}」，需要允许 ${APP_NAME} 访问可移除的宗卷：系统设置 → 隐私与安全性 → 文件与文件夹 → ${APP_NAME}。允许后重新打开。\n\n${why}`
    });
    if (choice === 0) { shell.openExternal('x-apple.systempreferences:com.apple.preference.security?Privacy_FilesAndFolders'); app.quit(); return; }
  }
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
app.on('second-instance', () => {
  if (!win) return;
  win.showInactive();
  // On macOS that brings her to the front. Windows leaves a window that is
  // already showing under the others: on top for a moment, and she is above
  // them, without taking the focus.
  if (WIN && !settings.top) { win.setAlwaysOnTop(true, TOP); win.setAlwaysOnTop(false); }
});
app.on('window-all-closed', () => app.quit());
