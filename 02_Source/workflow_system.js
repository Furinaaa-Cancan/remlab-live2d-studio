// Figures 17, 20 and 22–25: loops, the recorded run of the face algorithm, its
// solver, the two response charts and the scripted scene. Every value comes
// from 03_Assets/Workflow/readings.json except the spring curves, which are
// integrated here from the parameters in use.
(() => {
'use strict';
const root = document.getElementById('workflow');
if (!root) return;
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const NS = 'http://www.w3.org/2000/svg';
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const node = (parent, tag, attrs = {}, text) => {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text != null) e.textContent = text;
  parent.appendChild(e);
  return e;
};
const near = (el, run, margin = '700px 0px') => new IntersectionObserver((entries, observer) => {
  if (entries.some(e => e.isIntersecting)) { observer.disconnect(); run(); }
}, {rootMargin: margin}).observe(el);
const seen = (el, on, off, threshold = .35) => new IntersectionObserver(entries => {
  entries.at(-1).isIntersecting ? on() : off?.();
}, {threshold}).observe(el);

// ---- Navigation: mark the part on screen.
const links = [...root.querySelectorAll('.wf-nav a')];
const marks = links.map(a => root.querySelector(a.getAttribute('href')));
let queued = false;
function locate() {
  queued = false;
  let current = 0;
  marks.forEach((m, i) => { if (m && m.getBoundingClientRect().top < innerHeight * .35) current = i; });
  if (links[current].hasAttribute('aria-current')) return;
  links.forEach((a, i) => i === current ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
  const bar = links[0].parentElement, a = links[current];
  bar.scrollTo({left: a.offsetLeft - (bar.clientWidth - a.offsetWidth) / 2, behavior: still ? 'auto' : 'smooth'});
}
addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(locate); } }, {passive: true});
locate();

// ---- Figure 17 loops while it is on screen.
root.querySelectorAll('video.wf-loop').forEach(v => {
  if (still) { v.controls = true; return; }
  seen(v, () => { v.preload = 'auto'; v.play().catch(() => { v.controls = true; }); }, () => v.pause(), .2);
});

let readings;
const source = document.getElementById('wf-readings');
const load = () => readings ||= source.dataset.src
  ? fetch(source.dataset.src).then(r => { if (!r.ok) throw new Error('Readings: ' + r.status); return r.json(); })
  : Promise.resolve(JSON.parse(source.textContent));

// A clip is fetched whole, so seeking works on any server and from file://.
async function clip(video, address) {
  const blob = await (await fetch(address)).blob();
  video.src = URL.createObjectURL(blob);
  await new Promise((ok, no) => { video.onloadeddata = ok; video.onerror = () => no(new Error('This browser cannot play the clip')); });
}
// Shared transport: play button, slider, time, autoplay while visible.
function transport(box, video, address, paint, first = 0) {
  const button = box.querySelector('.play'), slider = box.querySelector('input[type=range]'), output = box.querySelector('output');
  let ready = false, held = still, visible = false;
  const label = () => { button.textContent = video.paused ? 'Play' : 'Pause'; button.setAttribute('aria-pressed', String(!video.paused)); };
  const show = () => { output.textContent = video.currentTime.toFixed(1) + ' s'; paint(video.currentTime); };
  const tick = () => { show(); if (!video.paused) requestAnimationFrame(tick); };
  video.addEventListener('play', () => { label(); requestAnimationFrame(tick); });
  video.addEventListener('pause', label);
  video.addEventListener('seeked', show);
  const start = clip(video, address).then(() => {
    ready = true;
    // The still stays until a frame of the clip has been painted.
    video.addEventListener('seeked', () => box.classList.add('live'), {once: true});
    video.currentTime = held ? first : 0;
    if (visible && !held) video.play().catch(label);
  })
    .catch(error => { button.disabled = slider.disabled = true; output.textContent = 'Still picture'; console.warn(error.message); });
  button.addEventListener('click', () => { if (!ready) return; held = !video.paused; held ? video.pause() : video.play(); });
  const seek = t => { held = true; start.then(() => { if (!ready) return; video.pause(); video.currentTime = t; }); };
  seen(box, () => { visible = true; if (ready && !held) video.play().catch(label); }, () => { visible = false; video.pause(); }, .25);
  return {seek, slider};
}

