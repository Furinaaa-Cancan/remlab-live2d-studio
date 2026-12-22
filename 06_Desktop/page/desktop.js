// Injected first into the player's <head> by the desktop shell. It runs before
// the player's own scripts, so it can keep the WebGL frame readable and cap
// the frame rate. Once the player is ready it routes the mouse:
//   transparent pixel  -> the click passes through to the desktop
//   a hand (or, on 哥伦比娅, a long hair strand)
//                      -> the player moves it (unchanged)
//   the head           -> the player turns the head (unchanged)
//   anything else      -> the window follows the pointer
// Holding Option (Alt) always moves the window. Right click opens the menu.
// What differs between the two characters' pages is in sandrone() and
// columbina() below; the rest is shared.
(() => {
'use strict';
const desk = window.desk;
if (!desk) return;
// From the shell, before the first frame: who she is, whether the wind
// blows and (桑多涅) the body placement of every dance frame.
const opts = window.__desk0 || {};
// The desktop look (page/desktop.css) from the first paint: otherwise the
// website's panel shows for a moment while the page loads.
document.documentElement.classList.add('desktop', 'desk-' + (opts.character || 'sandrone'));

// 1. Keep the last drawn frame so a pixel under the pointer can be read back
// between frames. The players draw with premultiplied alpha on a clear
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
const ALPHA = 24;                 // 0–255; below this a pixel counts as empty
const $ = q => document.querySelector(q);
const pressed = q => $(q)?.getAttribute('aria-pressed') === 'true';
const until = test => new Promise(done => {
  const poll = () => (test() ? done() : setTimeout(poll, 50));
  poll();
});

// The status lines of the camera card both pages share. It is hidden, so
// innerText has no line breaks: read the markup.
const statusLines = () => ($('#cam-status')?.innerHTML || '').split(/<br\s*\/?>/i)
  .map(t => t.replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').trim());

// ------------------------------------------------------------- 桑多涅
// window.Sand drives her; window.Facecap (camera page only) her camera.
async function sandrone() {
  const s = window.Sand, canvas = $('#stage canvas');
  if (!s || !canvas) return null;
  await s.ready;
  const FACE = [483, 410];          // face centre in model units, as in the player
  const HEAD = {dy: -40, rx: 185, ry: 215};  // head and hair ellipse around it
  // Standing with both hands down: the last frame of the dance page and the
  // only frame of the camera page. The desktop app has no dance, poses,
  // expressions or voice lines: she stands like this unless the camera moves her.
  const roots = opts.roots;
  s.play(false);
  s.pose(roots.length - 1);
  // No expression: 「自然」 rather than the page's 「跟随舞蹈」, which keeps
  // the dance's last expression. She still blinks and looks at the pointer;
  // with the camera on her face follows yours whatever this is.
  s.face('neutral');
  // Where the head is. The camera page reports the exact body placement and
  // framing of every drawn frame through faceGuide (camera body follow and
  // the wide arm framing included). Otherwise use the dance frame's
  // placement, copied out of the model data by the shell, and the player's
  // standard framing (1240 model units tall).
  let drawn = null;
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
  // Facecap.start() asks for the camera and disables the button while it
  // waits, so 'starting' is tracked by the caller.
  return {
    canvas,
    crop: () => framing().crop,
    head() {
      const m = framing().root;
      return {x: m[0] * FACE[0] + m[3] * FACE[1] + m[6], y: m[1] * FACE[0] + m[4] * FACE[1] + m[7] + HEAD.dy, rx: HEAD.rx, ry: HEAD.ry};
    },
    // The gloves: the player marks the canvas while the pointer is over one.
    hand: () => canvas.classList.contains('target'),
    takesClicks: () => true,
    busy: () => { const v = s.state(); return v.held || v.tracking; },
    tracking: () => s.state().tracking,
    onchange: fn => s.onchange(fn),
    wind: {full: s.state().wind || 100, set: v => s.wind(v), calm: on => s.calm(on)},
    camera: {
      available: () => !!window.Facecap && !!$('#cam-toggle') && !$('#cam-toggle').disabled,
      running: () => !!window.Facecap?.running,
      starting: () => false,
      async start() { await window.Facecap?.start(); },
      stop() { if (window.Facecap?.running) window.Facecap.stop(); },
      calibrate() { window.Facecap?.calibrate(); }
    },
    state: () => s.state()
  };
}

// ------------------------------------------------------------- 哥伦比娅
// The website's page (tools/prepare-columbina.py): window.Columbina drives
// her, window.ColumbinaCam and the shared camera card her camera. The page
// loads her model after the document, so wait for it.
async function columbina() {
  const main = $('main');
  await until(() => window.Columbina);
  const c = window.Columbina;
  await c.ready;
  await until(() => !main.hasAttribute('data-loading'));   // her panel is set up
  const canvas = $('#character');
  if (!canvas) return null;
  // Standing still with both hands down (the page's own start): the head
  // wings flap only when the top of her head is tapped, not on their own.
  // The shell also takes out the page's slow head sway when left alone.
  const flap = $('#flap-auto');
  if (flap) flap.checked = false;
  // No skeleton preview: the camera card is not shown.
  if (pressed('#cap-show')) $('#cap-show').click();
  const cam = () => window.ColumbinaCam;
  const session = () => cam()?.session || null;
  // Her framing, as the page works it out (crop() in her runtime): the
  // standard, close-up or wide arm framing, widened to the canvas's ratio.
  function crop() {
    const [l, t, w, h] = c.state().close ? [174, 79, 612, 807.32] : cam()?.wide ? [-131, -417, 1222, 1612] : [10, -45, 940, 1240];
    const a = canvas.width / canvas.height;
    return a >= w / h ? [l + (w - h * a) / 2, t, h * a, h] : [l, t, w, w / a];
  }
  return {
    canvas,
    crop,
    // Face and hair, wings included, in her drawing (960 × 1200).
    head: () => ({x: 481, y: 360, rx: 200, ry: 235}),
    // Over a hand or a long hair strand the page shows a grab cursor (it
    // sets it on each pointer move, before the shell looks).
    hand: () => canvas.style.cursor === 'grab',
    // While the camera runs she follows it and the page ignores the mouse.
    takesClicks: () => !session(),
    busy: () => !!session(),
    tracking: () => !!session()?.running,
    onchange: null,           // the page has one listener, used by its panel
    wind: {full: 100, set: v => c.set('wind', v), calm: on => c.calm(on)},
    camera: {
      available: () => !!$('#cap-start') && (!$('#cap-start').disabled || !!session()),
      running: () => !!session()?.running,
      starting: () => !!session() && !session().running,
      async start() {
        if (session()) return;
        $('#cap-start').click();
        await until(() => !session() || session().running);
      },
      stop() { if (session()) $('#cap-start').click(); },
      calibrate() { $('#cam-calibrate')?.click(); }
    },
    state: () => ({...c.state(), tracking: !!session()?.running})
  };
}

// ------------------------------------------------------------- shared
const ready = new Promise(done => {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', done, {once: true});
  else done();
});

ready.then(async () => {
  const root = document.documentElement;
  root.classList.add('desktop', 'desk-' + (opts.character || 'sandrone'));
  const d = await ({sandrone, columbina}[opts.character] || sandrone)();
  if (!d) return;
  const {canvas} = d;
  const gl = canvas.getContext('webgl2');

  // Wind in her hair, ribbons and skirt: on as in the players unless turned
  // off in the settings (the shell says which before the first frame). Off,
  // calm() holds the cloth on its windless springs whatever the wind value
  // is. Switching eases the wind strength over about a second instead of cutting.
  const FULL_WIND = d.wind.full;
  let windOn = opts.wind !== false, windFade = null;
  d.wind.set(FULL_WIND);
  d.wind.calm(!windOn);
  function setWind(on, now = false) {
    on = !!on;
    if (on === windOn && !windFade) return;
    windOn = on;
    cancelAnimationFrame(windFade); windFade = null;
    if (now) { d.wind.set(FULL_WIND); d.wind.calm(!on); return; }
    const from = on ? 0 : FULL_WIND, to = on ? FULL_WIND : 0, start = performance.now();
    if (on) { d.wind.set(0); d.wind.calm(false); }
    const step = t => {
      const f = Math.min(1, (t - start) / 1000), k = f * f * (3 - 2 * f);
      d.wind.set(from + (to - from) * k);
      if (f < 1) { windFade = nativeFrame(step); return; }
      windFade = null;
      if (!on) { d.wind.calm(true); d.wind.set(FULL_WIND); }
    };
    windFade = nativeFrame(step);
  }

  function toModel(clientX, clientY, crop = d.crop()) {
    const r = canvas.getBoundingClientRect();
    return [crop[0] + (clientX - r.left) / r.width * crop[2], crop[1] + (clientY - r.top) / r.height * crop[3]];
  }
  function inHead(clientX, clientY) {
    const [x, y] = toModel(clientX, clientY), h = d.head();
    const dx = (x - h.x) / h.rx, dy = (y - h.y) / h.ry;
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

  const trace = opts.trace ? (...a) => console.log('[desk]', ...a) : () => {};
  for (const type of ['pointerdown', 'pointerup', 'pointercancel', 'lostpointercapture'])
    addEventListener(type, e => trace(type, e.pointerId, e.isPrimary, e.button, Math.round(e.clientX), Math.round(e.clientY), e.screenX, e.screenY, 'holding', holding, 'moving', !!moving), true);

  // Whether a press at this point is the player's (a hand, hair or the head)
  // rather than the shell's (moving the window).
  const playerTakes = (x, y) => d.takesClicks() && (d.hand() || inHead(x, y));

  // Click-through: only opaque pixels take the mouse.
  // Until she takes the mouse, moves are only forwarded to her, and Windows
  // forwards them even while another window covers her. A move that still
  // arrives a moment after she took it did reach her: the shell is told once.
  let interactive = null, takenAt = 0, touched = false;
  let holding = false, grabbing = false, moving = null, last = null, queued = false, touchedAt = 0;
  function setInteractive(on) {
    if (on !== interactive) { interactive = on; touched = false; takenAt = performance.now(); desk.setInteractive(on); }
  }
  function look() {
    queued = false;
    if (holding || !last) return;
    const over = opaqueAt(last.x, last.y);
    setInteractive(over);
    const clicks = d.takesClicks(), hand = clicks && d.hand(), head = clicks && !hand && inHead(last.x, last.y);
    root.classList.toggle('desk-hand', over && hand);
    root.classList.toggle('desk-head', over && head);
    root.classList.toggle('desk-body', over && !hand && !head);
  }
  function track(e) {
    if (e.pointerId === SYNTHETIC) return;
    last = {x: e.clientX, y: e.clientY};
    touchedAt = performance.now();
    if (interactive && !touched && touchedAt - takenAt > 150) { touched = true; desk.touched(); }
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
  const left = () => {
    last = null;
    if (!holding) setInteractive(false);
  };
  root.addEventListener('mouseleave', left);
  desk.onLeft(left);   // the shell saw the pointer outside; the event may have been missed

  addEventListener('pointerdown', e => {
    track(e);
    if (e.button === 2) { e.preventDefault(); e.stopImmediatePropagation(); desk.menu(); return; }
    if (e.button !== 0 || !e.isPrimary) return;
    holding = true;
    setInteractive(true);
    if (!e.altKey && playerTakes(e.clientX, e.clientY)) {   // the player handles it
      grabbing = d.hand();
      root.classList.toggle('desk-grabbing', grabbing);
      return;
    }
    e.preventDefault();
    e.stopImmediatePropagation();
    moving = {id: e.pointerId};
    root.setPointerCapture(e.pointerId);
    root.classList.add('desk-moving');
    // Where in the window she was grabbed, as pressed: the shell keeps that
    // point under the pointer, however late this message reaches it.
    desk.dragStart(e.screenX, e.screenY, herBox(), e.clientX, e.clientY);
  }, true);
  function lift(e) {
    if (!e.isPrimary) return;
    holding = false;
    if (grabbing) { grabbing = false; root.classList.remove('desk-grabbing'); }
    if (moving && e.pointerId === moving.id) {
      e.stopImmediatePropagation();
      moving = null;
      root.classList.remove('desk-moving');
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

  // Camera tracking (face, body and both hands) is the player's own, behind
  // the camera card both pages share. The shell drives it and shows the
  // state on its toolbar. No skeleton preview on the desktop: with the
  // button off the page does not draw it (it reads this when the camera starts).
  const setPressed = (q, on) => { const b = $(q); if (b && !b.disabled && pressed(q) !== on) b.click(); };
  $('#cam-show')?.setAttribute('aria-pressed', 'false');
  // A start that ends without running leaves the player's reason (no
  // permission, no camera …) in 'error'.
  let starting = false, error = '';
  async function startCamera() {
    if (starting || d.camera.running() || d.camera.starting()) return;
    starting = true; error = ''; report();
    try { await d.camera.start(); } catch (e) { console.error(e); } finally { starting = false; }
    if (!d.camera.running()) error = statusLines()[0] || '打不开摄像头';
    report();
  }
  function camera() {
    const [text = '', ...rest] = statusLines(), running = d.camera.running(), busy = starting || d.camera.starting();
    return {available: d.camera.available() || busy || running, running, starting: busy, error: running || busy ? '' : error,
            text, detail: rest.join(' ')};
  }

  // Frame rate: 'auto' runs at 30 when idle and 60 while something moves.
  let rate = 'auto';
  function pace() {
    const busy = holding || d.busy() || performance.now() - touchedAt < 2000;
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
        else { error = ''; d.camera.stop(); report(); }
        break;
      case 'calibrate': d.camera.calibrate(); break;
      case 'wide': setPressed('#hand-wide', !!c.on); report(); break;
    }
  });

  // Tell the shell what the toolbar and menus should show.
  let shown = '';
  function report() {
    const next = {tracking: d.tracking(), camera: camera(), wide: pressed('#hand-wide')};
    const key = JSON.stringify(next);
    if (key === shown) return;
    shown = key;
    desk.state(next);
  }
  d.onchange?.(report);
  setInterval(report, 400);

  // For the self-check: geometry and the decision at a point.
  window.__desk = {
    character: opts.character || 'sandrone',
    classify: (x, y) => ({opaque: opaqueAt(x, y), head: inHead(x, y), hand: d.hand(), player: playerTakes(x, y)}),
    head() {
      const h = d.head(), r = canvas.getBoundingClientRect(), [x0, y0] = toModel(r.left, r.top), [x1, y1] = toModel(r.right, r.bottom);
      const kx = r.width / (x1 - x0), ky = r.height / (y1 - y0);
      return {x: r.left + (h.x - x0) * kx, y: r.top + (h.y - y0) * ky, rx: h.rx * kx, ry: h.ry * ky};
    },
    canvas: () => ({w: canvas.width, h: canvas.height, ...canvas.getBoundingClientRect().toJSON()}),
    state: () => ({...d.state(), windOn, interactive, holding, moving: !!moving, gap, paused, camera: camera()}),
    fps(ms = 2000) {
      const start = frames;
      return new Promise(done => setTimeout(() => done((frames - start) * 1000 / ms), ms));
    }
  };

  nativeFrame(() => nativeFrame(() => desk.ready()));
});
})();
