// Figures 1–5, 12 and 13 share the selected character's own source material.
// The Sandrone case study retains its own materials when the comparison changes.
(() => {
'use strict';
const root = document.getElementById('workflow');
if (!root) return;
const main = document.querySelector('main[data-player]');
const requested = new URL(location.href).searchParams.get('character');
root.dataset.character = (requested || main?.dataset.player) === 'columbina' ? 'columbina' : 'sandrone';

// The player fills the first viewport. Its bottom edge can already intersect
// the poster at scrollY=0, especially when the mobile toolbar changes height.
window.addEventListener('scroll', mount, {passive: true});
window.addEventListener('hashchange', mount);
mount();

function mount(event) {
  const target = document.getElementById(location.hash.slice(1));
  const linked = root.contains(target);
  if (main && window.scrollY <= 0 && !linked) return;
  window.removeEventListener('scroll', mount);
  window.removeEventListener('hashchange', mount);
  for (const media of root.querySelectorAll('img[data-src], video[data-src]')) {
    if (media.dataset.poster) media.poster = media.dataset.poster;
    media.src = media.dataset.src;
  }
  figures();
  handStudy();
  // A link clicked before mounting used the shorter, unpopulated layout.
  if (event && linked) target.scrollIntoView();
}

function figures() {
const WFGL = createWorkflowGL();
const M = JSON.parse(document.getElementById('wf-meta').textContent);
const C = JSON.parse(document.getElementById('wf-columbina').textContent);
const [CW, CH] = M.canvas;
const AI = M.atlas.items, AZ = M.atlas.size, FI = M.figures.items, FZ = M.figures.size;
const REDUCE = matchMedia('(prefers-reduced-motion: reduce)').matches;
const $ = (s, el = root) => el.querySelector(s);
const $$ = (s, el = root) => [...el.querySelectorAll(s)];
const h = (tag, cls, parent, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
};
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const fmt = n => Math.round(n).toLocaleString('en-US');
const SVG = 'http://www.w3.org/2000/svg';
const sv = (tag, attrs = {}, parent) => {
  const e = document.createElementNS(SVG, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
};

// Colours: Flow lineage by first-split root, parts by their final group.
const T = {hair: '198 146 46', face: '214 80 112', cos: '110 90 220', neck: '22 150 140', flow: '32 132 168', grey: '150 160 170'};
const GROUP_TONE = [T.hair, T.face, T.cos, T.neck];
const ROOT_TONE = {L4: T.hair, L3: '214 120 52', L2: T.face, L1: T.cos, BG: T.grey};
function lineage(record) {
  const parents = {};
  for (const [p, a, b] of record.flow.rounds) parents[a] = parents[b] = p;
  const origin = k => { while (parents[k]) k = parents[k]; return k; };
  const tone = k => ROOT_TONE[origin(k)] || T.flow;
  return {parents, origin, tone};
}
const original = lineage(M);
const flowName = k => k === 'BG' ? 'Background' : k[0] === 'L' ? 'Layer ' + k[1]
  : 'Layer ' + k[0] + [...k.slice(1)].map(c => c === 'F' ? ' · Front' : ' · Back').join('');
const fkey = k => k === 'BG' ? 'BG' : 'f:' + k;

// ---------------------------------------------------------------- assets
let atlas = null;
const waiting = [];
const whenReady = f => atlas ? f() : waiting.push(f);
function loadAtlas() {
  root.style.setProperty('--wf-atlas', `url("${root.dataset.atlas}")`);
  root.style.setProperty('--wf-figs', `url("${root.dataset.figures}")`);
  const img = new Image();
  img.decoding = 'async';
  img.src = root.dataset.atlas;
  const done = () => { atlas = img; root.classList.remove('wf-wait'); waiting.splice(0).forEach(f => f()); };
  img.decode ? img.decode().then(done, done) : (img.onload = done);
}
loadAtlas();

function sprite(el, it, k, size = AZ) {
  const [ax, ay] = it.a, f = k / it.s;
  el.style.width = it.w * k + 'px';
  el.style.height = it.h * k + 'px';
  el.style.backgroundImage = 'var(--wf-atlas)';
  el.style.backgroundSize = `${size[0] * f}px ${size[1] * f}px`;
  el.style.backgroundPosition = `${-ax * f}px ${-ay * f}px`;
}
function figSprite(el, key) {
  const [ax, ay, aw, ah] = FI[key].a;
  el.style.aspectRatio = aw + ' / ' + ah;
  el.style.backgroundImage = 'var(--wf-figs)';
  el.style.backgroundSize = `${FZ[0] / aw * 100}% ${FZ[1] / ah * 100}%`;
  el.style.backgroundPosition = `${ax / (FZ[0] - aw) * 100}% ${ay / (FZ[1] - ah) * 100}%`;
}
$$('[data-fig]').forEach(el => figSprite(el, el.dataset.fig));

// Reveal-on-scroll for sections.
const rise = new IntersectionObserver(es => es.forEach(e => {
  if (e.isIntersecting) { e.target.classList.add('in'); rise.unobserve(e.target); }
}), {rootMargin: '0px 0px -8% 0px'});
$$('.wf-rise').forEach(el => rise.observe(el));

// Figure 15 loops while it is on screen; with reduced motion it waits for
// the viewer to press play.
$$('video.wf-nine').forEach(v => {
  if (REDUCE) { v.controls = true; return; }
  new IntersectionObserver(es => {
    if (es[0].isIntersecting) { v.preload = 'auto'; v.play().catch(() => { v.controls = true; }); }
    else v.pause();
  }, {threshold: .2}).observe(v);
});

// ---------------------------------------------------------------- 3D stack
// Layers are placed by canvas coordinates, ordered front to back, and pulled
// apart along z by `explode`. New layers start where their parent was.
class Stack {
  constructor(box, o = {}) {
    this.o = Object.assign({view: [0, 0, CW, CH], fit: .8, depth: 560, gap: 120, rx: 12, ry: -30, sway: 4, labels: false, ox: 0, flat: 1}, o);
    this.box = box;
    this.sheet = M;
    this.scene = h('div', 'wf-scene', box);
    this.rig = h('div', 'wf-rig', this.scene);
    this.els = new Map();
    this.n = 0; this.e = 0; this.et = 0;
    this.rx = this.o.rx; this.ry = this.o.ry; this.rxT = this.o.rx; this.ryT = this.o.ry;
    this.dx = 0; this.dy = 0; this.k = 1; this.w = 0; this.visible = false; this.raf = 0; this.t0 = performance.now();
    new ResizeObserver(() => this.layout()).observe(box);
    new IntersectionObserver(es => { this.visible = es[0].isIntersecting; if (this.visible) this.kick(); }).observe(box);
    let p = null;
    this.scene.addEventListener('pointerdown', ev => {
      p = {x: ev.clientX, y: ev.clientY, dx: this.dx, dy: this.dy};
      this.scene.setPointerCapture(ev.pointerId);
      this.onUser && this.onUser();
    });
    this.scene.addEventListener('pointermove', ev => {
      if (!p) return;
      this.dx = clamp(p.dx + (ev.clientX - p.x) * .35, -70, 70);
      this.dy = clamp(p.dy - (ev.clientY - p.y) * .25, -30, 30);
      this.kick();
    });
    const up = () => { p = null; };
    this.scene.addEventListener('pointerup', up);
    this.scene.addEventListener('pointercancel', up);
  }
  useSheet(record) {
    this.rig.replaceChildren();
    this.els.clear();
    this.sheet = record;
    this.box.style.setProperty('--wf-atlas','var(--wf-selected)');
  }
  layout() {
    const r = this.box.getBoundingClientRect();
    const [, , vw, vh] = this.o.view;
    if (!r.width) return;
    this.w = r.width;
    this.k = Math.min(r.width / vw, r.height / vh) * this.o.fit;
    for (const s of this.els.values()) this.place(s);
    this.kick();
  }
  place(s) {
    const k = this.k, [vx, vy, vw, vh] = this.o.view, cx = vx + vw / 2, cy = vy + vh / 2;
    if (s.key === 'BG') {
      s.el.style.width = CW * k + 'px';
      s.el.style.height = CH * k + 'px';
      s.x = -cx * k; s.y = -cy * k;
    } else {
      const it = this.sheet.atlas.items[s.key];
      sprite(s.el, it, k, this.sheet.atlas.size);
      s.x = (it.x - cx) * k; s.y = (it.y - cy) * k;
    }
    s.dirty = true;
  }
  set(list) {
    const keep = new Set(list.map(i => i.key));
    for (const s of this.els.values()) if (!keep.has(s.key)) { s.ot = 0; s.dead = true; s.el.classList.remove('hot'); }
    const n = list.length;
    list.forEach((it, i) => {
      let s = this.els.get(it.key);
      if (!s) {
        const el = h('div', 'wf-l' + (it.key === 'BG' ? ' bgp' : ''));
        if (it.key === 'BG') el.style.setProperty('--bgc', this.sheet.bg);
        s = {key: it.key, el, z: 0, o: 0, idx: i};
        const src = it.from && this.els.get(it.from);
        if (src) { s.z = src.z; s.o = Math.max(src.o, .001); }
        this.els.set(it.key, s);
        this.place(s);
        // A layer just cut from its parent gets a light sweep, masked to its pixels.
        if (src && !REDUCE && it.key !== 'BG') {
          const st = el.style;
          for (const k of ['maskImage', 'webkitMaskImage']) st[k] = st.backgroundImage;
          for (const k of ['maskSize', 'webkitMaskSize']) st[k] = st.backgroundSize;
          for (const k of ['maskPosition', 'webkitMaskPosition']) st[k] = st.backgroundPosition;
          st.maskRepeat = st.webkitMaskRepeat = 'no-repeat';
          el.classList.add('cut');
          setTimeout(() => { el.classList.remove('cut'); for (const k of ['maskImage', 'webkitMaskImage']) st[k] = ''; }, 900);
        }
      }
      s.dead = false; s.idx = i; s.ot = it.o == null ? 1 : it.o; s.dirty = true;
      s.el.style.setProperty('--tone', it.tone || '255 255 255');
      s.el.classList.toggle('hot', !!it.hot);
      if (this.o.labels && it.label) {
        let tag = s.el.querySelector('.tagl');
        if (!tag) tag = h('span', 'tagl', s.el);
        tag.textContent = it.label;
      }
    });
    // DOM order back to front, so coplanar layers paint like the flat image.
    [...list].reverse().forEach(it => this.rig.appendChild(this.els.get(it.key).el));
    this.n = n;
    this.kick();
  }
  kick() { if (!this.raf && this.visible) this.raf = requestAnimationFrame(t => this.tick(t)); }
  tick(t) {
    this.raf = 0;
    const n = this.n, gap = n > 1 ? Math.min(this.o.gap, this.o.depth / (n - 1)) : 0;
    const a = REDUCE ? 1 : .085;
    let moving = Math.abs(this.et - this.e) > .002;
    this.e += (this.et - this.e) * a;
    const sway = REDUCE ? 0 : Math.sin((t - this.t0) / 2600) * this.o.sway * this.e;
    const rx = this.rxT + this.dy, ry = this.ryT + this.dx + sway;
    moving = moving || Math.abs(rx - this.rx) > .02 || Math.abs(ry - this.ry) > .02 || (sway !== 0);
    this.rx += (rx - this.rx) * a; this.ry += (ry - this.ry) * a;
    // Exploded stacks lean left under rotateY, so they shift right as they open;
    // flat stacks are drawn a little larger.
    const sc = 1 + (this.o.flat - 1) * (1 - this.e);
    this.rig.style.transform = `translateX(${(this.o.ox * this.e * this.w).toFixed(1)}px) scale(${sc.toFixed(4)}) rotateX(${this.rx.toFixed(2)}deg) rotateY(${this.ry.toFixed(2)}deg)`;
    this.rig.style.setProperty('--edge', (this.e * .42).toFixed(3));
    this.rig.style.setProperty('--lab', clamp(this.e * 2 - 1, 0, 1).toFixed(3));
    for (const s of [...this.els.values()]) {
      const zt = s.dead ? s.z : ((n - 1) / 2 - s.idx) * gap * this.e;
      const dz = zt - s.z, dop = s.ot - s.o;
      if (Math.abs(dz) > .05 || Math.abs(dop) > .004 || s.dirty) {
        s.z += dz * (REDUCE ? 1 : .11);
        s.o += dop * (REDUCE ? 1 : .14);
        s.el.style.transform = `translate3d(${s.x.toFixed(1)}px,${s.y.toFixed(1)}px,${s.z.toFixed(2)}px)`;
        s.el.style.opacity = s.o.toFixed(3);
        s.dirty = false;
        moving = true;
      }
      if (s.dead && s.o < .015) { s.el.remove(); this.els.delete(s.key); }
    }
    if (moving && this.visible) this.kick();
  }
  pose(e, rx = this.o.rx, ry = this.o.ry) { this.et = e; this.rxT = rx; this.ryT = ry; this.kick(); }
}

// ---------------------------------------------------------------- stage lists
const first5 = M.flow.first.map(k => ({key: fkey(k), from: 'portrait', tone: ROOT_TONE[k]}));
function flowList(record, round) {
  const {first, rounds, order12} = record.flow;
  if (round > rounds.length) return order12;
  const keys = [...first];
  for (const [parent, a, b] of rounds.slice(0,round)) {
    keys.splice(keys.indexOf(parent), 1, a, b);
  }
  return keys;
}
const list12 = M.flow.order12.map(k => ({key: fkey(k), from: fkey(original.origin(k)), tone: original.tone(k)}));
const EYE_TONES = [T.face, T.hair, T.flow, '190 200 210'];
const list15 = [];
for (const it of list12) {
  if (it.key === 'f:2FF') M.eyes.forEach((e, i) => list15.push({key: `e:${i + 1}`, from: 'f:2FF', tone: EYE_TONES[i]}));
  else list15.push({...it, from: undefined});
}
const toneOf15 = Object.fromEntries(list15.map(i => [i.key, i.tone]));
const list28 = M.refined.map(r => r.bg ? {key: 'BG', tone: T.grey} : {key: r.key, from: r.from, tone: toneOf15[r.from] || T.flow});
function partsList(model, all = false) {
  const list = model.parts.filter(p => all || p.on).map(p => ({
    key: p.key, from: p.from || undefined, pop: !!p.src, tone: GROUP_TONE[p.group]
  }));
  return [...list, {key: 'BG', tone: T.grey}];
}
const N0 = M.flow.names;
const pad3 = n => String(n).padStart(3, '0');

// ---------------------------------------------------------------- Figure 1
const sandNames = {};
sandNames.portrait = ['Codex illustration', '1122 × 1402 source · 960 × 1200 canvas'];
for (const k in N0) sandNames[fkey(k)] = [N0[k], flowName(k)];
M.eyes.forEach((e, i) => { sandNames[`e:${i + 1}`] = [e.name, `Flow native ${e.native[0]} × ${e.native[1]}`]; });
M.refined.forEach((r, i) => { sandNames[r.key] = [r.name, `Refined layer ${String(i + 1).padStart(2, '0')} of 28`]; });
const SRC = {NB3: 'synthesised by Nano Banana 3', Flow: 'mapped from the Flow inner-hair texture'};
M.parts.forEach(p => {
  sandNames[p.key] = [`#${pad3(p.num)} · ${p.name}`, `${M.groups[p.group]} · ${p.sub}${p.on ? '' : ' · hidden replacement part'}${p.src ? ' · ' + SRC[p.src] : ''}`];
});
sandNames.BG = ['Background', 'Off-white, 960 × 1200'];

const sandStages = [
  {n: '1', short: 'Source', name: 'Source illustration', d: 'The selected v04 illustration, registered to the 960 × 1200 working canvas of Flow.', list: [{key: 'portrait', tone: T.grey}], mode: 'flat'},
  {n: '5', short: 'Flow', name: 'Initial Flow extraction', d: 'The initial Image Extract yields five layers: headdress, hair, face and neck, body, and background.', list: first5, mode: 'stack'},
  {n: '12', short: 'Cuts', name: 'Seven scissor operations', d: 'One layer is separated per round; each operation adds two layers and removes one.', list: list12, mode: 'stack'},
  {n: '15', short: 'Eyes', name: 'Second eye split', d: 'The transparent eye layer is processed again by Flow and returns as lash lines, highlights, iris and sclera.', list: list15, mode: 'stack'},
  {n: '28', short: 'Refine', name: 'Python refinement', d: 'Connected components separate left from right and upper from lower parts; the frontal composite is unchanged (0 px).', list: list28, mode: 'stack'},
  {n: '103+1', short: 'Parts', name: '103 parts + background', d: 'Segmentation along partings, curls and overlaps yields 103 independently articulated parts, shown here separated by group.', list: partsList(M), mode: 'bands'},
  {n: '103', short: 'Catalogue', name: 'Catalogue of all parts', d: 'All 103 parts in PSD order, numbered and framed by group, including the 9 hidden replacement parts. Hovering over a part indicates its position on the character.', list: partsList(M, true), mode: 'grid'},
  {n: '104', short: 'Assembled', name: 'Recomposited', d: 'All 104 layers recomposited, with a difference of 0 px from the 15-layer frontal reference.', list: partsList(M), mode: 'flat'},
];
const sandPipe = [
  {k: '01', t: 'Codex illustration', d: 'v04 streamer version, 1122 × 1402', n: '1', u: 'image', tool: 'Codex', tone: T.grey, stage: 0, sec: 'wf-s1'},
  {k: '02', t: 'Google Flow Image Extract', d: 'operated by Tabbit; seven scissor operations', n: '12', u: 'layers', tool: 'Tabbit', tone: T.flow, stage: 2, sec: 'wf-s2'},
  {k: '03', t: 'Second eye split', d: 'transparent eye layer only: 12 − 1 + 4', n: '15', u: 'layers', tool: 'Flow', tone: T.face, stage: 3, sec: 'wf-s3'},
  {k: '04', t: 'Nano Banana 3 inpainting', d: 'neck, back of head, eyes and mouth; masked compositing', n: '3', u: 'syntheses', tool: 'NB3', tone: T.face, stage: 4, hot: 'r:27', sec: 'wf-s4'},
  {k: '05', t: 'Python refinement', d: '15 → 28 → 103 parts + background', n: '104', u: 'layers', tool: 'Python', tone: T.cos, stage: 6, sec: 'wf-s6'},
  {k: '06', t: 'Nine-view mesh + corner blend', d: 'Rem v34 geometry with sampled diagonals', n: '9', u: 'directions', tool: 'Python', tone: T.hair, stage: 7, sec: 'wf-s7'},
  {k: '07', t: 'Physics · expression · skeleton', d: 'applied to the same 103 parts', n: '9', u: 'replacement parts', tool: 'WebGL 2', tone: T.neck, stage: 7, sec: 'vision'},
  {k: '08', t: 'Real-time render · single HTML', d: 'on-device face and hand tracking', n: '60', u: 'fps', tool: 'WebGL 2', tone: T.flow, stage: 7, sec: 'vision'},
];

// Both PSDs have 103 character parts and one background. Intermediate
// extractions differ, so each uses its own ordered sets and layer names.
const colNames = {portrait: ['Columbina · v10', '1122 × 1402 source · 960 × 1200 canvas']};
for (const [key, label] of Object.entries(C.flow.names)) colNames[fkey(key)] = [label, flowName(key)];
C.eyes.forEach((e, i) => { colNames['e:' + (i + 1)] = [e.name, 'Eye extraction']; });
C.refined.forEach(r => { colNames[r.key] = [r.name, r.src === 'NB3' ? 'Nano Banana 3 repair' : 'Flow extraction']; });
C.parts.forEach(p => {
  colNames[p.key] = ['#' + pad3(p.num) + ' · ' + p.name, C.groups[p.group] + ' · ' + p.sub + (p.on ? '' : ' · expression replacement')];
});
colNames.BG = ['Background', 'Warm white · 960 × 1200'];
const colSources = Object.fromEntries(C.refined.map(r => [r.key, r]));
function colLayers(stage) {
  return C.stages[stage].map(key => {
    const source = colSources[key];
    const from = source?.from || (stage === 'first' ? 'portrait' : undefined);
    const tone = key === 'BG' ? T.grey : source?.src === 'NB3' ? T.flow :
      key.startsWith('e:') ? T.face : key.startsWith('f:3') ? T.hair : T.cos;
    return {key, tone, from};
  });
}
const colStages = [
  {n: '1', short: 'Source', name: 'Source illustration', d: 'Version 10 · White feather ornaments and a sapphire pendant on a 960 × 1200 working canvas.', list: [{key:'portrait', tone:T.grey}], mode:'flat'},
  {n: '4', short: 'Flow', name: 'First extraction', d: 'Google Flow separates the face and hair, costume, feathers and background.', list: colLayers('first'), mode:'stack'},
  {n: '12', short: 'Cuts', name: 'Eight scissor cuts', d: 'Eight rounds of splitting separate the eyes, brows and mouth from the face and fringe.', list: colLayers('order12'), mode:'stack'},
  {n: '15', short: 'Eyes', name: 'Eye detail', d: 'A second pass replaces one eye layer with four independently positioned layers.', list: colLayers('eyes15'), mode:'stack'},
  {n: '20', short: 'Detail', name: 'Flow layers', d: 'Separate extractions refine the features, back hair, shoulders and dress.', list: colLayers('flow20'), mode:'stack'},
  {n: '22', short: 'NB3', name: 'Occlusion repairs', d: 'Two patches supply the neck and hair revealed by motion.', list: colLayers('patched22'), mode:'stack'},
  {n: '103+1', short: 'Parts', name: '103 parts + background', d: 'Four groups show 94 visible parts. Nine replacements are reserved for the eyes and mouth.', list: partsList(C), mode:'bands'},
  {n: '103', short: 'Catalogue', name: 'Catalogue of all parts', d: 'Hover over any of the 103 parts to locate it on the character.', list: partsList(C,true), mode:'grid'},
  {n: '104', short: 'Assembled', name: 'Recomposited', d: 'The default pose combines 94 visible parts over the original background.', list: partsList(C), mode:'flat'},
];
const colPipe = [
  {k:'01', t:'Source illustration', d:'v10 · feathered sleeves, 1122 × 1402', n:'1', u:'image', tool:'Codex', tone:T.grey, stage:0, sec:'wf-s1'},
  {k:'02', t:'Initial extraction', d:'Three foreground groups plus the background', n:'4', u:'layers', tool:'Flow', tone:T.flow, stage:1, sec:'wf-s2'},
  {k:'03', t:'Eight scissor operations', d:'Split one selected layer into two per pass', n:'12', u:'layers', tool:'Tabbit', tone:T.hair, stage:2, sec:'wf-split-tree'},
  {k:'04', t:'Eye separation', d:'A second pass on the eye layer', n:'15', u:'layers', tool:'Flow', tone:T.face, stage:3, sec:'wf-s3'},
  {k:'05', t:'Detail extraction', d:'Features, hair, neck and clothing', n:'20', u:'layers', tool:'Flow', tone:T.neck, stage:4, sec:'wf-hero'},
  {k:'06', t:'Inpainting', d:'Restore two occluded regions', n:'22', u:'layers', tool:'NB3', tone:T.neck, stage:5, sec:'wf-s6b'},
  {k:'07', t:'PSD assembly', d:'94 visible parts, 9 replacements, 1 background', n:'104', u:'layers', tool:'Python', tone:T.cos, stage:7, sec:'wf-s6b'},
  {k:'08', t:'Hand and arm motion', d:'Skinned fingers, wrist contour and shoulder trim', n:'21', u:'landmarks', tool:'WebGL 2', tone:T.flow, stage:8, sec:'wf-hands'},
];
let sheet, STAGES, PIPE, byKey, nameOf;
const actorName = () => sheet === C ? 'Columbina' : 'Sandrone';


// Target poses for the WebGL teardown, in world units (canvas px, y up).
const FOV = Math.tan(14 * Math.PI / 180);
const fitD = (w, h, box) => { const r = box.getBoundingClientRect(), asp = r.width / Math.max(r.height, 1); return Math.max(h, w / asp) / 2 / FOV; };
function homeOf(key) {
  if (key === 'BG') return [0, 0];
  const it = sheet.atlas.items[key]; return [it.x + it.w / 2 - CW / 2, CH / 2 - it.y - it.h / 2];
}
function layoutFlat(list) { return list.map(it => { const [x, y] = homeOf(it.key); return {...it, x, y, z: 0}; }); }
function layoutStack(list, depth) {
  const n = list.length, gap = n > 1 ? Math.min(150, depth / (n - 1)) : 0;
  return list.map((it, i) => {
    const [x, y] = homeOf(it.key);
    return {...it, x, y, z: ((n - 1) / 2 - i) * gap, g: .55, tint: it.key === 'BG' ? [.78, .8, .84] : undefined};
  });
}
const BAND = [520, 170, -170, -470];
function groupCentres() {
  return sheet.groups.map((_, g) => {
    const ps = sheet.parts.filter(p => p.on && p.group === g).map(p => homeOf(p.key));
    return [ps.reduce((s, p) => s + p[0], 0) / ps.length, ps.reduce((s, p) => s + p[1], 0) / ps.length];
  });
}
function layoutBands(list) {
  const gCentre = groupCentres();
  const seen = [0, 0, 0, 0];
  return list.map(it => {
    const [x, y] = homeOf(it.key);
    if (it.key === 'BG') return {...it, x, y, z: -760, a: .9, tint: [.78, .8, .84]};
    const p = byKey[it.key], g = p.group, j = seen[g]++, c = gCentre[g];
    return {...it, x: x + (x - c[0]) * .16, y: y + (y - c[1]) * .16, z: BAND[g] - j * 7, g: .7};
  });
}
const GRID = {cols: 13, pitch: 116, row: 134, box: 100};
// Use the selected actor’s first extraction without its background.
const GHOST_TINT = [.3, .4, .56];
const ghost = (z, a = .6) => sheet.flow.first.filter(k => k !== 'BG').map((k, i) => {
  const [x, y] = homeOf(fkey(k));
  return {key: fkey(k), tone: T.grey, x, y, z: z - i * 2, a, tint: GHOST_TINT, pick: false};
});
function layoutGrid(list) {
  const out = [], n = list.length, rows = Math.ceil(n / GRID.cols);
  list.forEach((it, i) => {
    const col = i % GRID.cols, row = Math.floor(i / GRID.cols);
    const x = (col - (GRID.cols - 1) / 2) * GRID.pitch, y = ((rows - 1) / 2 - row) * GRID.row;
    const [w, h] = it.key === 'BG' ? [CW, CH] : [sheet.atlas.items[it.key].w, sheet.atlas.items[it.key].h];
    const s = Math.min(1.5, 84 / Math.max(w, h));
    const [hx, hy] = homeOf(it.key), p = byKey[it.key];
    out.push({...it, x, y, z: 0, s, a: p && !p.on ? .55 : 1, g: .35, home: [hx, hy, -640],
      frame: [GRID.box, GRID.box], lab: {text: it.key === 'BG' ? 'BG' : '#' + pad3(p.num), dy: -GRID.box / 2 - 13, k: .62}});
  });
  return out.concat(ghost(-640));
}
const CAMS = {
  flat: () => ({rx: 0, ry: 0, sway: 0, d: fitD(CW * 1.05, CH * 1.3, heroBox), tx: 0, ty: 0}),
  stack: () => ({rx: .2, ry: -.7, sway: .07, d: fitD(CW * 2, CH * 1.32, heroBox), tx: 0, ty: 0}),
  bands: () => ({rx: .2, ry: -.8, sway: .06, d: fitD(CW * 2.1, CH * 1.36, heroBox), tx: 0, ty: 10}),
  grid: () => ({rx: .1, ry: 0, sway: .04, d: fitD(GRID.cols * GRID.pitch + 80, (8 * GRID.row + 40) / .76, heroBox), tx: 0, ty: 0}),
};
const heroBox = $('#wf-hero');
let td = null;
try { if (WFGL.ok) td = new WFGL.Teardown(heroBox, {items: AI, size: AZ, canvas: M.canvas, bg: M.bg, ghostHover: true, lineA: .06}); } catch (e) { td = null; }
const hero = td ? null : new Stack(heroBox, {fit: .6, depth: 520, gap: 130, rx: 10, ry: -30, sway: 5, ox: .07, flat: 1.28});
if (td) heroBox.classList.add('wf-has-gl');
const pipe = $('#wf-pipe'), scrub = $('#wf-hero-scrub'), tip = h('div', 'wf-tip', heroBox), legend = $('#wf-legend');
let heroIdx = -1, heroPipe = 0, heroAuto = !REDUCE, heroTimer = 0;
const originalHeroCaption = $('#wf-hero-caption').innerHTML;
function renderHeroControls() {
  legend.replaceChildren();
  pipe.replaceChildren();
  scrub.replaceChildren();
  $('#wf-hero-caption').innerHTML = sheet === M ? originalHeroCaption :
    '<b>Figure 1.</b>Columbina, v10. Follow the white feather ornaments, hair and dress from the first four Flow layers to the 104-layer PSD. The catalogue includes nine expression replacements. Figures 12 and 13 use the same selection.';
  sheet.groups.forEach((g, i) => {
    const n = sheet.parts.filter(p => p.group === i).length;
    const s = h('span', null, legend); s.style.setProperty('--tone', GROUP_TONE[i]);
    s.innerHTML = `<i></i>${g} <b>${n}</b>`;
  });
  PIPE.forEach((p, i) => {
    const li = h('li', null, pipe), b = h('button', null, li);
    b.type = 'button';
    b.style.setProperty('--tone', p.tone);
    b.innerHTML = `<span class="k">${p.k}</span><b>${p.t}<span class="tool">${p.tool}</span></b><span class="n">${p.n}<i>${p.u}</i></span><small>${p.d} <a href="#${p.sec}">${p.sec === 'wf-hero' ? 'Fig. 1' : p.sec === 'wf-split-tree' ? 'Fig. 4' : p.sec === 'wf-hands' ? '§6c' : '§' + (p.sec === 'vision' ? 8 : p.sec.slice(4))}</a></small>`;
    b.addEventListener('click', ev => {
      if (ev.target.closest('a')) return;
      stopAuto(); showStage(p.stage, i);
      heroBox.scrollIntoView({behavior: REDUCE ? 'auto' : 'smooth', block: 'center'});
    });
  });
  STAGES.forEach((s, i) => {
    const b = h('button', null, scrub);
    b.innerHTML = `${s.short}<b>${s.n.replace('+1', '<small>+1</small>')}</b>`;
    b.type = 'button';
    b.addEventListener('click', () => { stopAuto(); showStage(i); });
  });
}
const STACK_LIST = s => s.list.map(it => ({...it, o: 1}));
function showStage(i, pipeIdx, instant = false) {
  const s = STAGES[i], prev = heroIdx;
  heroIdx = i;
  heroPipe = pipeIdx != null ? pipeIdx : PIPE.findIndex(p => p.stage === i);
  const hot = pipeIdx != null && PIPE[pipeIdx].hot;
  const list = s.list.map(it => hot ? {...it, hot: it.key === hot} : it);
  if (td) {
    const targets = s.mode === 'flat' ? layoutFlat(list) : s.mode === 'stack' ? layoutStack(list, 1500)
      : s.mode === 'bands' ? layoutBands(list) : layoutGrid(list);
    const toGrid = s.mode === 'grid' || STAGES[prev] && STAGES[prev].mode === 'grid';
    td.show(targets, CAMS[s.mode](), instant ? {dur: .001, camDur: .001} : {
      dur: toGrid ? 1.25 : 1.05, stagger: toGrid ? .007 : s.list.length > 40 ? .004 : .03,
      arc: toGrid ? 260 : 0, fadeDelay: .55, camDur: 1.5,
    });
  } else {
    hero.set(STACK_LIST({list}));
    hero.pose(s.mode === 'flat' ? 0 : 1, s.mode === 'flat' ? 0 : 10, s.mode === 'flat' ? 0 : -34);
  }
  heroBox.dataset.mode = s.mode;
  $('#wf-hero-n').innerHTML = s.n.replace('+1', '<small>+1</small>');
  $('#wf-hero-name').textContent = actorName() + ' · ' + (hot ? 'Upper neck synthesised by NB3 (#27)' : s.name);
  $('#wf-hero-d').textContent = hot ? 'Layer 27 (neck and shoulders): the region beneath the chin was synthesised by Nano Banana 3 and composited through a mask.' : s.d;
  $$('button', scrub).forEach((b, j) => b.setAttribute('aria-current', j === i));
  $$('button', pipe).forEach((b, j) => b.setAttribute('aria-current', j === heroPipe));
}
function stopAuto() {
  heroAuto = false; clearTimeout(heroTimer);
  $('#wf-hero-play').setAttribute('aria-pressed', 'false');
}
const heroVisible = () => td ? td.visible : hero.visible;
function autoStep() {
  clearTimeout(heroTimer);
  if (!heroAuto) return;
  const s = STAGES[heroIdx];
  heroTimer = setTimeout(() => {
    if (heroVisible()) showStage((heroIdx + 1) % STAGES.length);
    autoStep();
  }, s && s.mode === 'grid' ? 6500 : s && s.mode === 'bands' ? 4800 : heroIdx === 0 ? 2400 : 3600);
}
$('#wf-hero-play').addEventListener('click', ev => {
  heroAuto = !heroAuto;
  ev.currentTarget.setAttribute('aria-pressed', heroAuto);
  if (heroAuto) { showStage((heroIdx + 1) % STAGES.length); autoStep(); } else clearTimeout(heroTimer);
});
if (td) {
  td.onUser = () => { if (heroAuto) stopAuto(); };
  td.onHover = key => {
    if (!key || !nameOf[key]) { tip.classList.remove('on'); return; }
    const [a, b] = nameOf[key];
    tip.innerHTML = `<b>${a}</b><span>${b}</span>`;
    tip.style.setProperty('--tone', (byKey[key] && GROUP_TONE[byKey[key].group]) || T.flow);
    tip.classList.add('on');
  };
  heroBox.addEventListener('pointermove', ev => {
    const r = heroBox.getBoundingClientRect(), x = ev.clientX - r.left, y = ev.clientY - r.top;
    tip.style.transform = `translate(${Math.min(x + 16, r.width - 280)}px, ${y + 18}px)`;
  });
  // A stage change while hovering a part would be confusing; hold autoplay.
  td.onClick = key => { if (key) stopAuto(); };
} else hero.onUser = () => { if (heroAuto) stopAuto(); };
if (REDUCE) $('#wf-hero-play').setAttribute('aria-pressed', 'false');


// ---------------------------------------------------------------- 1 Source
function renderSource() {
  const pic = $('#wf-src .pic'), {size,items} = sheet.atlas;
  const [ax,ay,aw,ah] = items.portrait.a;
  pic.style.backgroundImage = 'var(--wf-selected)';
  pic.style.backgroundSize = (size[0]/aw*100)+'% '+(size[1]/ah*100)+'%';
  pic.style.backgroundPosition = (ax/(size[0]-aw)*100)+'% '+(ay/(size[1]-ah)*100)+'%';
  $('#wf-src-name').textContent = sheet === C ? 'Columbina v10' : 'Sandrone v04';
  const key = sheet === C ? 'L3' : 'L2';
  const [x,y,w,height] = sheet.flow.pos[key];
  const rect = $('#wf-src-grid rect'), text = $('#wf-src-label');
  for (const [attr,val] of Object.entries({x,y,width:w,height})) rect.setAttribute(attr,val);
  text.setAttribute('x', x+4); text.setAttribute('y', y-10);
  text.textContent = key + ' · ' + sheet.flow.names[key] + ' ('+x+','+y+')';
}
{
  const g = $('#wf-src-grid');
  for (let x = 0; x <= CW; x += 120) sv('line', {x1: x, y1: 0, x2: x, y2: CH, stroke: x % 480 ? '#ffffff30' : '#ffffff80', 'stroke-width': x % 480 ? 1 : 1.6}, g);
  for (let y = 0; y <= CH; y += 120) sv('line', {x1: 0, y1: y, x2: CW, y2: y, stroke: y % 480 ? '#ffffff30' : '#ffffff80', 'stroke-width': y % 480 ? 1 : 1.6}, g);
  [[0, 0, '(0,0)'], [480, 600, '(480,600)'], [960, 1200, '(960,1200)']].forEach(([x, y, t]) => {
    sv('circle', {cx: x, cy: y, r: 7, fill: '#ff5b6b'}, g);
    // Keep each label inside the canvas: the far corner reads from its right edge.
    const end = x >= CW;
    const tx = sv('text', {x: end ? CW - 14 : x + 14, y: clamp(y + 32, 40, CH - 16), 'text-anchor': end ? 'end' : 'start', fill: '#fff', 'font-size': 30, 'font-family': 'ui-monospace,Menlo,monospace', 'paint-order': 'stroke', stroke: '#0b1118', 'stroke-width': 6}, g);
    tx.textContent = t;
  });
  const b = sv('rect', {x: 314, y: 160, width: 339, height: 537, fill: 'none', stroke: '#e6bd6a', 'stroke-width': 3, 'stroke-dasharray': '10 8'}, g);
  const tb = sv('text', {x: 318, y: 150, fill: '#e6bd6a', 'font-size': 26, 'font-family': 'ui-monospace,Menlo,monospace'}, g);
  tb.id = 'wf-src-label';
  b.setAttribute('vector-effect', 'non-scaling-stroke');
}

// ---------------------------------------------------------------- 2 Flow replay
const flow = new Stack($('#wf-flow'), {fit: .62, depth: 400, gap: 48, rx: 14, ry: -34, sway: 3, ox: .03});
const log = $('#wf-log'), rounds = $('#wf-rounds');
let fr = -1, fAuto = !REDUCE, fTimer = 0, fBusy = 0;
let tree, trace;
const line = (cls, text) => { const p = h('p', cls, log, text); log.scrollTop = log.scrollHeight; return p; };
const maxRound = () => sheet.flow.rounds.length + (sheet === M ? 1 : 0);
function renderExtraction() {
  const {first, rounds: cuts} = sheet.flow;
  trace = lineage(sheet);
  tree = makeTree(sheet, trace.parents, flowList(sheet,cuts.length));
  $('#wf-h2').textContent = 'Tabbit × Google Flow · '+cuts.length+' scissor cuts, '+first.length+' → 12 layers';
  $('#wf-tree-count').textContent = actorName()+' · '+first.length+' → 12 layers';
  rounds.replaceChildren();
  for (let r=0; r<=maxRound(); r++) {
    const fix = r>cuts.length;
    const b = h('button', null, rounds, fix ? 'fix' : String(r));
    b.type = 'button';
    b.title = !r ? 'Upload' : fix ? 'Manual layer-order fix' : 'Scissor cut '+r;
    b.addEventListener('click', () => { stopFlow(); flowTo(r,true); });
  }
  flow.useSheet(sheet);
  flowTo(Math.max(0,Math.min(fr,maxRound())),true);
}
function flowItems(r, hot) {
  return flowList(sheet,r).map(k => ({key:fkey(k), tone:trace.tone(k), hot:hot?.includes(k),
    from:trace.parents[k] ? fkey(trace.parents[k]) : undefined}));
}
function logRound(r) {
  const {first,rounds:cuts,names:N,pos:P} = sheet.flow;
  if (r === 0) {
    line('d', '# Google Flow · Image Extract · fresh, unused tool');
    line('a', 'tabbit ▸ upload   source.png  1122 × 1402');
    line('k', 'flow   ◂ '+first.length+' layers   working canvas 960 × 1200');
    line('d', '         '+first.map(k => k+' '+N[k]).join(' · '));
    line('r', 'save   ✓ in-place manifest: name, crop size, canvas origin, order');
  } else if (r <= cuts.length) {
    const [p, a, b] = sheet.flow.rounds[r - 1];
    line('a', `tabbit ▸ select   ${flowName(p)} (${N[p]})`);
    line('h', `tabbit ▸ ✂ split  round ${r}, wait until generation ends`);
    line('k', `flow   ◂ + ${flowName(a)}  ${N[a]}  (${P[a][0]},${P[a][1]})`);
    line('k', `         + ${flowName(b)}  ${N[b]}  (${P[b][0]},${P[b][1]})`);
    line('r', `check  ✓ 2 added, 1 removed → ${first.length + r} layers`);
    if (r === cuts.length) line('d', 'flow   ◂ 12 layers reached');
  } else {
    line('a', 'manual ▸ order 09 → 10 → 11 → 12  becomes  09 → 11 → 10 → 12');
    line('k', 'check  ✓ body now covers the neck base; choker and gold pendant back · 20,856 px changed');
    line('r', 'check  ✓ 0 px from the 12-layer PSD');
  }
}
function flowTo(r, jump) {
  clearTimeout(fBusy);
  if (jump || r <= fr || r === 0) {
    log.textContent = '';
    for (let i = 0; i <= r; i++) logRound(i);
  } else logRound(r);
  const prev = fr;
  fr = r;
  $$('button', rounds).forEach((b, i) => { b.classList.toggle('on', i === r); b.classList.toggle('done', i < r); });
  $('#wf-flow-n').textContent = flowList(sheet, r).length;
  if (r >= 1 && r <= sheet.flow.rounds.length) {
    const [p, a, b] = sheet.flow.rounds[r - 1];
    const label = sheet === C ? p+' · '+sheet.flow.names[p] : flowName(p);
    $('#wf-flow-sel').innerHTML = `Cut ${r} · selected <span class="sel">${label}</span>`;
    if (!jump && prev === r - 1) {
      flow.set(flowItems(r - 1, [p]));
      fBusy = setTimeout(() => { flow.set(flowItems(r, [a, b])); fBusy = setTimeout(() => flow.set(flowItems(r)), 1100); }, 700);
    } else flow.set(flowItems(r, [a, b]));
  } else if (r > sheet.flow.rounds.length) {
    $('#wf-flow-sel').textContent = 'Manual order fix';
    flow.set(flowItems(r, ['L1', '2BB']));
  } else {
    $('#wf-flow-sel').textContent = 'First extract';
    flow.set(flowItems(0));
  }
  flow.pose(1);
  tree.hot(r);
}
function stopFlow() { fAuto = false; clearTimeout(fTimer); $('#wf-auto').setAttribute('aria-pressed', 'false'); }
function flowLoop() {
  clearTimeout(fTimer);
  if (!fAuto) return;
  fTimer = setTimeout(() => { if (flow.visible) flowTo(fr >= maxRound() ? 0 : fr + 1); flowLoop(); }, fr >= maxRound() ? 4200 : 2600);
}
$('#wf-next').addEventListener('click', () => { stopFlow(); flowTo(Math.min(maxRound(), fr + 1)); });
$('#wf-prev').addEventListener('click', () => { stopFlow(); flowTo(Math.max(0, fr - 1), true); });
$('#wf-auto').addEventListener('click', ev => {
  fAuto = !fAuto; ev.currentTarget.setAttribute('aria-pressed', fAuto);
  if (fAuto) flowLoop(); else clearTimeout(fTimer);
});
flow.onUser = stopFlow;
if (REDUCE) $('#wf-auto').setAttribute('aria-pressed', 'false');
whenReady(flowLoop);

// Figure 4. Place each terminal part in its original (pre-correction) column.
// The longest path determines the height. Uncut roots also occur in the final row.
function makeTree(record, parents, leaves) {
  const {names, rounds, first, composite} = record.flow;
  const kids = Object.fromEntries(rounds.map(([p,a,b]) => [p,[a,b]]));
  const uncut = first.filter(k => !kids[k]);
  function depth(key) {
    let d = 0;
    while (parents[key]) { key = parents[key]; d++; }
    return d;
  }
  const last = Math.max(...leaves.map(depth));
  const col = 90, x0 = 74, cw = 76, labelHeight = 33;
  const rows = [14], cardHeight = r => r && r < last && last > 3 ? 62 : 92;
  for (let r = 0; r < last; r++) rows.push(rows[r] + cardHeight(r) + labelHeight + 44);
  const pos = {};
  leaves.forEach((k,i) => { pos[k] = {x:x0 + i*col + col/2, row:last}; });
  function place(k) {
    if (pos[k]) return pos[k].x;
    const [a,b] = kids[k].map(place);
    pos[k] = {x:(a+b)/2, row:depth(k)};
    return pos[k].x;
  }
  first.forEach(place);
  for (const k of uncut) pos['r'+k] = {x:pos[k].x, row:0};
  const W = x0 + leaves.length * col + 12, H = rows[last] + cardHeight(last) + labelHeight + 8;
  const svg = sv('svg', {viewBox:'0 0 ' + W + ' ' + H, role:'group',
    'aria-label':actorName() + ' split tree, ' + first.length + ' to ' + leaves.length + ' layers in ' + rounds.length + ' cuts'});
  const [width,height] = record.atlas.size;
  const image = sv('image', {id:'wf-tree-sheet', width, height}, sv('defs', {},svg));
  rows.forEach((y, r) => {
    const e = sv('text',{x:4,y:y+cardHeight(r)/2,class:'lvl'},svg);
    e.textContent = r === 0 ? 'First '+first.length : r === last ? 'Final '+leaves.length : 'Depth '+r;
  });
  const edges = {}, cuts = {}, cards = {};
  const top = k => rows[pos[k].row], bot = k => top(k) + cardHeight(pos[k].row) + labelHeight;
  function edge(a,b,id) {
    const xa = pos[a].x, ya = bot(a), xb = pos[b].x, yb = top(b), my = ya + 16;
    const path = sv('path', {class:'edge', d:'M'+xa+' '+ya+' V'+my+' H'+xb+' V'+yb}, svg);
    (edges[id] ||= []).push(path);
  }
  rounds.forEach(([p,a,b],i) => { edge(p,a,i+1); edge(p,b,i+1); });
  for (const k of uncut) edge('r'+k,k,'r'+k);
  const labels = {'4F':'Headdress & bows','3FFBFFFB':'Brows, nose & mouth','2FBF':'Brows, nose & mouth','L2':record===C?'Dress & arms':'Face & neck'};
  for (const [k,{x,row}] of Object.entries(pos)) {
    const key = k.replace(/^r/,''), y = top(k), height = cardHeight(row);
    const g = sv('g',{class:'card'+(row===last?' leaf':''),'data-key':key},svg);
    const frame = sv('rect',{class:'frame',x:x-cw/2,y,width:cw,height,rx:5},g);
    if (composite.includes(key)) frame.setAttribute('stroke-dasharray','4 3');
    const tw = (height-10)*.8, left=x-tw/2;
    if (key === 'BG') {
      sv('rect',{x:left,y:y+5,width:tw,height:height-10,fill:record.bg,stroke:'#17212b22'},g);
    } else {
      const {a} = record.atlas.items['t:'+key];
      const box = sv('svg',{x:left,y:y+5,width:tw,height:height-10,viewBox:a.join(' '),overflow:'hidden'},g);
      sv('use',{href:'#wf-tree-sheet'},box);
    }
    const tabW = 8 + key.length * 6.4;
    sv('rect',{class:'tab',x:x-cw/2-3,y:y-7,width:tabW,height:14,rx:3},g);
    sv('text',{class:'code',x:x-cw/2-3+tabW/2,y:y+.5},g).textContent=key;
    const label = names[key] || key;
    const lines=[''];
    for (const word of (labels[key] || label).split(' ')) {
      const cur=lines.at(-1);
      if (cur && (cur+' '+word).length>12) lines.push(word);
      else lines[lines.length-1]=cur ? cur+' '+word : word;
    }
    lines.slice(0,2).forEach((line,i) => {
      sv('text',{class:'nm',x,y:y+height+14+i*13.5},g).textContent=line;
    });
    sv('title',{},g).textContent=key+' · '+label;
    cards[k]=g;
  }
  rounds.forEach(([p],i) => {
    const g=sv('g',{class:'cut',role:'button',tabindex:0,'aria-label':'Cut '+(i+1)+' · '+names[p]},svg);
    const x=pos[p].x, y=bot(p)+16;
    sv('circle',{cx:x,cy:y,r:11},g);
    sv('text',{x,y},g).textContent=i+1;
    const pick=()=>{ stopFlow(); flowTo(i+1,true); };
    g.addEventListener('click',pick);
    g.addEventListener('keydown',ev=>{
      if (ev.key==='Enter'||ev.key===' ') { ev.preventDefault(); pick(); }
    });
    cuts[i+1]=g;
  });
  const viewport = $('#wf-tree');
  viewport.replaceChildren(svg);
  // On phones put the first split in view while keeping the full tree scrollable.
  const firstCut = cuts[1].getBoundingClientRect();
  const offset = firstCut.x + firstCut.width/2 - viewport.getBoundingClientRect().x;
  viewport.scrollLeft += offset - viewport.clientWidth / 2;
  return {
    image,
    hot(r) {
      $$('.hot',svg).forEach(e=>e.classList.remove('hot'));
      const cut=rounds[r-1];
      if (cut) {
        edges[r].forEach(e=>e.classList.add('hot'));
        cuts[r].classList.add('hot');
        cut.forEach(k=>cards[k].classList.add('hot'));
      } else if (r > rounds.length) {
        ['L1','2BB'].forEach(k=>cards[k].classList.add('hot'));
      }
      $('#wf-cut-status').textContent = cut ?
        'Cut '+r+' · '+names[cut[0]]+' → '+names[cut[1]]+' + '+names[cut[2]] :
        r===0 ? 'First extraction · '+first.length+' layers' : 'Manual correction · costume above neck';
    }
  };
}


// ---------------------------------------------------------------- 3 Eyes
const eyesBox = $('#wf-eyes');
const eyes = new Stack(eyesBox, {view: [296, 336, 560, 150], fit: .9, ox: -.05, depth: 300, gap: 110, rx: 22, ry: -32, sway: 3, labels: true});
function renderEyes() {
  const src = sheet.flow.order12.find(k=>sheet.flow.names[k]==='Eyes');
  const [x,y,w,hgt] = sheet.flow.pos[src];
  $('#wf-eye-source').textContent = src+' at ('+x+', '+y+'), '+w+' × '+hgt+' px';
  $('#wf-eyes .corner').textContent = src+' → 4 layers';
  const eyeItems = sheet.eyes.map((e, i) => ({key: `e:${i + 1}`, tone: EYE_TONES[i], label: `${e.name} · ${e.native[0]}×${e.native[1]}`}));
  const tb = $('#wf-eyes-t');
  tb.replaceChildren();
  sheet.eyes.forEach((e, i) => {
    const tr = h('tr', null, tb);
    tr.style.setProperty('--tone', EYE_TONES[i]);
    tr.innerHTML = `<td><i></i>${e.name}</td><td class="r m">${e.native[0]} × ${e.native[1]}</td><td class="r m">${e.size[0]} × ${e.size[1]}</td><td class="r m">(${e.at[0]},${e.at[1]})</td>`;
  });
  eyes.useSheet(sheet);
  eyes.set(eyeItems);
  if (eyeOpen || REDUCE) eyes.pose(1); else eyes.pose(0, 0, 0);
}
let eyeOpen = false;
whenReady(() => {
  const loop = () => {
    if (eyes.visible || eyeOpen) { eyeOpen = !eyeOpen; eyes.pose(eyeOpen ? 1 : 0, eyeOpen ? 22 : 0, eyeOpen ? -32 : 0); }
    setTimeout(loop, eyeOpen ? 4200 : 1900);
  };
  if (!REDUCE) setTimeout(loop, 600);
});

// ---------------------------------------------------------------- 4 Neck reveal
whenReady(() => {
  const boxes = $$('.wf-reveal .wf-box'), hint = $('.wf-hint');
  const [vx, vy] = M.neck.view;
  const sides = boxes.map((box, i) => {
    const cv = box.querySelector('canvas'), ctx = cv.getContext('2d', {willReadFrequently: true});
    return {box, ctx, head: AI['n:head' + i], fix: AI['n:fix' + i], rest: null, out: $('#wf-hole' + i)};
  });
  const bg = M.bg.match(/\w\w/g).map(v => parseInt(v, 16));
  const W = 380;
  const raw = (s, dx, dy) => {
    s.ctx.clearRect(0, 0, W, W);
    const f = s.fix.a, hd = s.head.a;
    s.ctx.drawImage(atlas, f[0], f[1], f[2], f[3], s.fix.x - vx, s.fix.y - vy, f[2], f[3]);
    s.ctx.drawImage(atlas, hd[0], hd[1], hd[2], hd[3], s.head.x - vx + dx, s.head.y - vy + dy, hd[2], hd[3]);
    return s.ctx.getImageData(0, 0, W, W);
  };
  sides.forEach(s => { const d = raw(s, 0, 0).data, a = new Uint8Array(W * W); for (let i = 0; i < a.length; i++) a[i] = d[i * 4 + 3]; s.rest = a; });
  // Count holes only inside the finished neck (the NB3 neck plate), not the
  // background that shows around the moved head outside the body.
  const neck = new Uint8Array(W * W);
  {
    const c = sides[1].ctx, f = sides[1].fix, a = f.a;
    c.clearRect(0, 0, W, W);
    c.drawImage(atlas, a[0], a[1], a[2], a[3], f.x - vx, f.y - vy, a[2], a[3]);
    const d = c.getImageData(0, 0, W, W).data;
    for (let i = 0; i < neck.length; i++) neck[i] = d[i * 4 + 3];
  }
  let cx = 0, cy = 0, tx = 0, ty = 0, raf = 0, touched = false;
  const draw = () => {
    raf = 0;
    cx += (tx - cx) * (REDUCE ? 1 : .2); cy += (ty - cy) * (REDUCE ? 1 : .2);
    const dx = Math.round(cx), dy = Math.round(cy);
    for (const s of sides) {
      const img = raw(s, dx, dy), d = img.data;
      let holes = 0;
      for (let i = 0, p = 0; i < d.length; i += 4, p++) {
        const a = d[i + 3];
        if (a < 16 && s.rest[p] >= 128 && neck[p] >= 128) { holes++; d[i] = 255; d[i + 1] = 61; d[i + 2] = 134; d[i + 3] = 255; continue; }
        const k = a / 255;
        d[i] = d[i] * k + bg[0] * (1 - k); d[i + 1] = d[i + 1] * k + bg[1] * (1 - k); d[i + 2] = d[i + 2] * k + bg[2] * (1 - k); d[i + 3] = 255;
      }
      s.ctx.putImageData(img, 0, 0);
      s.out.textContent = fmt(holes);
    }
    $('#wf-off').textContent = `(${dx}, ${dy})`;
    if (Math.abs(tx - cx) > .3 || Math.abs(ty - cy) > .3) raf = requestAnimationFrame(draw);
  };
  const go = (x, y) => { tx = clamp(x, -24, 24); ty = clamp(y, -40, 12); if (!raf) raf = requestAnimationFrame(draw); };
  boxes.forEach(box => {
    let p = null;
    box.addEventListener('pointerdown', ev => {
      touched = true; hint.style.opacity = 0;
      p = {x: ev.clientX, y: ev.clientY, tx, ty, s: W / box.getBoundingClientRect().width};
      box.setPointerCapture(ev.pointerId);
    });
    box.addEventListener('pointermove', ev => { if (p) go(p.tx + (ev.clientX - p.x) * p.s, p.ty + (ev.clientY - p.y) * p.s); });
    const up = () => { p = null; };
    box.addEventListener('pointerup', up); box.addEventListener('pointercancel', up);
  });
  $$('.wf-presets button').forEach(b => b.addEventListener('click', () => {
    touched = true; hint.style.opacity = 0;
    const [x, y] = b.dataset.p.split(',').map(Number);
    go(x, y);
  }));
  draw();
  // Demo the record's offsets until someone takes over.
  const demo = [[0, -20], [-16, 0], [16, 0], [0, 0]];
  let di = 0, vis = false;
  new IntersectionObserver(es => { vis = es[0].isIntersecting; }).observe(boxes[0]);
  const tickDemo = () => { if (!touched && vis && !REDUCE) { const [x, y] = demo[di++ % demo.length]; go(x, y); } if (!touched) setTimeout(tickDemo, 1800); };
  setTimeout(tickDemo, 900);
});

// ---------------------------------------------------------------- 5 Wipe and blinks
{
  const wipe = $('#wf-wipe');
  const [, , aw, ah] = FI['g:back0'].a;
  wipe.style.aspectRatio = aw + ' / ' + ah;
  let p = false, touched = false, t0 = performance.now();
  const set = v => wipe.style.setProperty('--cut', clamp(v, 0, 100) + '%');
  const at = ev => { const r = wipe.getBoundingClientRect(); set((ev.clientX - r.left) / r.width * 100); };
  wipe.addEventListener('pointerdown', ev => { p = true; touched = true; wipe.setPointerCapture(ev.pointerId); at(ev); });
  wipe.addEventListener('pointermove', ev => { if (p) at(ev); });
  wipe.addEventListener('pointerup', () => { p = false; });
  let vis = false;
  new IntersectionObserver(es => { vis = es[0].isIntersecting; if (vis && !touched && !REDUCE) requestAnimationFrame(sweep); }).observe(wipe);
  function sweep(t) { if (touched || !vis) return; set(50 + 34 * Math.sin((t - t0) / 1300)); requestAnimationFrame(sweep); }
  $$('[data-fade]').forEach(el => {
    const [a, b] = el.dataset.fade.split(',');
    figSprite(el, a);
    el.style.backgroundImage = 'none';
    figSprite(el.children[0], a); figSprite(el.children[1], b);
  });
}

// ---------------------------------------------------------------- 6 Sankey
{
  const W = 980, H = 330, cols = [196, 486, 776], bw = 26, top = 46, unit = 2.05;
  const svg = sv('svg', {viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Layer flow: 15 to 28 to 103 plus 1 layers'});
  const C = (t, a = 1) => `rgb(${t} / ${a})`;
  const col15 = [['#01–05 headdress & hair', 5, T.hair], ['Eyes, 4 layers', 4, T.face], ['#07–09 features & face', 3, T.face], ['#10–12 neck, body, bg', 3, T.grey]];
  const col28 = [['Headdress & hair', 8, T.hair], ['Eyes & features', 17, T.face], ['Body', 1, T.cos], ['Neck', 1, T.neck], ['Background', 1, T.grey]];
  const col104 = M.groups.map((g, i) => [g, M.parts.filter(p => p.group === i).length, GROUP_TONE[i]]).concat([['Background', 1, T.grey]]);
  const stackY = (items, scale, gap) => { let y = top; return items.map(([t, n, c]) => { const hh = Math.max(n * scale, 5), o = {t, n, c, y, h: hh}; y += hh + gap; return o; }); };
  const a = stackY(col15, 9, 14), b = stackY(col28, 4.6, 14), c = stackY(col104, unit, 10);
  const band = (x1, y1, h1, x2, y2, h2, tone) => {
    const m = (x1 + x2) / 2;
    sv('path', {class: 'band', fill: C(tone, .9), d: `M${x1} ${y1} C${m} ${y1} ${m} ${y2} ${x2} ${y2} V${y2 + h2} C${m} ${y2 + h2} ${m} ${y1 + h1} ${x1} ${y1 + h1} Z`}, svg);
  };
  // 15 → 28. The eyes and the other features merge into one 17-part bar.
  band(cols[0] + bw, a[0].y, a[0].h, cols[1], b[0].y, b[0].h, T.hair);
  const eyeH = b[1].h * 10 / 17;
  band(cols[0] + bw, a[1].y, a[1].h, cols[1], b[1].y, eyeH, T.face);
  band(cols[0] + bw, a[2].y, a[2].h, cols[1], b[1].y + eyeH, b[1].h - eyeH, T.face);
  const third = a[3].h / 3;
  [2, 3, 4].forEach((j, i) => band(cols[0] + bw, a[3].y + third * i, third, cols[1], b[j].y, b[j].h, b[j].c));
  for (let j = 0; j < 5; j++) band(cols[1] + bw, b[j].y, b[j].h, cols[2], c[j].y, c[j].h, c[j].c);
  const bars = (items, x, side) => items.forEach(o => {
    sv('rect', {x, y: o.y, width: bw, height: o.h, fill: C(o.c), rx: 2}, svg);
    const tx = sv('text', {class: 'lab', x: side < 0 ? x - 8 : x + bw + 8, y: o.y + o.h / 2, 'dominant-baseline': 'central', 'text-anchor': side < 0 ? 'end' : 'start'}, svg);
    tx.textContent = `${o.t}  ${o.n}`;
  });
  bars(a, cols[0], -1); bars(b, cols[1], 1); bars(c, cols[2], 1);
  [['15', 'reference', 0], ['28', 'refined', 1], ['103 + 1', 'PSD', 2]].forEach(([n, t, i]) => {
    const e = sv('text', {class: 'head', x: cols[i] + bw / 2, y: 24, 'text-anchor': 'middle'}, svg); e.textContent = n;
    const f = sv('text', {x: cols[i] + bw / 2, y: 40, 'text-anchor': 'middle'}, svg); f.textContent = t;
  });
  $('#wf-sankey').appendChild(svg);
}

// ---------------------------------------------------------------- 6 Parts table and split explorer
let updateExplorer, drawExplorer;
{
  const ptable = $('#wf-ptable'), filter = $('#wf-filter'), info = $('#wf-info'), chips = $('#wf-chips'), pinfo = $('#wf-pinfo');
  const sbox = $('#wf-split'), caption = $('#wf-split-caption'), sandCaption = caption.innerHTML;
  const kidsOf = k => sheet.parts.filter(p => (p.from || 'add') === k);
  const sourceOf = p => p.from || 'add';
  const idle = pinfo.textContent, defaultInfo = info.innerHTML;
  let SOURCES, TOUR, group, sel, cur, sAuto, sTimer;
  const tiles = [];
  updateExplorer = () => {
    clearTimeout(sTimer);
    sAuto = !REDUCE; sel = cur = null; group = -1;
    tiles.length = 0;
    for (const el of [ptable, filter, chips]) el.replaceChildren();
    pinfo.textContent = idle;
    info.innerHTML = defaultInfo;
    stip.classList.remove('on');
    $('#wf-parts-title').textContent = actorName() + ' · All 103 parts';
    $('#wf-split-title').textContent = actorName() + ' · ' + sheet.refined.length + ' → 103';
    caption.innerHTML = sheet === M ? sandCaption :
      '<b>Figure 13.</b>Columbina. Select a source layer to trace its parts back to their original positions. The 22-layer composite includes the background and two NB3 repairs. The + group contains the back of the head and nine expression replacements.';
    SOURCES = sheet.refined.map((r, i) => ({key:r.key, name:r.name, no:String(i + 1).padStart(2, '0')}))
      .filter(r => kidsOf(r.key).length);
    SOURCES.push({key:'add', no:'+', name:sheet === M ? 'Synthesised by NB3 / Flow' : 'Synthesised by NB3'});
    TOUR = sheet === M ? ['r:26', 'r:04', 'r:01', 'add', 'r:25', 'r:07'] :
      [...SOURCES].sort((a,b) => kidsOf(b.key).length - kidsOf(a.key).length).map(r => r.key);
    sheet.groups.forEach((g, gi) => {
      const box = h('div', 'wf-pgroup', ptable), list = sheet.parts.filter(p => p.group === gi);
      box.style.setProperty('--tone', GROUP_TONE[gi]);
      box.innerHTML = `<h4>${g}<span>${list.length}</span></h4>`;
      const grid = h('div', 'wf-tiles', box);
      list.forEach(p => {
        const b = h('button', 'wf-tile' + (p.on ? '' : ' off'), grid);
        b.type = 'button';
        b.style.setProperty('--tone', GROUP_TONE[gi]);
        b.setAttribute('aria-label', `#${pad3(p.num)} ${p.name}`);
        b.dataset.key = p.key;
        h('span', 't', b); h('span', 'no', b, pad3(p.num));
        tiles.push(b);
        b.title = `#${pad3(p.num)} · ${p.name}`;
      });
    });
    ['All', ...sheet.groups].forEach((g, i) => {
      const b = h('button', 'wf-btn', filter);
      b.type = 'button';
      b.style.setProperty('--tone', i ? GROUP_TONE[i - 1] : '23 33 43');
      b.innerHTML = (i ? '<i></i>' : '') + g;
      b.setAttribute('aria-pressed', i === 0);
      b.addEventListener('click', () => {
        group = i - 1;
        $$('button', filter).forEach((x, j) => x.setAttribute('aria-pressed', j === i));
        tiles.forEach(t => t.classList.toggle('dim', group >= 0 && byKey[t.dataset.key].group !== group));
      });
    });
    SOURCES.forEach(src => {
      const n = kidsOf(src.key).length, b = h('button', null, h('li', null, chips));
      b.type = 'button'; b.dataset.key = src.key;
      const g = byKey[kidsOf(src.key)[0].key].group;
      b.style.setProperty('--tone', src.key === 'add' ? T.flow : GROUP_TONE[g]);
      b.innerHTML = `<span class="k">${src.no}</span><span class="nm">${src.name}</span><b>${n}</b>`;
      b.addEventListener('click', () => { stopSplit(); showSplit(src.key); });
    });
  };
  const fitTiles = () => tiles.forEach(b => {
    const it = sheet.atlas.items[b.dataset.key], s = b.clientWidth - 10, k = Math.min(s / it.w, s / it.h);
    const t = b.firstChild;
    sprite(t, it, k, sheet.atlas.size);
    t.style.left = (b.clientWidth - it.w * k) / 2 - 1 + 'px';
    t.style.top = (b.clientWidth - it.h * k) / 2 - 3 + 'px';
  });

  // The explorer: the chosen refined layer stays where it sits on the faint
  // character; its parts are cut out and laid out in front, numbered, with a
  // leader line back to where each one came from.
  let gl = null;
  try { if (WFGL.ok) gl = new WFGL.Teardown(sbox, {items: AI, size: AZ, canvas: M.canvas, bg: M.bg, floor: false, dust: 70, dustSize: .7}); } catch (e) { gl = null; }
  const stip = h('div', 'wf-tip', sbox), sname = $('#wf-split-name'), sn = $('#wf-split-n');
  const Z0 = -420;
  function splitLayout(k) {
    const kids = kidsOf(k), n = kids.length;
    const cols = Math.max(1, Math.ceil(Math.sqrt(n * 1.5))), rows = Math.ceil(n / cols);
    const cell = Math.min(330, 1180 / cols, 1060 / rows), box = cell * .82;
    const list = ghost(Z0 - 4, .5);
    if (k !== 'add') {
      const [x, y] = homeOf(k);
      list.push({key: k, tone: '226 182 90', x, y, z: Z0, a: .5, g: .8, pick: false});
    }
    kids.forEach((p, i) => {
      const it = sheet.atlas.items[p.key], col = i % cols, row = Math.floor(i / cols), inRow = Math.min(cols, n - row * cols);
      const x = (col - (inRow - 1) / 2) * cell + 60, y = ((rows - 1) / 2 - row) * cell - 30;
      const s = Math.min(2.4, box * .82 / Math.max(it.w, it.h));
      const [hx, hy] = homeOf(p.key);
      list.push({key: p.key, from: k === 'add' ? undefined : k, pop: k === 'add', tone: GROUP_TONE[p.group], x, y, z: 260, s, a: p.on ? 1 : .8, g: .45,
        home: [hx, hy, Z0], frame: [box, box], lab: {text: '#' + pad3(p.num), dy: -box / 2 - 14, k: .7}});
    });
    return {list, w: cols * cell, h: rows * cell};
  }
  function showSplit(k) {
    cur = k;
    $$('button', chips).forEach(b => b.setAttribute('aria-current', b.dataset.key === k));
    const src = SOURCES.find(s => s.key === k), n = kidsOf(k).length;
    sn.textContent = n;
    sname.textContent = k === 'add' ? 'Synthesised parts' : src.name;
    $('#wf-split-d').textContent = k === 'add' && sheet === C
      ? 'The hidden eyelids and open mouth replace the default features. The back of the head remains visible behind the face.'
      : k === 'add'
      ? 'Four closed-eye and five open-mouth replacement parts synthesised by NB3, and three back-hair layers mapped from the Flow inner-hair texture.'
      : `Refined layer ${src.no} of ${sheet.refined.length}, divided into ${n} part${n > 1 ? 's' : ''}${n > 1 ? ' along partings, curls and overlaps' : ''}.`;
    if (!gl) return;
    const {list, w, h: hh} = splitLayout(k);
    const r = sbox.getBoundingClientRect(), asp = r.width / Math.max(r.height, 1);
    const span = Math.max(w + 260, CW * 1.1), tall = Math.max(hh + 320, CH * 1.05);
    gl.show(list, {rx: .12, ry: -.3, sway: .05, d: Math.max(tall, span / asp) / 2 / FOV, tx: 40, ty: -10},
      {dur: 1.05, stagger: Math.min(.05, .9 / list.length), arc: 120, fadeDelay: .2, camDur: 1.2});
  }
  function stopSplit() { sAuto = false; clearTimeout(sTimer); }
  function splitLoop() {
    clearTimeout(sTimer);
    if (!sAuto) return;
    sTimer = setTimeout(() => {
      if (gl && gl.visible) showSplit(TOUR[(TOUR.indexOf(cur) + 1) % TOUR.length]);
      splitLoop();
    }, 5200);
  }
  function describe(p) {
    const it = sheet.atlas.items[p.key];
    info.style.setProperty('--tone', GROUP_TONE[p.group]);
    info.innerHTML = `<span class="num">#${pad3(p.num)} · ${sheet.groups[p.group]} · ${p.sub}</span><h4>${p.name}</h4>
      <p>Canvas origin (${it.x}, ${it.y}) · ${it.w} × ${it.h} px · ${p.on ? 'visible by default' : 'replacement part, hidden by default'}<br>
      ${p.from ? 'Derived from refined layer ' + (SOURCES.find(s => s.key === p.from).no) + ': ' + SOURCES.find(s => s.key === p.from).name : p.src === 'NB3' ? 'Synthesised by Nano Banana 3, registered and composited through a mask' : 'Inner-hair texture from Flow, mapped through a mask'}</p>`;
  }
  function pick(key) {
    sel = key;
    tiles.forEach(t => t.classList.toggle('sel', t.dataset.key === key));
    const p = byKey[key];
    describe(p);
    pinfo.innerHTML = `<b>#${pad3(p.num)} · ${p.name}</b> · ${sheet.groups[p.group]} · ${p.sub}${p.on ? '' : ' · hidden replacement part'}`;
    pinfo.style.setProperty('--tone', GROUP_TONE[p.group]);
    if (cur !== sourceOf(p)) showSplit(sourceOf(p));
    if (gl) gl.highlight(key);
  }
  if (gl) {
    gl.onUser = stopSplit;
    gl.onHover = key => {
      const p = key && byKey[key];
      if (!p) { stip.classList.remove('on'); return; }
      stip.innerHTML = `<b>#${pad3(p.num)} · ${p.name}</b><span>${p.sub}${p.on ? '' : ' · hidden replacement part'}</span>`;
      stip.style.setProperty('--tone', GROUP_TONE[p.group]);
      stip.classList.add('on');
      describe(p);
      tiles.forEach(t => t.classList.toggle('sel', t.dataset.key === key));
    };
    gl.onClick = key => { if (key) stopSplit(); };
    sbox.addEventListener('pointermove', ev => {
      const r = sbox.getBoundingClientRect();
      stip.style.transform = `translate(${Math.min(ev.clientX - r.left + 14, r.width - 260)}px, ${ev.clientY - r.top + 16}px)`;
    });
  } else sbox.classList.add('wf-nogl');
  // Keep handlers on the stable parent when all 103 parts are replaced.
  for (const type of ['mouseover', 'focusin', 'click']) {
    ptable.addEventListener(type, ev => {
      const b = ev.target.closest('.wf-tile');
      if (!b || (type === 'mouseover' && b.contains(ev.relatedTarget))) return;
      if (type === 'click') stopSplit();
      pick(b.dataset.key);
    });
  }
  ptable.addEventListener('mouseleave', () => {
    if (!ptable.contains(document.activeElement)) { sel = null; tiles.forEach(t => t.classList.remove('sel')); if (gl) gl.highlight(null); }
  });
  new ResizeObserver(fitTiles).observe(ptable);
  drawExplorer = img => {
    if (gl) gl.setSheet(sheet, img);
    showSplit(TOUR[0]);
    splitLoop();
    fitTiles();
  };
}

// One selection across the banner, hero, parts table, and split explorer.
// The camera player is a separate destination, never a prerequisite to compare PSDs.
const switches = $$('.wf-switch button');
const players = $$('.wf-cast');
const browse = $('#wf-browse');
const sandLayers = browse.href;
const openPlayer = $('#wf-open-player');
const initial = root.dataset.character === 'columbina' ? C : M;
let pending, colImage;
function selectSheet(model) {
  const isCol = model === C;
  const slug = isCol ? 'columbina' : 'sandrone';
  sheet = model;
  STAGES = isCol ? colStages : sandStages;
  PIPE = isCol ? colPipe : sandPipe;
  nameOf = isCol ? colNames : sandNames;
  byKey = Object.fromEntries(sheet.parts.map(p => [p.key, p]));
  root.dataset.character = slug;
  switches.forEach(b => b.setAttribute('aria-pressed', b.dataset.character === slug));
  browse.href = isCol ? new URL('Columbina.html', sandLayers).href : sandLayers;
  browse.textContent = 'Browse ' + actorName() + ' layers ↗';
  openPlayer.href = players[isCol ? 1 : 0].href;
  openPlayer.textContent = 'Open ' + actorName() + ' ↗';
  $('#wf-h0').textContent = 'Method overview · ' + actorName();
  renderHeroControls();
  renderSource();
  renderExtraction();
  renderEyes();
  updateExplorer();
}
function displaySheet(image) {
  const style = 'url("' + image.src + '")';
  root.style.setProperty('--wf-selected',style);
  $('#wf-ptable').style.setProperty('--wf-atlas','var(--wf-selected)');
  tree.image.setAttribute('href',image.src);
  if (td) td.setSheet(sheet, image);
  if (hero) {
    hero.useSheet(sheet);
    hero.layout();
  }
  drawExplorer(image);
  showStage(Math.max(0, heroIdx), undefined, true);
  autoStep();
}
async function requestSheet(model) {
  const ticket = pending = {};
  delete heroBox.dataset.failed;
  heroBox.setAttribute('aria-busy','true');
  for (const b of switches) b.setAttribute('aria-busy', (b.dataset.character === 'columbina') === (model === C));
  try {
    const base = new Promise(whenReady);
    if (model === C && !colImage) {
      colImage = new Image();
      colImage.src = root.dataset.columbina;
    }
    await Promise.all([base, model === C && colImage.decode()]);
    if (ticket !== pending) return;
    const prev = STAGES[heroIdx]?.short;
    if (model !== sheet) {
      selectSheet(model);
      heroIdx = STAGES.findIndex(s => s.short === prev);
    }
    displaySheet(model === C ? colImage : atlas);
  } catch (error) {
    if (ticket !== pending) return;
    if (model === C) colImage = null;
    heroBox.dataset.failed = 'true';
    $('#wf-hero-name').textContent = 'Layer image unavailable. Select the character to retry.';
    console.error(error);
  } finally {
    if (ticket === pending) {
      heroBox.removeAttribute('aria-busy');
      for (const b of switches) b.removeAttribute('aria-busy');
    }
  }
}
for (const b of switches) b.addEventListener('click', async () => {
  const next = b.dataset.character === 'columbina' ? C : M;
  if (next === sheet && !heroBox.dataset.failed && !heroBox.hasAttribute('aria-busy')) return;
  const top = b.getBoundingClientRect().top;
  await requestSheet(next);
  // Sections above the switch may change height, especially the longer v10 split tree.
  if (top >= 0 && top < innerHeight) {
    window.scrollBy({top:b.getBoundingClientRect().top - top, behavior:'instant'});
  }
});
selectSheet(initial);
requestSheet(initial);


// ---------------------------------------------------------------- 7 Corner blend
{
  const W = 420, H = 300;
  const svg = sv('svg', {viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Corner blend diagram'});
  const C = [70, 250], Hh = [330, 236], V = [92, 70], D = [372, 40];
  const P = (a, b) => [0, 1].map(i => C[i] + a * (Hh[i] - C[i]) + b * (V[i] - C[i]) + a * b * (D[i] - Hh[i] - V[i] + C[i]));
  const Q = (a, b) => [0, 1].map(i => C[i] + a * (Hh[i] - C[i]) + b * (V[i] - C[i]));
  for (let i = 0; i <= 6; i++) {
    const u = i / 6;
    let d1 = '', d2 = '';
    for (let j = 0; j <= 24; j++) {
      const v = j / 24, p1 = P(u, v), p2 = P(v, u);
      d1 += (j ? 'L' : 'M') + p1[0].toFixed(1) + ' ' + p1[1].toFixed(1);
      d2 += (j ? 'L' : 'M') + p2[0].toFixed(1) + ' ' + p2[1].toFixed(1);
    }
    sv('path', {d: d1, fill: 'none', stroke: '#17212b24'}, svg);
    sv('path', {d: d2, fill: 'none', stroke: '#17212b24'}, svg);
  }
  const Dq = Q(1, 1);
  sv('path', {d: `M${C} L${Hh} L${Dq} L${V} Z`, fill: 'none', stroke: '#87919c', 'stroke-dasharray': '4 4'}, svg);
  [[C, 'C front'], [Hh, 'H side end'], [V, 'V up/down end'], [D, 'D sampled diagonal']].forEach(([p, t]) => {
    sv('circle', {cx: p[0], cy: p[1], r: 5, fill: '#17212b'}, svg);
    const e = sv('text', {x: p[0] + (p === D ? -8 : 9), y: p[1] + (p === C ? 16 : -9), 'text-anchor': p === D ? 'end' : 'start', class: 'pt', fill: '#17212b'}, svg);
    e.textContent = t;
  });
  const qd = sv('circle', {r: 5, fill: '#87919c'}, svg), pd = sv('circle', {r: 6, fill: '#b93341'}, svg);
  const seg = sv('line', {stroke: '#b93341', 'stroke-width': 2.4}, svg);
  const lab = sv('text', {class: 'pt', fill: '#b93341'}, svg);
  const upd = () => {
    const a = +$('#wf-a').value, b = +$('#wf-b').value, p = P(a, b), q = Q(a, b);
    $('#wf-av').textContent = a.toFixed(2); $('#wf-bv').textContent = b.toFixed(2);
    qd.setAttribute('cx', q[0]); qd.setAttribute('cy', q[1]);
    pd.setAttribute('cx', p[0]); pd.setAttribute('cy', p[1]);
    seg.setAttribute('x1', q[0]); seg.setAttribute('y1', q[1]); seg.setAttribute('x2', p[0]); seg.setAttribute('y2', p[1]);
    lab.setAttribute('x', p[0] + 10); lab.setAttribute('y', p[1] + 18);
    lab.textContent = `ab = ${(a * b).toFixed(2)}`;
  };
  $('#wf-a').addEventListener('input', upd); $('#wf-b').addEventListener('input', upd);
  upd();
  $('#wf-bil').appendChild(svg);
}
}

// §6c. Both rigs use the same numbered reference frame. The diagrams contain
// character-space offsets from the wrist, without video or camera input.
function handStudy() {
  const study = document.getElementById('wf-hands');
  if (!study) return;
  const buttons = [...study.querySelectorAll('#wf-hand-poses button')];
  for (const [index, button] of buttons.entries()) {
    button.addEventListener('click', () => {
      frame.value = button.dataset.frame;
      update();
      buttons.forEach((b, n) => b.setAttribute('aria-pressed', String(n === index)));
      study.querySelectorAll('.wf-cast').forEach(a => {
        a.querySelectorAll('img').forEach((pic, n) => { pic.hidden = n !== index; });
      });
    });
  }
  const slider = study.querySelector('.wf-overhead input');
  slider.addEventListener('input', () => slider.parentElement.style.setProperty('--pos', slider.value + '%'));

  const source = document.getElementById('wf-hand-track');
  let record;
  const diagram = document.getElementById('wf-hand-svg');
  const frame = document.getElementById('wf-hand-frame');
  const side = document.getElementById('wf-hand-side');
  const output = frame.nextElementSibling;
  let track = 0;
  function node(parent, type, attrs) {
    const element = document.createElementNS('http://www.w3.org/2000/svg', type);
    for (const key in attrs) element.setAttribute(key, attrs[key]);
    parent.appendChild(element);
    return element;
  }
  const plots = ['#ffb49c', '#70ded4'].map(stroke => {
    const g = node(diagram, 'g', {stroke, 'stroke-width':3.6, fill:'#0d131b'});
    const lines = node(g, 'path', {fill:'none', 'stroke-linejoin':'round'});
    const dots = Array.from({length:21}, (_, n) => node(g, 'circle', {
      r: n === 0 ? 7.8 : n % 4 === 0 ? 6.4 : 5, fill:n % 4 === 0 ? stroke : '#0d131b'
    }));
    return {lines, dots};
  });
  async function loadTrack() {
    if (record || diagram.hasAttribute('aria-busy')) return;
    diagram.setAttribute('aria-busy', 'true');
    output.textContent = 'Loading…';
    try {
      if (source.dataset.src) {
        const response = await fetch(source.dataset.src);
        if (!response.ok) throw new Error('Hand track: ' + response.status);
        record = await response.json();
      } else {
        record = JSON.parse(source.textContent);
      }
      update();
    } catch (error) {
      record = null;
      output.textContent = 'Move slider to retry';
      console.error(error);
    } finally {
      diagram.removeAttribute('aria-busy');
    }
  }
  function update() {
    if (!record) return loadTrack();
    const k = Number(frame.value), xy = record.points[k][track];
    let l = 0, t = 0, r = 0, b = 0;
    for (let i = 0; i < xy.length; i += 2) {
      l = Math.min(l, xy[i]); r = Math.max(r, xy[i]);
      t = Math.min(t, xy[i+1]); b = Math.max(b, xy[i+1]);
    }
    const scale = Math.min(353 / Math.max(1, r-l), 238 / Math.max(1, b-t));
    plots.forEach(({lines, dots}, i) => {
      const p = dots.map((dot, n) => {
        const x = 205 + 410*i + (xy[42*i + 2*n] - (l+r)/2)*scale;
        const y = 146 + (xy[42*i + 2*n+1] - (t+b)/2)*scale;
        dot.setAttribute('cx', x); dot.setAttribute('cy', y);
        return x + ',' + y;
      });
      const digits = [1,5,9,13,17].map(n => 'M' + p[0] + 'L' + p.slice(n,n+4).join(' '));
      lines.setAttribute('d', digits.join('') + 'M' + [5,9,13,17].map(n => p[n]).join('L'));
    });
    const measured = Number(record.valid[k]) & (track ? 1 : 2);
    output.textContent = k + ' / 634';
    side.textContent = track ? 'Track B' : 'Track A';
    frame.setAttribute('aria-valuetext', 'Frame ' + k + (measured ? ', accepted' : ', reconstructed'));
    diagram.setAttribute('aria-label', side.textContent + ', ' + frame.getAttribute('aria-valuetext') +
      '. Original projection on the left, revised projection on the right.');
  }
  side.addEventListener('click', () => { track = 1-track; update(); });
  frame.addEventListener('input', update);
  new IntersectionObserver((entries, observer) => {
    if (entries.some(e => e.isIntersecting)) {
      observer.disconnect();
      loadTrack();
    }
  }, {rootMargin: '600px 0px'}).observe(study);
}
})();