// ---- Figure 20: the recorded run.
const run = document.getElementById('wf-run');
near(run, async () => {
  const data = (await load()).run;
  const views = [...run.querySelectorAll('canvas')].map(c => c.getContext('2d'));
  const video = Object.assign(document.createElement('video'), {muted: true, loop: true, playsInline: true});
  const row = (box, name) => {
    const r = document.createElement('div');
    r.innerHTML = '<span></span><i><b></b></i>';
    r.firstChild.textContent = name;
    box.appendChild(r);
    return r;
  };
  // One signed bar per reading, scaled to its largest value in the run.
  const mms = data.readings.map((n, k) => {
    const r = row(run.querySelector('.mms .rows'), n);
    r.appendChild(document.createElement('em'));
    return {row: r, bar: r.querySelector('b'), text: r.lastChild, most: Math.max(...data.mm[k].map(Math.abs))};
  });
  const emos = data.emotions.map(n => row(run.querySelector('.emos .rows'), n));
  const chips = [...run.querySelectorAll('.chips button')];
  const value = (list, at) => {
    const k = clamp(at / data.step, 0, list.length - 1), i = Math.floor(k), j = Math.min(list.length - 1, i + 1);
    return list[i] + (list[j] - list[i]) * (k - i);
  };
  const values = (rows, table, at) => {
    let top = -1, most = 35;
    rows.forEach((r, n) => {
      const v = value(table[n], at);
      r.querySelector('b').style.width = clamp(v, 0, 100) + '%';
      r.classList.toggle('on', v > 12);
      if (v > most) { most = v; top = n; }
    });
    return top;
  };
  function paint(t) {
    if (video.readyState > 1) {
      const s = video.videoHeight;
      views.forEach((g, n) => g.drawImage(video, n * s, 0, s, s, 0, 0, g.canvas.width, g.canvas.height));
    }
    read(t * data.fps);
  }
  function read(at) {
    mms.forEach((r, n) => {
      const v = value(data.mm[n], at), w = 50 * Math.abs(v) / r.most;
      r.bar.style.width = w + '%';
      r.bar.style.left = (v < 0 ? 50 - w : 50) + '%';
      r.text.textContent = (v < -.05 ? '\u2212' : v > .05 ? '+' : '') + Math.abs(v).toFixed(1);
      r.row.classList.toggle('on', Math.abs(v) >= 1);
    });
    const top = values(emos, data.emo, at);
    emos.forEach((r, n) => r.classList.toggle('lead', n === top));
    control.slider.value = Math.round(at);
    chips.forEach(b => b.setAttribute('aria-pressed', String(Math.abs(b.dataset.frame - data.first - at) < 16)));
  }
  const control = transport(run, video, run.dataset.take, paint, Number(run.querySelector('.ctl input').value) / data.fps);
  read(Number(control.slider.value));
  const go = f => control.seek(clamp(f, 0, 619) / data.fps + .001);
  control.slider.addEventListener('input', () => go(Number(control.slider.value)));
  chips.forEach(b => b.addEventListener('click', () => go(b.dataset.frame - data.first)));
});

