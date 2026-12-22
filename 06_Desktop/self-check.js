'use strict';
// `npm run check`: open the real window, drive it with synthetic mouse events
// and write check/report.json plus a few captures. Exits 0 when all pass.
const fs = require('node:fs');
const path = require('node:path');
const {app, screen} = require('electron');

const wait = ms => new Promise(done => setTimeout(done, ms));

function alphaStats(image) {
  const {width, height} = image.getSize(), px = image.toBitmap();   // BGRA
  let covered = 0;
  for (let i = 3; i < px.length; i += 4) if (px[i] > 24) covered++;
  const at = (x, y) => px[(y * width + x) * 4 + 3];
  const corners = [at(2, 2), at(width - 3, 2), at(2, height - 3), at(width - 3, height - 3)];
  return {width, height, covered: covered / (width * height), corners};
}
function difference(a, b) {
  const x = a.toBitmap(), y = b.toBitmap();
  let sum = 0;
  for (let i = 0; i < x.length; i++) sum += Math.abs(x[i] - y[i]);
  return sum / x.length;
}

function opaqueBox(image) {
  const {width, height} = image.getSize(), px = image.toBitmap();
  let x0 = width, x1 = -1, y0 = height, y1 = -1;
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    if (px[(y * width + x) * 4 + 3] > 24) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  }
  return {x0, x1, y0, y1, width, height};
}

