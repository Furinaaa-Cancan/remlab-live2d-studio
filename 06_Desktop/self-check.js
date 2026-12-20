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

exports.run = async ({win, bar, dir, sizes, sizeOf, stills, aspect, isInteractive, camera, fakeCamera, mode}) => {
  fs.mkdirSync(dir, {recursive: true});
  const wc = win.webContents, js = code => wc.executeJavaScript(code, true);
  const report = {electron: process.versions.electron, chrome: process.versions.chrome, checks: [], points: {}};
  const check = (name, ok, detail) => {
    report.checks.push({name, ok: !!ok, detail});
    console.log(`${ok ? '通过' : '失败'}  ${name}  ${JSON.stringify(detail)}`);
  };
  console.log('[self-check] 页面就绪，开始检查');
  const bounds = () => win.getBounds();
  const mouse = async (type, x, y, extra = {}) => {
    const b = win.getContentBounds();
    wc.sendInputEvent({type, x: Math.round(x), y: Math.round(y), globalX: Math.round(b.x + x), globalY: Math.round(b.y + y), ...extra});
    await wait(type === 'mouseMove' ? 30 : 60);
  };
  const drag = async (x, y, dx, dy, steps = 10) => {
    await mouse('mouseMove', x, y); await wait(150);
    const o = win.getContentBounds(), gx = o.x + x, gy = o.y + y;
    const at = async (type, px, py, extra) => {
      const b = win.getContentBounds();
      wc.sendInputEvent({type, x: Math.round(px - b.x), y: Math.round(py - b.y), globalX: Math.round(px), globalY: Math.round(py), ...extra});
      await wait(type === 'mouseMove' ? 30 : 60);
    };
    await at('mouseDown', gx, gy, {button: 'left', clickCount: 1});
    for (let i = 1; i <= steps; i++) await at('mouseMove', gx + dx * i / steps, gy + dy * i / steps, {modifiers: ['leftButtonDown']});
    await at('mouseUp', gx + dx, gy + dy, {button: 'left', clickCount: 1});
    await wait(250);
  };

  let restShot = null;
  await wait(1500);
  // She starts standing with both hands down and does not dance on her own.
  {
    const first = await js('Sand.state()'), rest = await js('window.__deskRoots.length - 1');
    report.restShot = true;
    restShot = await wc.capturePage();
    await wait(2000);
    const later = await js('Sand.state()');
    check('启动后双手垂下站着、不自己跳舞', first.frame === rest && !first.playing && later.frame === rest && !later.playing,
          {frame: [first.frame, later.frame], rest, playing: [first.playing, later.playing]});
    wc.send('command', {type: 'play', on: true}); await wait(1200);
    const dancing = await js('Sand.state()');
    wc.send('command', {type: 'play', on: false}); await wait(500);
    const paused = await js('Sand.state()');
    check('暂停舞蹈后回到双手垂下', dancing.playing && dancing.frame !== rest && !paused.playing && paused.frame === rest,
          {dancing: [dancing.playing, dancing.frame], paused: [paused.playing, paused.frame]});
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
    const vr = await bjs(`document.getElementById('voice').getBoundingClientRect().toJSON()`);
    tb.webContents.sendInputEvent({type: 'mouseMove', x: Math.round(vr.x + vr.width / 2), y: Math.round(vr.y + vr.height / 2)});
    await wait(700);
    const tipNow = await bjs(`({on: document.getElementById('tip').classList.contains('on'), text: document.querySelector('#tip b').textContent})`);
    check('悬停按钮时弹出名字', tipNow.on && tipNow.text === '听一句语音', tipNow);
    fs.writeFileSync(path.join(dir, 'bar.png'), (await tb.webContents.capturePage()).toPNG());
    tb.webContents.sendInputEvent({type: 'mouseMove', x: 4, y: 4}); await wait(200);
    await bjs(`document.getElementById('voice').click()`); await wait(400);
    const spoke = (await js('__desk.state()')).voice;
    check('工具条按钮能用（语音）', spoke, spoke);
    await bjs(`document.getElementById('voice').click()`); await wait(300);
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
    const before = bounds();
    await drag(body[0], body[1], 80, 50);
    const after = bounds();
    check('拖身体移动窗口', after.x - before.x === 80 && after.y - before.y === 50,
          {dx: after.x - before.x, dy: after.y - before.y});
    win.setBounds(before); await wait(200);

    // A still double click on the body starts a voice line.
    await mouse('mouseMove', body[0], body[1]); await wait(150);
    for (let i = 0; i < 2; i++) {
      await mouse('mouseDown', body[0], body[1], {button: 'left', clickCount: i + 1});
      await mouse('mouseUp', body[0], body[1], {button: 'left', clickCount: i + 1});
    }
    await wait(300);
    const voice = (await js('__desk.state()')).voice;
    check('双击身体播放语音', voice, voice);
    await js('Sand.voice(false)'); await wait(200);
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
  check('眼睛跟着窗口外的鼠标', moved > 0.5, +moved.toFixed(2));

  // Frame rate: idle 30, forced 60 (60 is capped by the display refresh).
  await wait(2600);
  report.idleState = await js('__desk.state()');
  const idle = await js('__desk.fps(2000)');
  wc.send('command', {type: 'rate', value: '60'}); await wait(400);
  const full = await js('__desk.fps(2000)');
  wc.send('command', {type: 'rate', value: 'auto'});
  check('闲置约 30 帧', idle > 24 && idle < 34, +idle.toFixed(1));
  check('60 帧档', full > 48, +full.toFixed(1));

  // Wheel over the body scales the window about the pointer.
  if (body) {
    const before = bounds();
    await mouse('mouseMove', body[0], body[1]); await wait(150);
    for (let i = 0; i < 4; i++) { wc.sendInputEvent({type: 'mouseWheel', x: Math.round(body[0]), y: Math.round(body[1]), deltaX: 0, deltaY: 60}); await wait(60); }
    await wait(300);
    const grown = bounds();
    for (let i = 0; i < 4; i++) { wc.sendInputEvent({type: 'mouseWheel', x: Math.round(body[0]), y: Math.round(body[1]), deltaX: 0, deltaY: -60}); await wait(60); }
    await wait(300);
    const back = bounds();
    check('滚轮放大', grown.height > before.height && Math.abs(grown.width / grown.height - aspect) < 0.01, [before.height, grown.height]);
    check('滚轮缩小回去', Math.abs(back.height - before.height) <= 3, [grown.height, back.height]);
    win.setBounds(before); await wait(500);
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
  check('鼠标离开后工具条收起（约 1.2 秒）', !bar()?.isVisible(), {visible: !!bar()?.isVisible(), seconds: (Date.now() - leftAt) / 1000});

  // Camera mode, with a test clip as the camera: the toolbar button switches
  // to the live page, which starts the camera and follows; switching back
  // restores the dance page. Only the skeleton preview and the character are
  // captured, never the clip itself.
  if (fakeCamera) {
    // The page reloads in between; calls fail until the new one is ready.
    const poll = async (code, ok, seconds) => {
      let value = null;
      for (let t = Date.now(); Date.now() - t < seconds * 1000; await wait(400)) {
        try { value = await Promise.race([js(code), wait(2000).then(() => null)]); } catch { value = null; }
        if (value && ok(value)) return value;
      }
      return value;
    };
    const t0 = Date.now();
    await bar().webContents.executeJavaScript(`document.getElementById('camera').click()`, true);
    let s = await poll('typeof __desk === "object" && __desk.state()', v => v.camera.running && v.tracking && /跟随中/.test(v.camera.text), 60);
    report.camera = {seconds: (Date.now() - t0) / 1000, mode: mode(), text: s?.camera.text, detail: s?.camera.detail};
    check('工具条开摄像头：切到摄像头模式并进入跟随', mode() === 'live' && s?.camera.running && s.tracking && /跟随中/.test(s.camera.text), report.camera);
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
    const frames = await js('window.__deskRoots.length');
    check('关闭摄像头回到舞蹈模式', mode() === 'studio' && !s?.tracking && frames > 1, {mode: mode(), frames, tracking: s?.tracking});
  }

  report.ok = report.checks.every(c => c.ok);
  fs.writeFileSync(path.join(dir, 'report.json'), JSON.stringify(report, null, 1));
  console.log(report.ok ? '[self-check] 全部通过' : '[self-check] 有失败项');
  app.exit(report.ok ? 0 : 1);
};