// ---- Figure 22: the solver, one real intermediate state per step. The first
// `split` steps fit the landmarks, the rest fit the readings.
const solve = document.getElementById('wf-solve');
near(solve, async () => {
  const data = (await load()).solve;
  const svg = solve.querySelector('svg'), slider = solve.querySelector('input'), output = solve.querySelector('output');
  const lines = [[0,16],[17,21],[22,26],[27,30],[31,35],[36,41,1],[42,47,1],[48,59,1],[60,67,1]];
  const at = (move, k) => [165 + (data.rest[3*k] + move[3*k]) * 2.02, 172 + (data.rest[3*k+1] + move[3*k+1] + 254) * 2.02];
  const path = (move, skip = 0) => lines.slice(skip).map(([a, b, closed]) => {
    let d = '';
    for (let k = a; k <= b; k++) d += (k === a ? 'M' : 'L') + at(move, k).map(v => v.toFixed(1)).join(' ');
    return d + (closed ? 'Z' : '');
  }).join('');
  const zero = new Array(204).fill(0);
  node(svg, 'path', {d: path(zero), class: 'rest'});
  const gaps = node(svg, 'path', {class: 'gap'});
  node(svg, 'path', {d: path(data.target), class: 'goal'});
  const now = node(svg, 'path', {class: 'now'});
  const names = solve.querySelector('.mix'), errors = [...solve.querySelectorAll('.err')];
  const bars = Array.from({length: 5}, () => { const e = document.createElement('div'); e.innerHTML = '<span></span><i><b></b></i>'; names.appendChild(e); return e; });
  const last = data.steps.length - 1;
  const order = data.weights[last].map((w, i) => [w + data.weights[data.split - 1][i], i]).sort((a, b) => b[0] - a[0]).slice(0, 5).map(a => a[1]);
  function show(q) {
    const i = Math.min(last, Math.floor(q)), j = Math.min(last, i + 1), u = q - i;
    const mix = (a, b) => a.map((v, k) => v + (b[k] - v) * u), move = mix(data.steps[i], data.steps[j]);
    now.setAttribute('d', path(move, 1));
    let d = '';
    for (let k = 17; k < 68; k++) { const a = at(move, k), b = at(data.target, k); d += 'M' + a.map(v => v.toFixed(1)).join(' ') + 'L' + b.map(v => v.toFixed(1)).join(' '); }
    gaps.setAttribute('d', d);
    [data.error, data.gap].forEach((list, k) => {
      errors[k].firstChild.textContent = (list[i] + (list[j] - list[i]) * u).toFixed(1);
      errors[k].classList.toggle('on', (q > data.split - 1) === (k === 1));
    });
    const w = mix(data.weights[i], data.weights[j]);
    order.forEach((n, k) => { bars[k].firstChild.textContent = data.names[n]; bars[k].querySelector('b').style.width = clamp(w[n], 0, 100) + '%'; });
    slider.value = Math.round(q);
    output.textContent = Math.round(q) + ' / ' + last;
  }
  show(last);
  let from = 0;
  function play(t) {
    if (!from) return;
    // The first eight steps hardly move the mouth, so they pass quickly.
    // The second solve is short, so it runs slower.
    const s = (t - from) / 1000, a = s < .8 ? s * 10 : 8 + (s - .8) * 5.2, end = data.split - 1, q = a < end ? a : end + (a - end) * .5;
    show(Math.min(last, q));
    if (q < last) requestAnimationFrame(play); else from = 0;
  }
  const replay = () => { from = performance.now(); requestAnimationFrame(play); };
  solve.querySelector('button').addEventListener('click', replay);
  slider.addEventListener('input', () => { from = 0; show(Number(slider.value)); });
  if (!still) seen(solve, () => { if (!solve.dataset.done) { solve.dataset.done = 1; replay(); } }, null, .6);
});