exports.run = async ({win, bar, dir, pointerAt, herBox, quitAsked, sizes, sizeOf, stills, aspect, isInteractive, barKept, camera, fakeCamera, mode, character, characters}) => {
  fs.mkdirSync(dir, {recursive: true});
  const wc = win.webContents, js = code => wc.executeJavaScript(code, true);
  const report = {electron: process.versions.electron, chrome: process.versions.chrome, checks: [], points: {}};
  const check = (name, ok, detail) => {
    report.checks.push({name, ok: !!ok, detail});
    console.log(`${ok ? '通过' : '失败'}  ${name}  ${JSON.stringify(detail)}`);
  };
  console.log('[self-check] 页面就绪，开始检查');
  const bounds = () => win.getBounds();
  // The shell reads the pointer itself while she is dragged; pointerAt tells
  // it where this pretend pointer is.
  const mouse = async (type, x, y, extra = {}) => {
    const b = win.getContentBounds();
    pointerAt({x: Math.round(b.x + x), y: Math.round(b.y + y)});
    wc.sendInputEvent({type, x: Math.round(x), y: Math.round(y), globalX: Math.round(b.x + x), globalY: Math.round(b.y + y), ...extra});
    await wait(type === 'mouseMove' ? 30 : 60);
  };
  // busy: keep the page busy this many milliseconds from just before the
  // press, so the press reaches the shell only after the pointer moved on.
  const drag = async (x, y, dx, dy, steps = 10, busy = 0) => {
    await mouse('mouseMove', x, y); await wait(150);
    if (busy) { js(`{const t = performance.now(); while (performance.now() - t < ${busy});}`).catch(() => {}); await wait(10); }
    const o = win.getContentBounds(), gx = o.x + x, gy = o.y + y;
    const at = async (type, px, py, extra) => {
      const b = win.getContentBounds();
      pointerAt({x: Math.round(px), y: Math.round(py)});
      // A real drag keeps its events in the window it started in, even when
      // she stops at a screen edge and the pointer goes on.
      const lx = Math.min(Math.max(px - b.x, 1), b.width - 2), ly = Math.min(Math.max(py - b.y, 1), b.height - 2);
      wc.sendInputEvent({type, x: Math.round(lx), y: Math.round(ly), globalX: Math.round(px), globalY: Math.round(py), ...extra});
      await wait(type === 'mouseMove' ? 30 : 60);
    };
    await at('mouseDown', gx, gy, {button: 'left', clickCount: 1});
    for (let i = 1; i <= steps; i++) await at('mouseMove', gx + dx * i / steps, gy + dy * i / steps, {modifiers: ['leftButtonDown']});
    const held = win.getBounds();
    await at('mouseUp', gx + dx, gy + dy, {button: 'left', clickCount: 1});
    await wait(250);
    return held;
  };

  // The page may reload in between; calls fail until the new one is ready.
  const poll = async (code, ok, seconds) => {
    let value = null;
    for (let t = Date.now(); Date.now() - t < seconds * 1000; await wait(400)) {
      try { value = await Promise.race([js(code), wait(2000).then(() => null)]); } catch { value = null; }
      if (value && ok(value)) return value;
    }
    return value;
  };

  // Reload her page and watch its first seconds: nothing may show but her,
  // standing as she then stands (no website panel, no placeholder picture).
  // Each frame, at 240 points wide, against her settled outline widened by
  // 6 points (hair and ribbons move in the wind): the share of the window
  // that is opaque outside it, at most.
  const startFrames = async () => {
    const mask = img => {
      const {width: w, height: h} = img.getSize(), px = img.toBitmap(), m = new Uint8Array(w * h);
      for (let i = 0; i < w * h; i++) m[i] = px[i * 4 + 3] > 24 ? 1 : 0;
      return {w, h, m};
    };
    const shots = [], t0 = Date.now();
    wc.reload();
    while (Date.now() - t0 < 3000) {
      try { const img = await wc.capturePage(); if (!img.isEmpty()) shots.push(mask(img.resize({width: 240}))); } catch {}
      await wait(25);
    }
    await poll('typeof __desk === "object" && __desk.state()', v => !!v, 60);
    await wait(1500);
    const rest = mask((await wc.capturePage()).resize({width: 240})), {w, h} = rest, r = 6;
    const wide = new Uint8Array(w * h), grown = new Uint8Array(w * h);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let on = 0;
      for (let k = Math.max(0, x - r); k <= Math.min(w - 1, x + r) && !on; k++) on = rest.m[y * w + k];
      wide[y * w + x] = on;
    }
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let on = 0;
      for (let k = Math.max(0, y - r); k <= Math.min(h - 1, y + r) && !on; k++) on = wide[k * w + x];
      grown[y * w + x] = on;
    }
    let worst = 0;
    for (const f of shots) {
      if (f.w !== w || f.h !== h) continue;
      let n = 0;
      for (let i = 0; i < w * h; i++) if (f.m[i] && !grown[i]) n++;
      worst = Math.max(worst, n / (w * h));
    }
    return {frames: shots.length, worst: +worst.toFixed(4)};
  };

  // How much of her changes from one half second to the next: the median,
  // over a few pairs, of the share of her pixels that changed visibly.
  const motion = async (pairs = 4) => {
    const shots = [];
    for (let i = 0; i <= pairs; i++) { if (i) await wait(500); shots.push((await wc.capturePage()).toBitmap()); }
    const parts = [];
    for (let i = 1; i < shots.length; i++) {
      const a = shots[i - 1], b = shots[i];
      let her = 0, moved = 0;
      for (let j = 0; j + 3 < Math.min(a.length, b.length); j += 8) {
        if (a[j + 3] < 128 && b[j + 3] < 128) continue;
        her++;
        if (Math.abs(a[j] - b[j]) > 24 || Math.abs(a[j + 1] - b[j + 1]) > 24 || Math.abs(a[j + 2] - b[j + 2]) > 24) moved++;
      }
      parts.push(moved / Math.max(1, her));
    }
    parts.sort((x, y) => x - y);
    return +parts[parts.length >> 1].toFixed(3);
  };

  let restShot = null, windMotion = null;
  await wait(1500);
  // She starts standing with both hands down and does not dance on her own.
  {
    const first = await js('Sand.state()'), rest = await js('window.__desk0.roots.length - 1');
    report.restShot = true;
    restShot = await wc.capturePage();
    await wait(2000);
    const later = await js('Sand.state()');
    check('启动后双手垂下站着、不自己跳舞、表情「自然」', first.frame === rest && !first.playing && later.frame === rest && !later.playing &&
          first.face === 'neutral' && later.face === 'neutral',
          {frame: [first.frame, later.frame], rest, playing: [first.playing, later.playing], face: [first.face, later.face]});
    // Wind is on by default, as in the player (the settings switch is checked below).
    const v = await js('__desk.state()');
    windMotion = await motion();
    const start = await startFrames();
    check('打开时只出现她本人（不闪网页面板）', start.frames > 20 && start.worst < 0.008, start);
    check('默认有风：头发、缎带、衣摆被风吹动', !v.calm && v.windOn && v.wind === 100, {calm: v.calm, windOn: v.windOn, wind: v.wind, motion: windMotion});
  }

  // Every pose must fit: no opaque pixel on the left, right or top edge.
  // The bottom edge is the artwork's own hem. Positions are also reported in
  // model units (the player frames x around 481, 1240 units tall).
  report.framing = [];
  // REMLAB_DESKTOP_FRAMES=all measures every 10th dance frame instead of the stills.
  const poses = process.env.REMLAB_DESKTOP_FRAMES === 'all' ? Array.from({length: 64}, (_, i) => [i * 10, '第 ' + i * 10 + ' 帧']) : stills;
  for (const [n, label] of poses) {
    await js(`Sand.pose(${n})`); await wait(500);
    const image = await wc.capturePage(), b = opaqueBox(image);
    const ratio = b.width / b.height, unit = 1240 / b.height, left = 481 - ratio * 620;
    const fit = {n, label, left: b.x0, right: b.width - 1 - b.x1, top: b.y0,
                 model: [Math.round(left + b.x0 * unit), Math.round(left + b.x1 * unit), Math.round(-110 + b.y0 * unit)]};
    report.framing.push(fit);
    check(`姿势「${label}」左右上都不出框`, fit.left > 2 && fit.right > 2 && fit.top > 2, fit);
  }
  await js('Sand.pose(132)'); await wait(500);
  const shot = await wc.capturePage();
  fs.writeFileSync(path.join(dir, 'capture.png'), shot.toPNG());
  const stats = alphaStats(shot);
  report.capture = stats;
  check('窗口四角透明', stats.corners.every(a => a === 0), stats.corners);
  check('人物在画面里', stats.covered > 0.15 && stats.covered < 0.75, +stats.covered.toFixed(3));

  const geo = await js('({canvas: __desk.canvas(), head: __desk.head()})');
  report.geometry = geo;
  const W = geo.canvas.width, H = geo.canvas.height, head = geo.head;

  // A transparent corner must let clicks through; the head and body must not.
  await mouse('mouseMove', 4, 4); await wait(200);
  const corner = await js('__desk.classify(4, 4)');
  check('透明处点击穿透', !corner.opaque && !isInteractive(), {page: corner, interactive: isInteractive()});

  await mouse('mouseMove', head.x, head.y); await wait(200);
  const onHead = await js(`__desk.classify(${head.x}, ${head.y})`);
  check('头部接收鼠标', onHead.opaque && onHead.head && isInteractive(), {page: onHead, interactive: isInteractive()});
  report.points.head = [head.x, head.y];

  // The toolbar shows while the pointer is on her and hides after it leaves.
  await wait(300);
  const tb = bar(), shown = !!tb?.isVisible();
  check('鼠标在人物上时显示工具条', shown, {visible: shown});
  if (shown) {
    await wait(400);
    const bjs = code => tb.webContents.executeJavaScript(code, true);
    // The capsule stands in the empty space to her right: measured on the
    // standing pose, almost none of it may cover her.
    const capRect = await bjs(`document.getElementById('cap').getBoundingClientRect().toJSON()`);
    const bb = tb.getBounds(), pb = win.getContentBounds(), k = screen.getDisplayMatching(pb).scaleFactor;
    const rx = bb.x - pb.x + capRect.x, ry = bb.y - pb.y + capRect.y;
    const {width: iw, height: ih} = restShot.getSize(), px = restShot.toBitmap();
    let inside = 0, covered = 0;
    for (let y = Math.max(0, Math.round(ry * k)); y < Math.min(ih, Math.round((ry + capRect.height) * k)); y++)
      for (let x = Math.max(0, Math.round(rx * k)); x < Math.min(iw, Math.round((rx + capRect.width) * k)); x++) {
        inside++; if (px[(y * iw + x) * 4 + 3] > 24) covered++;
      }
    const share = inside ? covered / inside : 1;
    check('工具条不挡人物（双手垂下时）', inside > 0 && share < 0.03,
          {capsule: [Math.round(rx), Math.round(ry), Math.round(capRect.width), Math.round(capRect.height)], covered: +share.toFixed(3)});
    // Hovering a button pops its name out to the left.
    const vr = await bjs(`document.getElementById('lock').getBoundingClientRect().toJSON()`);
    let tipNow = null;
    for (let i = 0; i < 12 && !tipNow?.on; i++) {
      tb.webContents.sendInputEvent({type: 'mouseMove', x: Math.round(vr.x + vr.width / 2) + (i % 2), y: Math.round(vr.y + vr.height / 2)});
      await wait(150);
      tipNow = await bjs(`({on: document.getElementById('tip').classList.contains('on'), text: document.querySelector('#tip b').textContent})`);
    }
    check('悬停按钮时弹出名字', tipNow.on && tipNow.text === '锁定', tipNow);
    fs.writeFileSync(path.join(dir, 'bar.png'), (await tb.webContents.capturePage()).toPNG());
    tb.webContents.sendInputEvent({type: 'mouseMove', x: 4, y: 4}); await wait(200);
    // The lock button: the state goes round through the shell and back.
    const locked = () => bjs(`document.getElementById('lock').getAttribute('aria-pressed')`);
    await bjs(`document.getElementById('lock').click()`); await wait(400);
    const on = await locked();
    await bjs(`document.getElementById('lock').click()`); await wait(400);
    const off = await locked();
    check('工具条按钮能用（锁定再解锁）', on === 'true' && off === 'false', {on, off});
    const left = await bjs(`[...document.querySelectorAll('#cap button')].map(b => b.id)`);
    check('工具条按钮：角色、摄像头、校准、全景、锁定、更多、退出', JSON.stringify(left) === JSON.stringify(['who', 'camera', 'calibrate', 'wide', 'lock', 'more', 'quit']), left);
    // The quit button reaches the shell (which does not quit during the check).
    await bjs(`document.getElementById('quit').click()`); await wait(300);
    check('退出按钮能点到', quitAsked() > 0, quitAsked());

    // The settings panel opens beside the capsule, wholly on screen, and its
    // controls change the settings. The toolbar holds still while it is open.
    const panelNow = () => bjs(`(() => { const p = document.getElementById('panel'), c = document.getElementById('cap');
      return {open: p.classList.contains('open'), r: p.getBoundingClientRect().toJSON(), c: c.getBoundingClientRect().toJSON(),
              left: document.body.classList.contains('left')}; })()`);
    await bjs(`document.getElementById('more').click()`); await wait(450);
    const pn = await panelNow(), at = tb.getBounds(), wa = screen.getDisplayMatching(at).workArea;
    const g0 = {x: at.x + pn.r.x, y: at.y + pn.r.y}, g1 = {x: g0.x + pn.r.width, y: g0.y + pn.r.height};
    const whole = g0.x >= wa.x && g1.x <= wa.x + wa.width && g0.y >= wa.y && g1.y <= wa.y + wa.height;
    const beside = pn.r.x >= pn.c.x + pn.c.width || pn.r.x + pn.r.width <= pn.c.x;
    check('设置面板在胶囊旁边打开、整个在屏幕内', pn.open && whole && beside,
          {open: pn.open, side: pn.left ? 'left' : 'right', panel: [g0.x, g0.y, g1.x, g1.y].map(Math.round), screen: [wa.x, wa.y, wa.x + wa.width, wa.y + wa.height]});
    {
      // Opened beside her, away from her: (almost) none of it over her.
      const pb = win.getContentBounds(), k2 = screen.getDisplayMatching(pb).scaleFactor;
      const {width: iw2, height: ih2} = restShot.getSize(), px2 = restShot.toBitmap();
      let n = 0, over2 = 0;
      for (let y = Math.max(0, Math.round((g0.y - pb.y) * k2)); y < Math.min(ih2, Math.round((g1.y - pb.y) * k2)); y += 2)
        for (let x = Math.max(0, Math.round((g0.x - pb.x) * k2)); x < Math.min(iw2, Math.round((g1.x - pb.x) * k2)); x += 2) {
          n++; if (px2[(y * iw2 + x) * 4 + 3] > 24) over2++;
        }
      check('设置面板不挡人物（双手垂下时）', over2 / Math.max(1, n) < 0.03, {covered: +(over2 / Math.max(1, n)).toFixed(3)});
    }
    fs.writeFileSync(path.join(dir, 'panel.png'), (await tb.webContents.capturePage()).toPNG());
    const setSize = h => bjs(`(() => { const s = document.getElementById('size'); s.value = ${h};
      s.dispatchEvent(new Event('input')); s.dispatchEvent(new Event('change')); })()`);
    const h0 = bounds().height, barAt = tb.getBounds();
    await setSize(600); await wait(500);
    const h1 = bounds().height, barStill = JSON.stringify(tb.getBounds()) === JSON.stringify(barAt);
    const shown = await bjs(`document.getElementById('size-v').textContent`);
    check('面板拖大小：人物跟着变，工具条不跑', h1 === 600 && barStill, {from: h0, to: h1, label: shown, toolbarStill: barStill});
    await setSize(h0); await wait(500);
    const pressedRate = () => bjs(`[...document.querySelectorAll('#rate button')].find(b => b.getAttribute('aria-pressed') === 'true')?.dataset.rate`);
    const rate0 = await pressedRate();
    await bjs(`document.querySelector('#rate [data-rate="30"]').click()`); await wait(300);
    const rate1 = await pressedRate();
    await bjs(`document.querySelector('#rate [data-rate="${rate0}"]').click()`); await wait(300);
    check('面板改帧率', rate1 === '30' && (await pressedRate()) === rate0, {from: rate0, to: rate1});
    const top0 = win.isAlwaysOnTop();
    await bjs(`document.getElementById('top').click()`); await wait(300);
    const top1 = win.isAlwaysOnTop();
    await bjs(`document.getElementById('top').click()`); await wait(300);
    check('面板切换始终置顶', top1 === !top0 && win.isAlwaysOnTop() === top0, {from: top0, to: top1});
    const windNow = async () => { const v = await js('__desk.state()'); return {on: v.windOn, calm: v.calm, wind: v.wind}; };
    const wind0 = await windNow();
    await bjs(`document.getElementById('wind').click()`); await wait(1500);
    const wind1 = await windNow(), still = await motion(), box1 = await bjs(`document.getElementById('wind').checked`);
    await bjs(`document.getElementById('wind').click()`); await wait(1500);
    const wind2 = await windNow(), box2 = await bjs(`document.getElementById('wind').checked`);
    // Without wind only the blink and a slight breath move.
    check('面板开关风：关了头发衣摆静下来，再开恢复', wind0.on && !wind1.on && wind1.calm && !box1 &&
          wind2.on && !wind2.calm && wind2.wind === 100 && box2 && still < 0.08 && windMotion > 2 * still,
          {before: wind0, off: wind1, on: wind2, motion: {wind: windMotion, still}});
    await bjs(`document.getElementById('close').click()`); await wait(300);
    check('关闭设置面板', !(await panelNow()).open && bounds().height === h0, {height: bounds().height});
    await wait(1200);   // let hair and ribbons settle after the size changes
  }

  // Body: first opaque point below the head ellipse that is neither head nor glove.
  let body = null;
  for (const x of [head.x, W * 0.5, W * 0.42, W * 0.58]) {
    for (let y = head.y + head.ry + 8; y < H - 10 && !body; y += 6) {
      await mouse('mouseMove', x, y);
      const c = await js(`__desk.classify(${x}, ${y})`);
      if (c.opaque && !c.head && !c.hand) body = [x, y];
    }
    if (body) break;
  }
  report.points.body = body;
  check('找到可拖动的身体位置', !!body, body);

  if (body) {
    // Her outline is measured twice below (on the page when a drag starts,
    // and from a screenshot): without wind it holds still in between.
    wc.send('command', {type: 'wind', on: false, now: true}); await wait(1500);
    const before = bounds();
    await drag(body[0], body[1], 80, 50);
    const after = bounds();
    check('拖身体移动窗口', after.x - before.x === 80 && after.y - before.y === 50,
          {dx: after.x - before.x, dy: after.y - before.y});
    win.setBounds(before); await wait(200);
    // The same drag with the page busy when she is pressed: the point grabbed
    // still ends under the pointer (it used to slip, and she followed only
    // the part of the drag after the page caught up).
    await drag(body[0], body[1], 80, 50, 10, 400);
    const late = bounds();
    check('页面卡住时拖身体：抓的点不滑', late.x - before.x === 80 && late.y - before.y === 50,
          {dx: late.x - before.x, dy: late.y - before.y});
    win.setBounds(before); await wait(200);

    // Dragged past each screen edge she stops at the edge and stays there on
    // release: her head just under the menu bar; at least about a third of her
    // on screen left, right and at the bottom. Edges count from her, not from
    // the window.
    const shot = await wc.capturePage(), k = shot.getSize().width / before.width, o = opaqueBox(shot);
    const her = {l: o.x0 / k, t: o.y0 / k, r: (o.x1 + 1) / k, b: (o.y1 + 1) / k};
    const used = herBox().map((v, i) => v * (i % 2 ? before.height : before.width));
    const off = Math.max(...[her.l, her.t, her.r, her.b].map((v, i) => Math.abs(v - used[i])));
    check('拖动时量到的人物范围和截图一致', off <= 4, {shot: [her.l, her.t, her.r, her.b].map(Math.round), used: used.map(Math.round)});
    const bw = her.r - her.l, bh = her.b - her.t;
    const keepW = Math.min(bw, Math.max(60, bw * 0.35)), keepH = Math.min(bh, Math.max(80, bh * 0.35));
    // Past the outer edge of all displays together: with a second display
    // beside this one she crosses onto it and stops at its far edge.
    const all = screen.getAllDisplays().map(d => d.bounds), far = 400;
    const outer = {l: Math.min(...all.map(d => d.x)), t: Math.min(...all.map(d => d.y)),
                   r: Math.max(...all.map(d => d.x + d.width)), b: Math.max(...all.map(d => d.y + d.height))};
    const g = {x: before.x + body[0], y: before.y + body[1]};
    const edges = [
      ['上', 0, outer.t - far - g.y, (w, a) => w.y + her.t - a.y],
      ['左', outer.l - far - g.x, 0, (w, a) => w.x + her.r - (a.x + keepW)],
      ['右', outer.r + far - g.x, 0, (w, a) => (a.x + a.width - keepW) - (w.x + her.l)],
      ['下', 0, outer.b + far - g.y, (w, a) => (a.y + a.height - keepH) - (w.y + her.t)]
    ];
    for (const [name, dx, dy, gap] of edges) {
      const held = await drag(body[0], body[1], dx, dy, 24), put = bounds();
      const on = screen.getDisplayNearestPoint({x: Math.round(put.x + (her.l + her.r) / 2), y: Math.round(put.y + (her.t + her.b) / 2)});
      check(`拖过屏幕${name}边：停在边上，松手不跳`, Math.abs(gap(put, on.workArea)) <= 1.5 && held.x === put.x && held.y === put.y,
            {gap: +gap(put, on.workArea).toFixed(1), display: on.id, held: [held.x, held.y], put: [put.x, put.y]});
      win.setBounds(before); await wait(200);
    }
    wc.send('command', {type: 'wind', on: true, now: true});
  }

  {
    const before = bounds();
    await drag(head.x, head.y, 40, -30);
    const after = bounds();
    check('拖头部不移动窗口', after.x === before.x && after.y === before.y, {dx: after.x - before.x, dy: after.y - before.y});
  }

  // A glove: the player marks the canvas with .target while hovering one.
  const wrists = await js('Sand.wrists()');
  let hand = null;
  for (const [fx, fy] of wrists || []) {
    for (const [ox, oy] of [[0, 0], [0, 12], [0, 24], [12, 12], [-12, 12], [0, -12]]) {
      const x = fx * W + ox, y = fy * H + oy;
      if (x < 2 || y < 2 || x > W - 2 || y > H - 2) continue;
      await mouse('mouseMove', x, y); await wait(60);
      const c = await js(`__desk.classify(${x}, ${y})`);
      if (c.hand && c.opaque) { hand = [x, y]; break; }
    }
    if (hand) break;
  }
  report.points.hand = hand;
  report.wrists = wrists;
  check('找到手套', !!hand, hand);
  if (hand) {
    const before = bounds();
    await drag(hand[0], hand[1], -30, -40);
    const after = bounds();
    const held = (await js('__desk.state()'));
    check('拖手套不移动窗口', after.x === before.x && after.y === before.y, {dx: after.x - before.x, dy: after.y - before.y, fixed: held.fixed});
    await js('Sand.reset()'); await wait(400);
  }

  // Gaze: a cursor far to the left and far to the right of the window.
  const eyes = {x: Math.round(head.x - head.rx * 0.6), y: Math.round(head.y - head.ry * 0.1), width: Math.round(head.rx * 1.2), height: Math.round(head.ry * 0.7)};
  await mouse('mouseMove', 4, 4);
  wc.send('cursor', -3000, head.y); await wait(700);
  const left = await wc.capturePage(eyes);
  wc.send('cursor', W + 3000, head.y); await wait(700);
  const right = await wc.capturePage(eyes);
  fs.writeFileSync(path.join(dir, 'gaze_left.png'), left.toPNG());
  fs.writeFileSync(path.join(dir, 'gaze_right.png'), right.toPNG());
  const moved = difference(left, right);
  // With the system's Reduce Motion on, the player holds the eyes still (no
  // gaze, no blink) on purpose; build machines often have it on.
  const reduced = await js(`matchMedia('(prefers-reduced-motion: reduce)').matches`);
  check(reduced ? '眼睛跟着窗口外的鼠标（系统开了「减弱动态效果」，按设置不动）' : '眼睛跟着窗口外的鼠标',
        reduced || moved > 0.5, {moved: +moved.toFixed(2), reducedMotion: reduced});

  // Frame rate: idle 30, forced 60 (60 is capped by the display refresh).
  // On a real Mac the 60 setting must draw more than 48 frames a second. A
  // GitHub runner has no graphics card and its speed changes from day to day
  // (it has measured 45 to 57 with the same build), so there the check is
  // that the 60 setting lifts the cap to 60 and draws clearly more than idle.
  // Where the processor draws everything (no graphics card at all, as on
  // GitHub's Windows machines, 17 a second), only the two caps can be checked.
  await wait(2600);
  report.idleState = await js('__desk.state()');
  report.renderer = await js(`(() => {
    const gl = document.createElement('canvas').getContext('webgl2'), info = gl.getExtension('WEBGL_debug_renderer_info');
    return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  })()`);
  const idle = await js('__desk.fps(2000)');
  wc.send('command', {type: 'rate', value: '60'}); await wait(400);
  const cap = 1000 / (await js('__desk.state()')).gap;
  const full = await js('__desk.fps(2000)');
  wc.send('command', {type: 'rate', value: 'auto'});
  const runner = !!process.env.GITHUB_ACTIONS, need = runner ? idle * 1.4 : 48;
  if (/SwiftShader|Basic Render|llvmpipe/i.test(report.renderer)) {
    const idleCap = 1000 / report.idleState.gap;
    check('帧率上限：闲置 30、60 帧档 60（这台机器没有显卡，实际帧数不作数）', Math.abs(idleCap - 30) < 0.5 && Math.abs(cap - 60) < 0.5,
          {idleCap: +idleCap.toFixed(1), cap: +cap.toFixed(1), idle: +idle.toFixed(1), full: +full.toFixed(1), renderer: report.renderer});
  } else {
    check('闲置约 30 帧', idle > 24 && idle < 34, +idle.toFixed(1));
    check(runner ? '60 帧档（GitHub 机器：上限 60，比闲置明显快）' : '60 帧档',
          Math.abs(cap - 60) < 0.5 && full > need, {fps: +full.toFixed(1), cap: +cap.toFixed(1), need: +need.toFixed(1)});
  }

  // Wheel over the body scales the window about the pointer.
  if (body) {
    // Leave room to grow on a short screen (zooming stops at the screen's
    // height, and coming back from there would not return to the start).
    const original = bounds(), room = screen.getDisplayMatching(original).workArea.height;
    if (original.height * 1.6 > room) { win.setBounds({...original, ...sizeOf(Math.round(room / 1.8))}); await wait(600); }
    const before = bounds(), k = before.height / original.height, bx = Math.round(body[0] * k), by = Math.round(body[1] * k);
    await mouse('mouseMove', bx, by); await wait(150);
    for (let i = 0; i < 4; i++) { wc.sendInputEvent({type: 'mouseWheel', x: bx, y: by, deltaX: 0, deltaY: 60}); await wait(60); }
    await wait(300);
    const grown = bounds();
    for (let i = 0; i < 4; i++) { wc.sendInputEvent({type: 'mouseWheel', x: bx, y: by, deltaX: 0, deltaY: -60}); await wait(60); }
    await wait(300);
    const back = bounds();
    check('滚轮放大', grown.height > before.height && Math.abs(grown.width / grown.height - aspect()) < 0.01, [before.height, grown.height]);
    check('滚轮缩小回去', Math.abs(back.height - before.height) <= 3, [grown.height, back.height]);
    win.setBounds(original); await wait(500);
  }

  // Every size renders the whole character.
  for (const [id, , h] of sizes) {
    const {width, height} = sizeOf(h), b = bounds();
    win.setBounds({x: b.x + b.width - width, y: b.y + b.height - height, width, height});
    await wait(700);
    const image = await wc.capturePage();
    fs.writeFileSync(path.join(dir, `size_${id}.png`), image.toPNG());
    const s = alphaStats(image), k = screen.getDisplayMatching(bounds()).scaleFactor;
    check(`大小「${id}」${width}×${height}`, s.width === width * k && s.corners.every(a => a === 0) && s.covered > 0.15,
          {size: [s.width, s.height], covered: +s.covered.toFixed(3)});
  }

  // Leaving her hides the toolbar after a short delay.
  await mouse('mouseMove', 4, 4);
  const leftAt = Date.now();
  while (bar()?.isVisible() && Date.now() - leftAt < 4000) await wait(100);
  check('鼠标离开后工具条收起（约 1.2 秒）', !bar()?.isVisible(), {visible: !!bar()?.isVisible(), seconds: (Date.now() - leftAt) / 1000,
    ...(bar()?.isVisible() ? {why: barKept(), page: await js('__desk.state()')} : {})});

  // Camera mode, with a test clip as the camera: the toolbar button switches
  // to the live page, which starts the camera and follows; switching back
  // restores the dance page. Only the skeleton preview and the character are
  // captured, never the clip itself.
  if (fakeCamera) {
    const t0 = Date.now();
    await bar().webContents.executeJavaScript(`document.getElementById('camera').click()`, true);
    let s = await poll('typeof __desk === "object" && __desk.state()', v => v.camera.running && v.tracking && /跟随中/.test(v.camera.text), 60);
    report.camera = {seconds: (Date.now() - t0) / 1000, mode: mode(), text: s?.camera.text, detail: s?.camera.detail};
    check('工具条开摄像头：切到摄像头模式并进入跟随', mode() === 'live' && s?.camera.running && s.tracking && /跟随中/.test(s.camera.text), report.camera);
    // The camera button's name now reads 「关闭摄像头」 with the live status
    // under it, longer than the tip is wide: it wraps inside the box.
    const fit = await bar().webContents.executeJavaScript(`(() => {
      showTip(document.getElementById('camera'));
      const t = document.querySelector('.tip'), name = t.querySelector('b'), note = t.querySelector('span'), edge = note.getBoundingClientRect().right + 0.5;
      const out = name.scrollWidth > name.clientWidth || note.scrollWidth > note.clientWidth || [...note.children].some(i => i.getBoundingClientRect().right > edge);
      const r = {name: name.textContent, note: note.textContent, lines: Math.round(note.getBoundingClientRect().height / parseFloat(getComputedStyle(note).lineHeight)), out};
      hideTip();
      return r;
    })()`, true);
    check('摄像头开着时，「关闭摄像头」的说明字不出框', fit.name === '关闭摄像头' && fit.note.length > 20 && !fit.out, fit);
    check('摄像头模式也按设置有风', !!s && !s.calm && s.windOn, {calm: s?.calm, windOn: s?.windOn});
    if (s?.camera.running) {
      const preview = await js(`(() => { const card = document.querySelector('#cam'), v = document.querySelector('#cam-view'); return {card: getComputedStyle(card).display, previewHidden: v.hidden, button: document.querySelector('#cam-show').getAttribute('aria-pressed')}; })()`);
      check('摄像头模式不显示识别图', preview.card === 'none' && preview.previewHidden && preview.button === 'false', preview);
      await wait(1500);
      fs.writeFileSync(path.join(dir, 'camera.png'), (await wc.capturePage()).toPNG());
      fs.writeFileSync(path.join(dir, 'camera_bar.png'), (await bar().webContents.capturePage()).toPNG());
      const track = [];
      for (let i = 0; i < 12; i++) { track.push(await js('Sand.wrists()')); await wait(250); }
      const span = k => Math.max(...track.map(w => w[k[0]][k[1]])) - Math.min(...track.map(w => w[k[0]][k[1]]));
      const moved = Math.max(span([0, 0]), span([0, 1]), span([1, 0]), span([1, 1]));
      const hands = await js('window.Handcap?.last?.()?.hands?.length ?? null');
      report.camera.wrists = track;
      check('手跟着摄像头动', moved > 0.01, {moved: +moved.toFixed(3), hands});
      await bar().webContents.executeJavaScript(`document.getElementById('wide').click()`, true);
      await wait(600);
      const wideOn = await js(`document.querySelector('#hand-wide')?.getAttribute('aria-pressed')`);
      check('工具条「双臂全景」', wideOn === 'true', wideOn);
      await bar().webContents.executeJavaScript(`document.getElementById('wide').click()`, true); await wait(400);
    }
    await bar().webContents.executeJavaScript(`document.getElementById('camera').click()`, true);
    s = await poll('typeof __desk === "object" && __desk.state()', v => !v.camera.running && !v.tracking && v.camera.available === false, 40);
    await wait(500);
    const back = await poll('Sand.state()', v => v.frame >= 0, 10);
    const frames = await js('window.__desk0.roots.length');
    check('关闭摄像头回到舞蹈模式', mode() === 'studio' && !s?.tracking && frames > 1, {mode: mode(), frames, tracking: s?.tracking});
  }

  if (characters.includes('columbina')) await columbina();

  report.ok = report.checks.every(c => c.ok);
  fs.writeFileSync(path.join(dir, 'report.json'), JSON.stringify(report, null, 1));
  console.log(report.ok ? '[self-check] 全部通过' : '[self-check] 有失败项');
  app.exit(report.ok ? 0 : 1);

  // 哥伦比娅, switched to from the toolbar and back again at the end.
  async function columbina() {
    const bjs = code => bar().webContents.executeJavaScript(code, true);
    const pick = async id => {
      // The toolbar shows while the pointer is on her.
      const cb = win.getContentBounds();
      for (let i = 0; i < 20 && !bar()?.isVisible(); i++) { await mouse('mouseMove', cb.width / 2 + (i % 2), cb.height * 0.45); await wait(150); }
      const cards = await bjs(`(() => { document.getElementById('who').click();
        return [...document.querySelectorAll('#char-list .card')].map(b => ({id: b.dataset.id, name: b.querySelector('b').textContent, on: b.getAttribute('aria-pressed') === 'true'})); })()`);
      await wait(350);
      const shot = path.join(dir, 'characters.png');
      if (!fs.existsSync(shot) && bar()?.isVisible()) fs.writeFileSync(shot, (await bar().webContents.capturePage()).toPNG());
      await bjs(`document.querySelector('#char-list .card[data-id="${id}"]').click()`);
      const on = await poll('typeof __desk === "object" && __desk.character', v => v === id, 90);
      await wait(1500);
      return {cards, on};
    };
    const before = bounds(), box0 = herBox();
    const feet = before.y + before.height, middle = before.x + before.width * (box0[0] + box0[2]) / 2;
    const {cards, on} = await pick('columbina');
    check('角色面板列出桑多涅和哥伦比娅', cards.map(c => c.name).join() === '桑多涅,哥伦比娅' && cards[0].on && !cards[1].on, cards);
    const after = bounds(), box1 = herBox(), mid1 = after.x + after.width * (box1[0] + box1[2]) / 2;
    check('工具条换成哥伦比娅：脚的位置和中线不变', on === 'columbina' && character() === 'columbina' &&
          after.y + after.height === feet && Math.abs(mid1 - middle) <= 2 && Math.abs(after.width / after.height - aspect()) < 0.01,
          {character: on, bottom: [feet, after.y + after.height], middle: [Math.round(middle), Math.round(mid1)], size: [after.width, after.height]});
    // Standing with both hands down, not playing her demo, wings still.
    const look = () => js(`(() => { const v = __desk.state(), q = s => document.querySelector(s);
      return {playing: v.playing, face: v.face, wind: v.params.wind, calm: v.calm, windOn: v.windOn, flapAuto: q('#flap-auto')?.checked,
              hands: q('#hand-options button[aria-pressed="true"]')?.dataset.hand ?? null, arm: q('[data-arm][aria-pressed="true"]')?.dataset.arm ?? null}; })()`);
    const start = await startFrames();
    check('哥伦比娅：打开时只出现她本人（不闪举手的占位图）', start.frames > 20 && start.worst < 0.008, start);
    const v0 = await look();
    await wait(2000);
    const v1 = await look();
    report.columbina = {rest: [v0, v1]};
    check('哥伦比娅启动后双手垂下站着、不播演示、翅膀不自己扇', [v0, v1].every(v => !v.playing && v.face === 'auto' && v.flapAuto === false && v.hands === 'down'), [v0, v1]);
    const image = await wc.capturePage();
    fs.writeFileSync(path.join(dir, 'columbina.png'), image.toPNG());
    const st = alphaStats(image);
    check('哥伦比娅：窗口四角透明、人物在画面里', st.corners.every(a => a === 0) && st.covered > 0.15 && st.covered < 0.75,
          {corners: st.corners, covered: +st.covered.toFixed(3)});
    const box = opaqueBox(image), k0 = image.getSize().width / after.width;
    const measured = [box.x0 / k0 / after.width, box.y0 / k0 / after.height, (box.x1 + 1) / k0 / after.width, (box.y1 + 1) / k0 / after.height];
    report.columbina.box = measured.map(v => +v.toFixed(3));
    // Wind on, then off (only the blink and breath move: no head sway, no
    // wing flaps), then on again.
    const windy = await motion();
    wc.send('command', {type: 'wind', on: false}); await wait(1600);
    const calm = await look(), still = await motion();
    wc.send('command', {type: 'wind', on: true}); await wait(1600);
    const back = await look();
    check('哥伦比娅：有风时头发衣摆动，关风后静下来（不晃头）', v0.windOn && v0.wind === 100 && !v0.calm && windy > 2 * still && still < 0.08 &&
          calm.calm && !calm.windOn && back.windOn && !back.calm && back.wind === 100,
          {motion: {wind: windy, still}, off: calm, on: back});

    const geo = await js('({canvas: __desk.canvas(), head: __desk.head()})');
    const W = geo.canvas.width, H = geo.canvas.height, head = geo.head;
    await mouse('mouseMove', 4, 4); await wait(200);
    const corner = await js('__desk.classify(4, 4)'), cs = await js('__desk.state()');
    check('哥伦比娅：透明处点击穿透', !corner.opaque && !isInteractive(), {page: corner, interactive: isInteractive(), pageInteractive: cs.interactive, holding: cs.holding});
    await mouse('mouseMove', head.x, head.y); await wait(200);
    const onHead = await js(`__desk.classify(${head.x}, ${head.y})`);
    check('哥伦比娅：头部接收鼠标', onHead.opaque && onHead.head && onHead.player && isInteractive(), {page: onHead, interactive: isInteractive()});
    {
      const b0 = bounds();
      await drag(head.x, head.y, 40, -30);
      const b1 = bounds();
      check('哥伦比娅：拖头部不移动窗口', b1.x === b0.x && b1.y === b0.y, {dx: b1.x - b0.x, dy: b1.y - b0.y});
      await wait(600);
    }
    // Body: an opaque point below the head that is neither head nor hand.
    let body = null;
    for (const x of [W * 0.5, W * 0.44, W * 0.56]) {
      for (let y = head.y + head.ry + 10; y < H - 10 && !body; y += 8) {
        await mouse('mouseMove', x, y); await wait(40);
        const c = await js(`__desk.classify(${x}, ${y})`);
        if (c.opaque && !c.head && !c.hand) body = [x, y];
      }
      if (body) break;
    }
    if (body) {
      const b0 = bounds();
      await drag(body[0], body[1], 80, 50);
      const b1 = bounds();
      check('哥伦比娅：拖身体移动窗口', b1.x - b0.x === 80 && b1.y - b0.y === 50, {at: body.map(Math.round), dx: b1.x - b0.x, dy: b1.y - b0.y});
      win.setBounds(b0); await wait(300);
    } else check('哥伦比娅：拖身体移动窗口', false, '没找到身体位置');
    // A hand: the page shows a grab cursor over one (hands hang at her sides,
    // low in the window). They sway in the wind: take a point that is still
    // on the hand a moment later, not one on its edge.
    let hand = null;
    const onHand = async (x, y) => { await mouse('mouseMove', x, y); await wait(40); const c = await js(`__desk.classify(${x}, ${y})`); return c.opaque && c.hand; };
    search: for (let y = H * 0.97; y > H * 0.55; y -= 10) for (const x of [W * 0.2, W * 0.24, W * 0.28, W * 0.72, W * 0.76, W * 0.8]) {
      if (!await onHand(x, y)) continue;
      let steady = true;
      for (let i = 0; i < 3 && steady; i++) { await wait(250); steady = await onHand(x, y); }
      if (steady) { hand = [x, y]; break search; }
    }
    report.columbina.hand = hand;
    if (hand) {
      const b0 = bounds(), pose0 = await js('JSON.stringify(Columbina.handPose())');
      await mouse('mouseMove', hand[0], hand[1]); await wait(150);
      await mouse('mouseDown', hand[0], hand[1], {button: 'left', clickCount: 1});
      for (let i = 1; i <= 8; i++) await mouse('mouseMove', hand[0] - 4 * i, hand[1] - 6 * i, {modifiers: ['leftButtonDown']});
      await wait(300);
      const pose1 = await js('JSON.stringify(Columbina.handPose())');
      await mouse('mouseUp', hand[0] - 32, hand[1] - 48, {button: 'left', clickCount: 1});
      await wait(300);
      const b1 = bounds();
      check('哥伦比娅：拖手不移动窗口、手跟着动', b1.x === b0.x && b1.y === b0.y && pose0 !== pose1, {at: hand.map(Math.round), dx: b1.x - b0.x, dy: b1.y - b0.y});
      await wait(1200);
    } else check('哥伦比娅：拖手不移动窗口、手跟着动', false, '没找到手');
    // Gaze: a cursor far to the left and far to the right of the window.
    {
      const eyes = {x: Math.round(head.x - head.rx * 0.6), y: Math.round(head.y - head.ry * 0.05), width: Math.round(head.rx * 1.2), height: Math.round(head.ry * 0.5)};
      await mouse('mouseMove', 4, 4);
      wc.send('cursor', -3000, head.y); await wait(700);
      const l = await wc.capturePage(eyes);
      wc.send('cursor', W + 3000, head.y); await wait(700);
      const r = await wc.capturePage(eyes);
      const moved = difference(l, r), reduced = await js(`matchMedia('(prefers-reduced-motion: reduce)').matches`);
      check(reduced ? '哥伦比娅：眼睛跟着窗口外的鼠标（系统开了「减弱动态效果」）' : '哥伦比娅：眼睛跟着窗口外的鼠标', reduced || moved > 0.5,
            {moved: +moved.toFixed(2), reducedMotion: reduced});
    }
    // Camera, on her own page (no reload): follows, wide framing, back off.
    if (fakeCamera) {
      await js('window.__sameDocument = 1');
      const t0 = Date.now();
      await bjs(`document.getElementById('camera').click()`);
      let s = await poll('__desk.state()', v => v.camera.running && v.tracking && /跟随中/.test(v.camera.text), 60);
      const cap = await js('Columbina.capture()');
      report.columbina.camera = {seconds: (Date.now() - t0) / 1000, text: s?.camera.text, detail: s?.camera.detail, capture: cap};
      check('哥伦比娅：工具条开摄像头，面部和身体跟随', mode() === 'live' && s?.camera.running && s.tracking && cap.face && (await js('window.__sameDocument')) === 1,
            {mode: mode(), ...report.columbina.camera});
      if (s?.camera.running) {
        await wait(1500);
        fs.writeFileSync(path.join(dir, 'columbina_camera.png'), (await wc.capturePage()).toPNG());
        const shown = await js(`({card: getComputedStyle(document.querySelector('#cam')).display, preview: document.querySelector('#cap-show').getAttribute('aria-pressed')})`);
        check('哥伦比娅：摄像头模式不显示识别图', shown.card === 'none' && shown.preview === 'false', shown);
        await bjs(`document.getElementById('wide').click()`); await wait(600);
        const wide = await js(`({button: document.querySelector('#hand-wide').getAttribute('aria-pressed'), cam: !!window.ColumbinaCam.wide})`);
        await bjs(`document.getElementById('wide').click()`); await wait(400);
        check('哥伦比娅：工具条「双臂全景」', wide.button === 'true' && wide.cam, wide);
      }
      await bjs(`document.getElementById('camera').click()`);
      s = await poll('__desk.state()', v => !v.camera.running && !v.tracking && !v.camera.starting, 30);
      await wait(800);
      const end = await look();
      check('哥伦比娅：关闭摄像头，双手垂下、标准取景', mode() === 'studio' && !s?.tracking && end.hands === 'down' &&
            (await js(`document.querySelector('#hand-wide').getAttribute('aria-pressed')`)) !== 'true' && (await js('window.__sameDocument')) === 1,
            {mode: mode(), tracking: s?.tracking, hands: end.hands});
    }
    // Back to 桑多涅, standing as before.
    const {on: back2} = await pick('sandrone');
    const rest = await poll('Sand.state()', v => v.frame >= 0, 10), last = await js('window.__desk0.roots.length - 1');
    check('换回桑多涅：双手垂下站着', back2 === 'sandrone' && character() === 'sandrone' && rest?.frame === last && !rest.playing,
          {character: back2, frame: rest?.frame, rest: last});
  }
};
