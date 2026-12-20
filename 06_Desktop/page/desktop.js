// Injected first into the player's <head> by the desktop shell. It runs before
// the player's own scripts, so it can keep the WebGL frame readable and cap
// the frame rate. Once the player is ready it routes the mouse:
//   transparent pixel -> the click passes through to the desktop
//   a glove           -> the player moves the hand (unchanged)
//   the head          -> the player turns the head (unchanged)
//   anything else     -> the window follows the pointer
// Holding Option (Alt) always moves the window. Right click opens the menu.
(() => {
'use strict';
const desk = window.desk;
if (!desk) return;

// 1. Keep the last drawn frame so a pixel under the pointer can be read back
// between frames. The player draws with premultiplied alpha on a clear
// background, so alpha alone says whether the character covers a pixel.
const getContext = HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext = function(kind, options) {
  if (kind === 'webgl2' || kind === 'webgl') options = {...(options || {}), preserveDrawingBuffer: true};
  return getContext.call(this, kind, options);
};

// 2. Frame cap. All callbacks of one display frame share its timestamp, so
// whole frames are let through or deferred, never single callbacks.
const nativeFrame = window.requestAnimationFrame.bind(window);
let gap = 0, paused = false, opened = -Infinity, frames = 0;
window.requestAnimationFrame = callback => nativeFrame(function step(t) {
  if (t !== opened) {
    if (paused || t - opened < gap - 1) { nativeFrame(step); return; }
    opened = t; frames++;
  }
  callback(t);
});

const SYNTHETIC = 9001;           // pointer id for gaze moves sent from outside the window
const FACE = [483, 410];          // face centre in model units, as in the player
const HEAD = {dy: -40, rx: 185, ry: 215};  // head and hair ellipse around it
const ALPHA = 24;                 // 0–255; below this a pixel counts as empty

const ready = new Promise(done => {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', done, {once: true});
  else done();
});

ready.then(async () => {
  document.documentElement.classList.add('desktop');
  const s = window.Sand, canvas = document.querySelector('#stage canvas');
  if (!s || !canvas) return;
  await s.ready;
  const gl = canvas.getContext('webgl2');

  // Where the head is. Pages with face tracking report the exact body
  // placement and framing of every drawn frame through faceGuide (camera
  // body follow and the wide arm framing included). Otherwise use the dance
  // frame's placement, copied out of the model data by the shell, and the
  // player's standard framing (1240 model units tall).
  const roots = window.__deskRoots;
  let drawn = null;

  // Standing with both hands down: the last frame of the dance page and the
  // only frame of the camera page. The desktop app has no dance, poses,
  // expressions or voice lines: she stands like this unless the camera moves her.
  const REST = roots.length - 1;
  s.play(false);
  s.pose(REST);

  // Wind in her hair, ribbons and skirt: on as in the player unless turned
  // off in the settings (the shell says which before the first frame). Off,
  // calm() holds the cloth on its windless springs whatever the wind value
  // is. Switching eases the wind strength over about a second instead of cutting.
  const FULL_WIND = s.state().wind || 100;
  let windOn = window.__deskWind !== false, windFade = null;
  s.calm(!windOn);
  function setWind(on, now = false) {
    on = !!on;
    if (on === windOn && !windFade) return;
    windOn = on;
    cancelAnimationFrame(windFade); windFade = null;
    if (now) { s.wind(FULL_WIND); s.calm(!on); return; }
    const from = on ? 0 : FULL_WIND, to = on ? FULL_WIND : 0, start = performance.now();
    if (on) { s.wind(0); s.calm(false); }
    const step = t => {
      const f = Math.min(1, (t - start) / 1000), k = f * f * (3 - 2 * f);
      s.wind(from + (to - from) * k);
      if (f < 1) { windFade = nativeFrame(step); return; }
      windFade = null;
      if (!on) { s.calm(true); s.wind(FULL_WIND); }
    };
    windFade = nativeFrame(step);
  }
  if (typeof s.faceGuide === 'function') {
    const set = s.faceGuide;
    let theirs = null;
    const ours = (points, root, crop) => { drawn = {root, crop}; theirs?.(points, root, crop); };
    s.faceGuide = fn => { theirs = typeof fn === 'function' ? fn : null; set(ours); };
    set(ours);
  }
  function framing() {
    if (drawn) return drawn;
    const ratio = canvas.width / canvas.height, h = 1240;
    return {root: roots[Math.min(roots.length - 1, s.state().frame)], crop: [481 - ratio * h / 2, 1130 - h, ratio * h, h]};
  }
  function toModel(clientX, clientY, crop = framing().crop) {
    const r = canvas.getBoundingClientRect();
    return [crop[0] + (clientX - r.left) / r.width * crop[2], crop[1] + (clientY - r.top) / r.height * crop[3]];
  }
  function headCentre(m = framing().root) {
    return [m[0] * FACE[0] + m[3] * FACE[1] + m[6], m[1] * FACE[0] + m[4] * FACE[1] + m[7] + HEAD.dy];
  }
  function inHead(clientX, clientY) {
    const [x, y] = toModel(clientX, clientY), [cx, cy] = headCentre();
    const dx = (x - cx) / HEAD.rx, dy = (y - cy) / HEAD.ry;
    return dx * dx + dy * dy <= 1;
  }

  const pixels = new Uint8Array(5 * 5 * 4);
  function opaqueAt(clientX, clientY) {
    const r = canvas.getBoundingClientRect();
    if (clientX < r.left || clientY < r.top || clientX >= r.right || clientY >= r.bottom) return false;
    const x = Math.floor((clientX - r.left) / r.width * canvas.width);
    const y = Math.floor((r.bottom - clientY) / r.height * canvas.height);
    const x0 = Math.max(0, x - 2), y0 = Math.max(0, y - 2);
    const w = Math.min(canvas.width, x + 3) - x0, h = Math.min(canvas.height, y + 3) - y0;
    const read = gl.getParameter(gl.READ_FRAMEBUFFER_BINDING), pack = gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, null);
    gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
    gl.readPixels(x0, y0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, read);
    gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pack);
    for (let i = 3; i < w * h * 4; i += 4) if (pixels[i] >= ALPHA) return true;
    return false;
  }

  // Her opaque box in window points, from the frame drawn now. The shell
  // keeps her on screen by it, not by the window, whose sides are empty.
  function herBox() {
    const w = canvas.width, h = canvas.height, buf = new Uint8Array(w * h * 4);
    const read = gl.getParameter(gl.READ_FRAMEBUFFER_BINDING), pack = gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, null);
    gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, buf);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, read);
    gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pack);
    let x0 = w, x1 = -1, y0 = h, y1 = -1;
    for (let y = 0; y < h; y += 2) for (let x = 0, row = y * w * 4; x < w; x += 2) {
      if (buf[row + x * 4 + 3] < ALPHA) continue;
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
    }
    if (x1 < 0) return null;
    const r = canvas.getBoundingClientRect();
    // readPixels rows start at the bottom.
    return [r.left + x0 / w * r.width, r.top + (h - 2 - y1) / h * r.height,
            r.left + (x1 + 2) / w * r.width, r.top + (h - y0) / h * r.height];
  }

  const trace = window.__deskTrace ? (...a) => console.log('[desk]', ...a) : () => {};
  for (const type of ['pointerdown', 'pointerup', 'pointercancel', 'lostpointercapture'])
    addEventListener(type, e => trace(type, e.pointerId, e.isPrimary, e.button, Math.round(e.clientX), Math.round(e.clientY), e.screenX, e.screenY, 'holding', holding, 'moving', !!moving), true);

  // Click-through: only opaque pixels take the mouse.
  let interactive = null, holding = false, moving = null, last = null, queued = false, touchedAt = 0;
  function setInteractive(on) {
    if (on !== interactive) { interactive = on; desk.setInteractive(on); }
  }
  function look() {
    queued = false;
    if (holding || !last) return;
    const over = opaqueAt(last.x, last.y);
    setInteractive(over);
    const hand = canvas.classList.contains('target');
    document.documentElement.classList.toggle('desk-head', over && !hand && inHead(last.x, last.y));
    document.documentElement.classList.toggle('desk-body', over && !hand && !inHead(last.x, last.y));
  }
  function track(e) {
    if (e.pointerId === SYNTHETIC) return;
    last = {x: e.clientX, y: e.clientY};
    touchedAt = performance.now();
    if (!queued) { queued = true; nativeFrame(look); }
  }
  addEventListener('pointermove', e => {
    if (moving && e.pointerId === moving.id) {
      e.stopImmediatePropagation();
      desk.dragMove(e.screenX, e.screenY);
      return;
    }
    track(e);
  }, true);
  document.documentElement.addEventListener('mouseleave', () => {
    last = null;
    if (!holding) setInteractive(false);
  });

  addEventListener('pointerdown', e => {
    track(e);
    if (e.button === 2) { e.preventDefault(); e.stopImmediatePropagation(); desk.menu(); return; }
    if (e.button !== 0 || !e.isPrimary) return;
    holding = true;
    setInteractive(true);
    const hand = canvas.classList.contains('target');
    if (!e.altKey && (hand || inHead(e.clientX, e.clientY))) return;   // the player handles it
    e.preventDefault();
    e.stopImmediatePropagation();
    moving = {id: e.pointerId};
    document.documentElement.setPointerCapture(e.pointerId);
    document.documentElement.classList.add('desk-moving');
    desk.dragStart(e.screenX, e.screenY, herBox());
  }, true);
  function lift(e) {
    if (!e.isPrimary) return;
    holding = false;
    if (moving && e.pointerId === moving.id) {
      e.stopImmediatePropagation();
      moving = null;
      document.documentElement.classList.remove('desk-moving');
      desk.dragEnd(e.screenX, e.screenY);
    }
    if (last) nativeFrame(look);
  }
  addEventListener('pointerup', lift, true);
  addEventListener('pointercancel', lift, true);
  addEventListener('contextmenu', e => e.preventDefault(), true);

  // Wheel or two-finger pinch over the character scales the window. A pinch
  // arrives as a wheel event with ctrlKey and small deltas.
  let scale = 1, at = null;
  addEventListener('wheel', e => {
    e.preventDefault();
    if (moving) return;
    scale *= Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015));
    at = [e.screenX, e.screenY];
    touchedAt = performance.now();
    if (scale !== 1 && at) nativeFrame(() => {
      if (Math.abs(scale - 1) < 1e-3) return;
      const f = Math.min(1.5, Math.max(0.67, scale));
      scale = 1;
      desk.zoom(f, at[0], at[1]);
    });
  }, {capture: true, passive: false});

  // Eyes follow the pointer outside the window too. The player's own hover
  // handler turns a pointer position into a glance and blinks on its own.
  desk.onCursor((x, y) => {
    if (holding) return;
    canvas.dispatchEvent(new PointerEvent('pointermove', {
      clientX: x, clientY: y, pointerId: SYNTHETIC, pointerType: 'mouse', isPrimary: false, bubbles: true
    }));
  });

  // Camera tracking (face, body and both hands) is the player's own: the
  // camera card's buttons and window.Facecap. The shell drives them and
  // shows the state on its toolbar.
  const $ = q => document.querySelector(q);
  const pressed = q => $(q)?.getAttribute('aria-pressed') === 'true';
  const setPressed = (q, on) => { const b = $(q); if (b && !b.disabled && pressed(q) !== on) b.click(); };
  // No skeleton preview on the desktop: with the button off the page does not
  // draw it at all (it reads this flag when the camera starts).
  $('#cam-show')?.setAttribute('aria-pressed', 'false');
  // Facecap.start() asks for the camera and disables the button while it
  // waits, so 'starting' is tracked here; a start that ends without running
  // leaves the player's reason (no permission, no camera …) in 'error'.
  let starting = false, error = '';
  // The status element is hidden, so innerText has no line breaks: read the markup.
  const lines = () => ($('#cam-status')?.innerHTML || '').split(/<br\s*\/?>/i)
    .map(t => t.replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').trim());
  async function startCamera() {
    const fc = window.Facecap;
    if (!fc || starting || fc.running) return;
    starting = true; error = ''; report();
    try { await fc.start(); } catch (e) { console.error(e); } finally { starting = false; }
    if (!fc.running) error = lines()[0] || '打不开摄像头';
    report();
  }
  function camera() {
    const fc = window.Facecap, toggle = $('#cam-toggle'), [text = '', ...rest] = lines();
    const running = !!fc?.running;
    return {available: !!fc && !!toggle && (!toggle.disabled || starting || running), running, starting, error: running ? '' : error,
            text, detail: rest.join(' ')};
  }

  // Frame rate: 'auto' runs at 30 when idle and 60 while something moves.
  let rate = 'auto';
  function pace() {
    const v = s.state();
    const busy = holding || v.held || v.tracking || performance.now() - touchedAt < 2000;
    const fps = rate === 'auto' ? (busy ? 60 : 30) : +rate;
    gap = 1000 / fps;
  }
  setInterval(pace, 250);

  desk.onCommand(c => {
    switch (c && c.type) {
      case 'rate': rate = ['auto', '60', '30'].includes(c.value) ? c.value : 'auto'; pace(); break;
      case 'wind': setWind(c.on, !!c.now); break;
      case 'pause': paused = !!c.on; break;
      case 'camera':
        if (c.on) startCamera();
        else { error = ''; if (window.Facecap?.running) window.Facecap.stop(); report(); }
        break;
      case 'calibrate': window.Facecap?.calibrate(); break;
      case 'wide': setPressed('#hand-wide', !!c.on); report(); break;
    }
  });

  // Tell the shell what the toolbar and menus should show.
  let shown = '';
  function report() {
    const next = {tracking: s.state().tracking, camera: camera(), wide: pressed('#hand-wide')};
    const key = JSON.stringify(next);
    if (key === shown) return;
    shown = key;
    desk.state(next);
  }
  s.onchange(report);
  setInterval(report, 400);

  // For the self-check: geometry and the decision at a point.
  window.__desk = {
    classify: (x, y) => ({opaque: opaqueAt(x, y), head: inHead(x, y), hand: canvas.classList.contains('target')}),
    head() {
      const [cx, cy] = headCentre(), r = canvas.getBoundingClientRect(), [x0, y0] = toModel(r.left, r.top), [x1, y1] = toModel(r.right, r.bottom);
      const kx = r.width / (x1 - x0), ky = r.height / (y1 - y0);
      return {x: r.left + (cx - x0) * kx, y: r.top + (cy - y0) * ky, rx: HEAD.rx * kx, ry: HEAD.ry * ky};
    },
    canvas: () => ({w: canvas.width, h: canvas.height, ...canvas.getBoundingClientRect().toJSON()}),
    state: () => ({...s.state(), windOn, interactive, holding, moving: !!moving, gap, paused, camera: camera()}),
    fps(ms = 2000) {
      const start = frames;
      return new Promise(done => setTimeout(() => done((frames - start) * 1000 / ms), ms));
    }
  };

  nativeFrame(() => nativeFrame(() => desk.ready()));
});
})();