// ---- Figures 23 and 24: line charts with a crosshair.
function chart(box, o) {
  const W = box.clientWidth < 480 ? 390 : 620, H = 262, L = 36, R = 14, T = 16, B = 40;
  const svg = node(box, 'svg', {viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': o.label});
  const X = v => L + (W - L - R) * (v - o.x[0]) / (o.x[1] - o.x[0]), Y = v => H - B - (H - T - B) * (v - o.y[0]) / (o.y[1] - o.y[0]);
  for (const v of o.yticks) {
    node(svg, 'path', {d: `M${L} ${Y(v)}H${W - R}`, class: v ? 'grid' : 'axis'});
    node(svg, 'text', {x: L - 8, y: Y(v) + 4, 'text-anchor': 'end'}, v);
  }
  for (const v of o.xticks) node(svg, 'text', {x: X(v), y: H - B + 18, 'text-anchor': 'middle'}, v);
  node(svg, 'text', {x: W - R, y: H - 4, 'text-anchor': 'end'}, o.xlabel);
  for (const m of o.marks || []) {
    node(svg, 'path', {d: m.y != null ? `M${L} ${Y(m.y)}H${W - R}` : `M${X(m.x)} ${T}V${H - B}`, class: 'mark'});
    node(svg, 'text', {x: m.y != null ? W - R : X(m.x) + 6, y: m.y != null ? Y(m.y) - 6 : T + 10, 'text-anchor': m.y != null ? 'end' : 'start', class: 'note'}, m.text);
  }
  for (const s of o.series) {
    node(svg, 'path', {d: s.points.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join(''), class: 'curve', style: `--c:${s.color}`});
    const [x, y, anchor] = s.at;
    node(svg, 'circle', {cx: X(x) + (anchor === 'end' ? 4 : -4), cy: Y(y) - 4, r: 4, fill: s.color});
    node(svg, 'text', {x: X(x) + (anchor === 'end' ? -5 : 5), y: Y(y), 'text-anchor': anchor, class: 'name'}, s.name);
  }
  const cross = node(svg, 'path', {class: 'cross'}), dots = o.series.map(s => node(svg, 'circle', {r: 4.5, class: 'dot', style: `--c:${s.color}`}));
  const tip = document.createElement('div');
  tip.className = 'tip';
  box.appendChild(tip);
  const hide = () => { tip.classList.remove('on'); cross.setAttribute('d', ''); dots.forEach(d => d.setAttribute('visibility', 'hidden')); };
  hide();
  svg.addEventListener('pointermove', e => {
    const r = svg.getBoundingClientRect(), x = clamp(o.x[0] + ((e.clientX - r.left) / r.width * W - L) / (W - L - R) * (o.x[1] - o.x[0]), ...o.x);
    cross.setAttribute('d', `M${X(x)} ${T}V${H - B}`);
    const rows = o.series.map((s, n) => {
      let i = s.points.findIndex(p => p[0] >= x);
      if (i < 0) i = s.points.length - 1;
      const p = s.points[i];
      dots[n].setAttribute('visibility', 'visible'); dots[n].setAttribute('cx', X(p[0])); dots[n].setAttribute('cy', Y(p[1]));
      return `<span><i style="background:${s.color}"></i>${s.name} <b>${p[1].toFixed(2)}</b></span>`;
    });
    tip.innerHTML = `<b>${x.toFixed(2)} s</b>` + rows.join('');
    tip.classList.add('on');
    tip.style.left = clamp((X(x) / W) * r.width + 12, 0, r.width - tip.offsetWidth - 4) + 'px';
  });
  svg.addEventListener('pointerleave', hide);
}
near(document.getElementById('wf-hold'), async () => {
  const d = (await load()).hold;
  const line = a => a.map((v, i) => [i / 30 - d.start, v]);
  chart(document.getElementById('wf-hold'), {
    label: 'Accepted anger over time. The brief flash peaks at 0.47, the held scowl rises to 1.',
    x: [-.1, 1.8], y: [0, 1.08], xticks: [0, .5, 1, 1.5], yticks: [0, .5, 1], xlabel: 'seconds after the scowl begins',
    marks: [{y: .5, text: 'accepted'}, {x: .73, text: 'mark appears'}],
    series: [{name: 'Held', color: '#b93341', points: line(d.held), at: [.45, .84, 'start']},
             {name: 'Flash, 0.2 s', color: '#2084a8', points: line(d.brief), at: [.79, .25, 'start']}]});
});
near(document.getElementById('wf-springs'), () => {
  const response = (hz, zeta) => {
    const w = 2 * Math.PI * hz, h = 1 / 960, out = [];
    let x = 0, v = 0;
    for (let i = 0; i <= 960; i++) {
      if (i % 8 === 0) out.push([i * h, x]);
      v += h * (w * w * (1 - x) - 2 * zeta * w * v); x += h * v;
    }
    return out;
  };
  chart(document.getElementById('wf-springs'), {
    label: 'Step responses of the mouth, eyelid and cheek springs',
    x: [0, 1], y: [0, 1.36], xticks: [0, .25, .5, .75, 1], yticks: [0, .5, 1], xlabel: 'seconds after a sudden change',
    series: [{name: 'Mouth, 9.5 Hz, ζ 0.82', color: '#b93341', points: response(9.5, .82), at: [.36, .34, 'start']},
             {name: 'Eyelid, 5.5 Hz, ζ 0.62', color: '#2084a8', points: response(5.5, .62), at: [.36, .2, 'start']},
             {name: 'Cheek, 3.3 Hz, ζ 0.38', color: '#a87b22', points: response(3.3, .38), at: [.36, .06, 'start']}]});
});

// ---- Figure 25: script and scene.
const act = document.getElementById('wf-act');
near(act, () => {
  const video = act.querySelector('video'), list = act.querySelector('.wf-beats'), beats = [...list.children];
  const line = act.querySelector('.stage p'), lines = JSON.parse(line.dataset.lines);
  let current = -1;
  function paint(t) {
    control.slider.value = t;
    const words = lines.find(([a, b]) => t >= a && t < b);
    line.textContent = words ? words[2] : '';
    let k = 0;
    beats.forEach((b, i) => { if (t >= Number(b.dataset.at)) k = i; });
    if (k === current) return;
    current = k;
    beats.forEach((b, i) => b.toggleAttribute('data-on', i === k));
    const b = beats[k];
    list.scrollTo({top: b.offsetTop - list.clientHeight / 2 + b.offsetHeight / 2, behavior: still ? 'auto' : 'smooth'});
  }
  const control = transport(act, video, act.dataset.take, paint);
  control.slider.addEventListener('input', () => control.seek(Number(control.slider.value)));
  beats.forEach(b => b.querySelector('button').addEventListener('click', () => control.seek(Number(b.dataset.at) + .3)));
  beats[0].toggleAttribute('data-on', true);
});
})();
