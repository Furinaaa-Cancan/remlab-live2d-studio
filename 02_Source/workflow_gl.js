// WebGL 2 teardown renderer for the workflow poster.
// Every layer is a textured quad cut from the packed atlas. The caller hands
// over a list of target poses; the renderer flies each quad there with a
// staggered, arcing tween, sweeps a cut line across layers that were just
// split off their parent, and draws rim glow, leader lines, cell frames,
// number labels, a floor grid and drifting dust. Hover picking uses a 1-pixel
// ID pass.
function createWorkflowGL() {
'use strict';

const M4 = {
  I() { const o = new Float32Array(16); o[0] = o[5] = o[10] = o[15] = 1; return o; },
  mul(a, b) {
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
      o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
    }
    return o;
  },
  persp(fov, asp, n, f) {
    const t = 1 / Math.tan(fov / 2), o = new Float32Array(16);
    o[0] = t / asp; o[5] = t; o[10] = (f + n) / (n - f); o[11] = -1; o[14] = 2 * f * n / (n - f);
    return o;
  },
  T(x, y, z) { const o = M4.I(); o[12] = x; o[13] = y; o[14] = z; return o; },
  S(x, y, z) { const o = M4.I(); o[0] = x; o[5] = y; o[10] = z; return o; },
  RX(a) { const c = Math.cos(a), s = Math.sin(a), o = M4.I(); o[5] = c; o[6] = s; o[9] = -s; o[10] = c; return o; },
  RY(a) { const c = Math.cos(a), s = Math.sin(a), o = M4.I(); o[0] = c; o[2] = -s; o[8] = s; o[10] = c; return o; },
  apply(m, x, y, z) {
    const w = m[3] * x + m[7] * y + m[11] * z + m[15];
    return [(m[0] * x + m[4] * y + m[8] * z + m[12]) / w, (m[1] * x + m[5] * y + m[9] * z + m[13]) / w,
      (m[2] * x + m[6] * y + m[10] * z + m[14]) / w, w];
  },
};

const QUAD_VS = `#version 300 es
in vec2 aP;
uniform mat4 uMVP;
uniform vec4 uL;
out vec2 vL;
void main() { vL = mix(uL.xy, uL.zw, aP); gl_Position = uMVP * vec4(aP, 0., 1.); }`;

const QUAD_FS = `#version 300 es
precision highp float;
uniform sampler2D uT;
uniform vec4 uUV;
uniform vec2 uR;
uniform float uA, uG, uCut, uHot, uSolid, uPick;
uniform vec3 uC, uTint, uSolidC, uId;
in vec2 vL;
out vec4 o;
bool inside(vec2 l) { return l.x >= 0. && l.y >= 0. && l.x <= 1. && l.y <= 1.; }
vec4 tex(vec2 l) { return inside(l) ? texture(uT, mix(uUV.xy, uUV.zw, l)) : vec4(0.); }
void main() {
  vec4 c = uSolid > .5 ? (inside(vL) ? vec4(uSolidC, 1.) : vec4(0.)) : tex(vL);
  if (uPick > .5) { if (c.a < .35) discard; o = vec4(uId, 1.); return; }
  c.rgb *= uTint;
  float n = 0.;
  if (uG + uHot > .001 && c.a < .97) {
    for (int i = 0; i < 8; i++) {
      float a = float(i) * .7854;
      vec2 d = vec2(cos(a), sin(a)) * uR;
      n = max(n, max(tex(vL + d).a, tex(vL + d * .5).a));
    }
  }
  float rim = clamp(n - c.a, 0., 1.);
  float s = dot(vL, vec2(.62, .38));
  float line = (uCut > 0. && uCut < 1.) ? exp(-pow((s - (uCut * 1.3 - .15)) / .011, 2.)) : 0.;
  float body = max(c.a, n * .7);
  float flash = (uCut > 0. && uCut < 1.) ? .35 * (1. - uCut) * c.a : 0.;
  vec3 col = c.rgb + uC * rim * (uG * 1.4 + uHot * 2.2) + vec3(1., .9, .66) * (line * body * 2.4 + flash);
  float al = c.a + rim * (uG * .55 + uHot * .9) + line * body * .9;
  o = vec4(col, clamp(al, 0., 1.)) * uA;
}`;

const LINE_VS = `#version 300 es
in vec3 aP; in vec4 aC;
uniform mat4 uVP;
out vec4 vC;
void main() { vC = aC; gl_Position = uVP * vec4(aP, 1.); }`;
const LINE_FS = `#version 300 es
precision mediump float;
in vec4 vC; out vec4 o;
void main() { o = vec4(vC.rgb * vC.a, vC.a); }`;

const DUST_VS = `#version 300 es
in vec4 aP;
uniform mat4 uVP; uniform float uT, uPx;
out float vK;
void main() {
  float p = aP.w;
  vec3 q = aP.xyz + vec3(sin(uT * .21 + p * 7.) * 40., sin(uT * .17 + p * 3.) * 60. + mod(uT * 14. + p * 900., 1400.) - 700., cos(uT * .13 + p * 5.) * 40.);
  gl_Position = uVP * vec4(q, 1.);
  gl_PointSize = uPx * (1.2 + .8 * sin(uT * 1.7 + p * 11.)) / gl_Position.w;
  vK = p;
}`;
const DUST_FS = `#version 300 es
precision mediump float;
in float vK; out vec4 o;
void main() {
  float d = length(gl_PointCoord - .5) * 2.;
  float a = smoothstep(1., 0., d) * .55;
  vec3 c = mix(vec3(1., .82, .45), vec3(.45, .85, 1.), step(.62, fract(vK * 13.7)));
  o = vec4(c * a, a);
}`;

function compile(gl, vs, fs) {
  const p = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  const u = {};
  const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
  for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
  return {p, u};
}

const ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
const rgb = t => t.split(' ').map(v => +v / 255);
const KEYS = ['x', 'y', 'z', 's', 'a', 'g', 'tilt'];

class Teardown {
  // o: {atlas: Image, items: {key: {x,y,w,h,s,a}}, size: [w,h] atlas, canvas: [CW,CH], bg: '#rrggbb'}
  constructor(box, o) {
    this.box = box; this.o = o;
    const cv = this.cv = document.createElement('canvas');
    cv.className = 'wf-gl';
    box.appendChild(cv);
    const gl = this.gl = cv.getContext('webgl2', {premultipliedAlpha: true, antialias: true, alpha: true});
    if (!gl) { cv.remove(); throw new Error('no webgl2'); }
    this.qp = compile(gl, QUAD_VS, QUAD_FS);
    this.lp = compile(gl, LINE_VS, LINE_FS);
    this.dp = compile(gl, DUST_VS, DUST_FS);
    this.quad = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.quad);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    this.qvao = gl.createVertexArray();
    gl.bindVertexArray(this.qvao);
    const qa = gl.getAttribLocation(this.qp.p, 'aP');
    gl.enableVertexAttribArray(qa); gl.vertexAttribPointer(qa, 2, gl.FLOAT, false, 0, 0);
    // Atlas and label textures.
    this.image = o.atlas;
    this.tex = null;
    this.lab = document.createElement('canvas');
    this.lab.width = 1024; this.lab.height = 1024;
    this.labCtx = this.lab.getContext('2d');
    this.labMap = new Map(); this.labDirty = false;
    this.labTex = null;
    // Lines: floor (static) and dynamic overlays.
    this.lvao = gl.createVertexArray(); this.lbuf = gl.createBuffer();
    gl.bindVertexArray(this.lvao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.lbuf);
    const la = gl.getAttribLocation(this.lp.p, 'aP'), lc = gl.getAttribLocation(this.lp.p, 'aC');
    gl.enableVertexAttribArray(la); gl.vertexAttribPointer(la, 3, gl.FLOAT, false, 28, 0);
    gl.enableVertexAttribArray(lc); gl.vertexAttribPointer(lc, 4, gl.FLOAT, false, 28, 12);
    this.floor = this.floorLines(o.floor == null ? -660 : o.floor);
    // Dust.
    this.dvao = gl.createVertexArray(); const db = gl.createBuffer();
    gl.bindVertexArray(this.dvao);
    gl.bindBuffer(gl.ARRAY_BUFFER, db);
    const nd = o.dust == null ? 220 : o.dust, dust = new Float32Array(nd * 4);
    for (let i = 0; i < nd; i++) {
      dust[i * 4] = (Math.random() - .5) * 2600; dust[i * 4 + 1] = (Math.random() - .5) * 1400;
      dust[i * 4 + 2] = (Math.random() - .5) * 1800; dust[i * 4 + 3] = Math.random();
    }
    gl.bufferData(gl.ARRAY_BUFFER, dust, gl.STATIC_DRAW);
    const da = gl.getAttribLocation(this.dp.p, 'aP');
    gl.enableVertexAttribArray(da); gl.vertexAttribPointer(da, 4, gl.FLOAT, false, 0, 0);
    this.nd = nd;
    gl.bindVertexArray(null);
    // State.
    this.items = new Map(); this.order = [];
    this.cam = {rx: 0, ry: 0, d: 1500, tx: 0, ty: 0, sway: 0};
    this.camFrom = {...this.cam}; this.camTo = {...this.cam}; this.camT0 = 0; this.camDur = 1;
    this.drag = {x: 0, y: 0}; this.mouse = null; this.hoverKey = null; this.pickFbo = null;
    this.visible = false; this.raf = 0; this.t0 = performance.now(); this.lastPick = 0;
    this.onHover = null; this.onUser = null;
    new ResizeObserver(() => this.resize()).observe(box);
    // Retain the user's camera and selection, not large GPU surfaces for
    // every section of the scrolled document or every cached history entry.
    let inside = false, away = false;
    const sync = () => {
      this.visible = inside && !away && !document.hidden;
      clearTimeout(this.retire);
      if (this.visible) {
        this.resize();
      } else {
        cancelAnimationFrame(this.raf); this.raf = 0;
        this.mouse = null; this.setHover(null);
        if (away || document.hidden) this.releaseSurfaces();
        else this.retire = setTimeout(() => this.releaseSurfaces(), 500);
      }
    };
    new IntersectionObserver(es => {
      inside = es.at(-1).intersectionRatio > 0;
      sync();
    }, {threshold: [0, .001]}).observe(box);
    document.addEventListener('visibilitychange', sync);
    window.addEventListener('pagehide', () => { away = true; sync(); });
    window.addEventListener('pageshow', () => { away = false; sync(); });
    let p = null;
    cv.addEventListener('pointerdown', ev => {
      p = {x: ev.clientX, y: ev.clientY, dx: this.drag.x, dy: this.drag.y, moved: false};
      cv.setPointerCapture(ev.pointerId);
    });
    cv.addEventListener('pointermove', ev => {
      const r = cv.getBoundingClientRect();
      this.mouse = [ev.clientX - r.left, ev.clientY - r.top];
      if (p) {
        const dx = ev.clientX - p.x, dy = ev.clientY - p.y;
        if (Math.abs(dx) + Math.abs(dy) > 4 && !p.moved) { p.moved = true; this.onUser && this.onUser(); }
        this.drag.x = Math.max(-.7, Math.min(.7, p.dx + dx * .005));
        this.drag.y = Math.max(-.45, Math.min(.45, p.dy + dy * .004));
      }
      this.kick();
    });
    const up = ev => {
      if (p && !p.moved && this.onClick) this.onClick(this.hoverKey);
      p = null;
    };
    cv.addEventListener('pointerup', up);
    cv.addEventListener('pointercancel', () => { p = null; });
    cv.addEventListener('pointerleave', () => { this.mouse = null; this.setHover(null); this.kick(); });
    cv.addEventListener('webglcontextlost', ev => { ev.preventDefault(); this.lost = true; });
    this.resize();
  }
  setSheet(sheet, img) {
    // Keys like p:001 are local to one PSD. Never interpolate between two characters.
    if (img !== this.image) {
      if (this.tex) this.gl.deleteTexture(this.tex);
      this.tex = null;
      this.image = img;
    }
    Object.assign(this.o, {items: sheet.atlas.items, size: sheet.atlas.size, canvas: sheet.canvas, bg: sheet.bg});
    this.items.clear();
    this.mouse = this.forced = null;
    this.setHover(null);
    this.kick();
  }
  texture(src) {
    const gl = this.gl, t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }
  label(text) {
    let r = this.labMap.get(text);
    if (r) return r;
    const n = this.labMap.size, W = 128, H = 32, c = this.labCtx;
    const x = (n % 8) * W, y = Math.floor(n / 8) * H;
    c.clearRect(x, y, W, H);
    c.font = '700 22px ui-monospace,"SF Mono",Menlo,monospace';
    c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = '#fff';
    c.fillText(text, x + W / 2, y + H / 2 + 1);
    r = [x / 1024, y / 1024, (x + W) / 1024, (y + H) / 1024];
    this.labMap.set(text, r); this.labDirty = true;
    return r;
  }
  floorLines(Y) {
    const v = [];
    const push = (x1, z1, x2, z2) => {
      for (const [x, z] of [[x1, z1], [x2, z2]]) {
        const f = Math.max(0, 1 - Math.hypot(x, z) / 1900);
        v.push(x, Y, z, .55, .72, .9, .16 * f * f);
      }
    };
    for (let i = -1800; i <= 1800; i += 120) { push(i, -1800, i, 1800); push(-1800, i, 1800, i); }
    // Split long lines so the fade follows distance.
    const out = [];
    for (let i = 0; i < v.length; i += 14) {
      const a = v.slice(i, i + 7), b = v.slice(i + 7, i + 14);
      for (let k = 0; k < 24; k++) {
        for (const t of [k / 24, (k + 1) / 24]) {
          const x = a[0] + (b[0] - a[0]) * t, z = a[2] + (b[2] - a[2]) * t, f = Math.max(0, 1 - Math.hypot(x, z) / 1900);
          out.push(x, Y, z, .55, .72, .9, .2 * f * f);
        }
      }
    }
    return new Float32Array(out);
  }
  releasePick() {
    if (!this.pickFbo) return;
    this.gl.deleteFramebuffer(this.pickFbo);
    this.gl.deleteTexture(this.pickTexture);
    this.pickFbo = this.pickTexture = null;
  }
  releaseSurfaces() {
    this.releasePick();
    if (this.tex) this.gl.deleteTexture(this.tex);
    if (this.labTex) this.gl.deleteTexture(this.labTex);
    this.tex = this.labTex = null;
    if (this.cv.width !== 1 || this.cv.height !== 1) this.cv.width = this.cv.height = 1;
  }
  resize() {
    const r = this.box.getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 1.75);
    if (!r.width || !r.height) return;
    this.cv.style.width = r.width + 'px'; this.cv.style.height = r.height + 'px';
    this.dpr = dpr;
    if (!this.visible) return;
    const w = Math.round(r.width * dpr), h = Math.round(r.height * dpr);
    if (this.cv.width !== w || this.cv.height !== h) {
      this.cv.width = w; this.cv.height = h;
    }
    this.kick();
  }
  // World position of a canvas point (origin at the canvas centre, y up).
  world(x, y) { return [x - this.o.canvas[0] / 2, this.o.canvas[1] / 2 - y]; }
  home(key) {
    if (key === 'BG') return this.world(this.o.canvas[0] / 2, this.o.canvas[1] / 2);
    const it = this.o.items[key];
    return this.world(it.x + it.w / 2, it.y + it.h / 2);
  }
  size(key) { if (key === 'BG') return this.o.canvas; const it = this.o.items[key]; return [it.w, it.h]; }
  now() { return performance.now(); }
  cur(s, t) {
    const p = s.dur ? Math.max(0, Math.min(1, (t - s.t0) / s.dur)) : 1, e = ease(p), o = {};
    for (const k of KEYS) o[k] = s.from[k] + (s.to[k] - s.from[k]) * e;
    o.z += Math.sin(Math.PI * p) * (s.arc || 0);
    return o;
  }
  // list: [{key, tone, x,y,z (world), s, a, g, tilt, from, home:[x,y,z], frame:[w,h], lab:{text,dy}, pick}]
  show(list, cam, opt = {}) {
    const t = this.now(), dur = (opt.dur == null ? 1.1 : opt.dur) * 1000, stagger = (opt.stagger || 0) * 1000;
    const keep = new Set(list.map(i => i.key));
    for (const s of this.items.values()) {
      if (keep.has(s.key)) continue;
      const c = this.cur(s, t);
      s.from = c; s.to = {...c, a: 0}; s.t0 = t + (opt.fadeDelay || 0) * 1000; s.dur = 450; s.arc = 0; s.dead = true;
    }
    list.forEach((it, i) => {
      let s = this.items.get(it.key);
      const to = {x: it.x, y: it.y, z: it.z || 0, s: it.s == null ? 1 : it.s, a: it.a == null ? 1 : it.a, g: it.g || 0, tilt: it.tilt || 0};
      const delay = (it.delay != null ? it.delay * 1000 : i * stagger);
      if (!s) {
        const src = it.from && this.items.get(it.from);
        // A child starts exactly over its own pixels inside the parent.
        let from = {...to, a: 0};
        if (src) {
          const c = this.cur(src, t), hc = this.home(it.key), hp = this.home(it.from);
          from = {...c, g: 0, x: c.x + (hc[0] - hp[0]) * c.s, y: c.y + (hc[1] - hp[1]) * c.s, s: c.s * (to.s0 || 1)};
        }
        if (!src && it.pop) { from.s = to.s * .6; from.z = to.z + 120; }
        s = {key: it.key, from, to, t0: t + delay, dur, arc: 0};
        // A split-off layer is cut first, then flies out.
        if (src || opt.cutAll) { s.cut0 = t + delay; s.t0 += 420; }
        this.items.set(it.key, s);
      } else {
        s.from = this.cur(s, t); s.to = to; s.t0 = t + delay; s.dur = dur;
      }
      s.dead = false; s.idx = i; s.arc = opt.arc || 0;
      s.tone = rgb(it.tone || '255 255 255');
      s.home = it.home || null; s.frame = it.frame || null; s.lab = it.lab || null;
      s.pick = it.pick !== false; s.solid = it.key === 'BG'; s.tint = it.tint || null;
      s.hot = !!it.hot;
    });
    if (cam) {
      this.camFrom = this.camNow(t); this.camTo = {...this.camFrom, ...cam}; this.camT0 = t; this.camDur = (opt.camDur || 1.3) * 1000;
    }
    this.n = list.length;
    this.kick();
  }
  camNow(t) {
    const p = Math.max(0, Math.min(1, (t - this.camT0) / this.camDur)), e = ease(p), o = {};
    for (const k in this.camTo) o[k] = (this.camFrom[k] ?? this.camTo[k]) + (this.camTo[k] - (this.camFrom[k] ?? this.camTo[k])) * e;
    return o;
  }
  setHover(key) {
    if (key === this.hoverKey) return;
    this.hoverKey = key;
    this.onHover && this.onHover(key);
  }
  highlight(key) { this.forced = key; this.kick(); }
  kick() { if (!this.raf && this.visible && !this.lost) this.raf = requestAnimationFrame(() => this.frame()); }
  matrices(t) {
    const c = this.camNow(t), W = this.cv.width, H = this.cv.height;
    const fov = 28 * Math.PI / 180, d = c.d;
    const P = M4.persp(fov, W / H, 20, 20000);
    const sw = (t - this.t0) / 1000;
    const ry = c.ry + this.drag.x + Math.sin(sw / 3.1) * c.sway, rx = c.rx + this.drag.y + Math.sin(sw / 4.3) * c.sway * .35;
    const V = M4.mul(M4.T(0, 0, -d), M4.mul(M4.RX(rx), M4.mul(M4.RY(ry), M4.T(-c.tx, -c.ty, 0))));
    return {P, V, VP: M4.mul(P, V), c};
  }
  // Screen position (CSS px) of a world point.
  project(x, y, z) {
    const {VP} = this.matrices(this.now()), q = M4.apply(VP, x, y, z);
    return [(q[0] * .5 + .5) * this.cv.width / this.dpr, (.5 - q[1] * .5) * this.cv.height / this.dpr, q[3] > 0];
  }
  frame() {
    this.raf = 0;
    if (!this.visible || this.lost) return;
    if (!this.tex && this.image) this.tex = this.texture(this.image);
    if (!this.labTex) { this.labTex = this.texture(this.lab); this.labDirty = false; }
    const gl = this.gl, t = this.now(), {VP, V, c} = this.matrices(t);
    if (this.labDirty) {
      gl.bindTexture(gl.TEXTURE_2D, this.labTex);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.lab);
      this.labDirty = false;
    }
    let moving = c.sway > 0 || t - this.camT0 < this.camDur;
    // Current poses, depth-sorted back to front.
    const draw = [];
    for (const s of [...this.items.values()]) {
      const q = this.cur(s, t);
      if (t < s.t0 + s.dur + 50) moving = true;
      if (s.dead && t > s.t0 + s.dur) { this.items.delete(s.key); continue; }
      if (s.cut0 && t < s.cut0 + 900) moving = true;
      // Every quad lies in a plane parallel to XY and the camera stays on the
      // +z side, so world z alone gives the painter's order.
      draw.push({s, q, key: q.z - (s.idx || 0) * 1e-3});
    }
    draw.sort((a, b) => a.key - b.key);
    this.order = draw.map(d => d.s.key);
    const hoverKey = this.forced || this.hoverKey;
    gl.viewport(0, 0, this.cv.width, this.cv.height);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    // Floor.
    if (this.o.floor !== false) this.lines(VP, this.floor);
    // Dust.
    if (this.nd) {
      gl.useProgram(this.dp.p); gl.bindVertexArray(this.dvao);
      gl.uniformMatrix4fv(this.dp.u.uVP, false, VP);
      gl.uniform1f(this.dp.u.uT, (t - this.t0) / 1000);
      gl.uniform1f(this.dp.u.uPx, 5200 * this.dpr * (this.o.dustSize || 1));
      gl.blendFunc(gl.ONE, gl.ONE);
      gl.drawArrays(gl.POINTS, 0, this.nd);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      moving = true;
    }
    // Leader lines and cell frames.
    const lv = [];
    for (const {s, q} of draw) {
      const hot = s.key === hoverKey;
      if (s.home && q.a > .02) {
        const [r, g, b] = s.tone, al = (hot ? .95 : (this.o.lineA == null ? .2 : this.o.lineA)) * q.a * (s.to.a ? 1 : 0);
        lv.push(q.x, q.y, q.z, r, g, b, al, s.home[0], s.home[1], s.home[2], r, g, b, al * .35);
      }
      if (s.frame && q.a > .02) {
        const [w, h] = s.frame, [r, g, b] = s.tone, al = (hot ? .95 : .38) * q.a, x0 = q.x - w / 2, x1 = q.x + w / 2, y0 = q.y - h / 2, y1 = q.y + h / 2, z = q.z - 1;
        for (const [a1, b1, a2, b2] of [[x0, y0, x1, y0], [x1, y0, x1, y1], [x1, y1, x0, y1], [x0, y1, x0, y0]]) {
          lv.push(a1, b1, z, r, g, b, al, a2, b2, z, r, g, b, al);
        }
      }
    }
    if (lv.length) this.lines(VP, new Float32Array(lv));
    // Quads.
    if (!this.tex) { if (moving && this.visible) this.kick(); return; }
    gl.useProgram(this.qp.p); gl.bindVertexArray(this.qvao);
    gl.uniform1f(this.qp.u.uPick, 0);
    for (const {s, q} of draw) {
      if (q.a < .004) continue;
      const hot = s.key === hoverKey || s.hot;
      this.quadDraw(VP, s, q, hot, t);
      if (s.lab && q.a > .02) this.labelDraw(VP, s, q, hot);
    }
    // Hovered part, also shown in place on the ghost.
    if (hoverKey && this.o.ghostHover) {
      const s = this.items.get(hoverKey);
      if (s && s.home) this.quadDraw(VP, s, {x: s.home[0], y: s.home[1], z: s.home[2] + 2, s: s.to.s0 || 1, a: 1, g: 1, tilt: 0}, true, t, true);
    }
    // Picking.
    if (this.mouse && t - this.lastPick > 40) { this.lastPick = t; this.pick(VP, draw); }
    if (moving && this.visible) this.kick();
  }
  lines(VP, data) {
    const gl = this.gl;
    gl.useProgram(this.lp.p); gl.bindVertexArray(this.lvao);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.lbuf);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
    gl.uniformMatrix4fv(this.lp.u.uVP, false, VP);
    gl.drawArrays(gl.LINES, 0, data.length / 7);
  }
  model(VP, s, q, w, h, m) {
    const lx = -m / w, ly = -m / h;
    const W = w * q.s, H = h * q.s;
    let M = M4.mul(M4.T(q.x, q.y, q.z), M4.RY(q.tilt));
    M = M4.mul(M, M4.S(W, -H, 1));
    M = M4.mul(M, M4.T(-.5 + lx, -.5 + ly, 0));
    M = M4.mul(M, M4.S(1 - 2 * lx, 1 - 2 * ly, 1));
    return {MVP: M4.mul(VP, M), L: [lx, ly, 1 - lx, 1 - ly]};
  }
  quadDraw(VP, s, q, hot, t, ghost, wh) {
    const gl = this.gl, u = this.qp.u, [w, h] = wh || this.size(s.key), m = wh ? 0 : 9, rr = Math.min(3.2 / Math.max(q.s, .05), 8);
    const {MVP, L} = this.model(VP, s, q, w, h, m);
    gl.uniformMatrix4fv(u.uMVP, false, MVP);
    gl.uniform4f(u.uL, L[0], L[1], L[2], L[3]);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.uniform1i(u.uT, 0);
    if (s.solid || wh) {
      gl.uniform1f(u.uSolid, 1);
      const c = this.o.bg.match(/\w\w/g).map(v => parseInt(v, 16) / 255);
      gl.uniform3f(u.uSolidC, c[0], c[1], c[2]);
      gl.uniform4f(u.uUV, 0, 0, 1, 1);
    } else {
      gl.uniform1f(u.uSolid, 0);
      const a = this.o.items[s.key].a, Z = this.o.size;
      gl.uniform4f(u.uUV, a[0] / Z[0], a[1] / Z[1], (a[0] + a[2]) / Z[0], (a[1] + a[3]) / Z[1]);
    }
    gl.uniform2f(u.uR, rr / w, rr / h);
    gl.uniform1f(u.uA, q.a);
    gl.uniform1f(u.uG, s.solid ? 0 : q.g);
    gl.uniform1f(u.uHot, hot && !s.solid ? 1 : 0);
    gl.uniform3f(u.uC, ...(ghost ? [1, .85, .5] : s.tone));
    gl.uniform3f(u.uTint, ...(s.tint || [1, 1, 1]));
    const cut = s.cut0 ? (t - s.cut0) / 750 : 1;
    gl.uniform1f(u.uCut, Math.max(0, Math.min(1, cut)));
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }
  labelDraw(VP, s, q, hot) {
    const gl = this.gl, u = this.qp.u, r = this.label(s.lab.text), w = 128, h = 32, k = s.lab.k || .7;
    const p = {x: q.x, y: q.y + s.lab.dy, z: q.z, s: k * (hot ? 1.25 : 1), a: q.a * (s.lab.a == null ? 1 : s.lab.a), tilt: q.tilt};
    const {MVP, L} = this.model(VP, s, p, w, h, 0);
    gl.uniformMatrix4fv(u.uMVP, false, MVP);
    gl.uniform4f(u.uL, L[0], L[1], L[2], L[3]);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.labTex);
    gl.uniform4f(u.uUV, r[0], r[1], r[2], r[3]);
    gl.uniform1f(u.uSolid, 0); gl.uniform1f(u.uG, 0); gl.uniform1f(u.uHot, 0); gl.uniform1f(u.uCut, 1);
    gl.uniform1f(u.uA, p.a);
    const tn = hot ? [1, 1, 1] : s.tone.map(v => .55 + v * .45);
    gl.uniform3f(u.uTint, ...tn);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }
  pick(VP, draw) {
    const gl = this.gl, W = this.cv.width, H = this.cv.height;
    if (!this.pickFbo) {
      const fb = gl.createFramebuffer(), tx = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tx);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tx, 0);
      this.pickFbo = fb; this.pickTexture = tx;
    }
    const x = Math.round(this.mouse[0] * this.dpr), y = H - 1 - Math.round(this.mouse[1] * this.dpr);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.pickFbo);
    // Translate the original viewport so the target pixel lands on the
    // only texel in the ID buffer. No canvas-sized picking surface needed.
    gl.viewport(-x, -y, W, H);
    gl.disable(gl.BLEND); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.useProgram(this.qp.p); gl.bindVertexArray(this.qvao);
    gl.uniform1f(this.qp.u.uPick, 1);
    draw.forEach(({s, q}, i) => {
      if (!s.pick || s.dead || q.a < .5 || s.solid) return;
      const n = i + 1;
      gl.uniform3f(this.qp.u.uId, (n & 255) / 255, ((n >> 8) & 255) / 255, 0);
      // A part laid out in a framed cell is picked anywhere inside the frame.
      if (s.frame) this.quadDraw(VP, s, {...q, s: 1}, false, 0, false, s.frame);
      else this.quadDraw(VP, s, q, false, 0);
      gl.uniform1f(this.qp.u.uPick, 1);
    });
    const px = new Uint8Array(4);
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    gl.viewport(0, 0, W, H); gl.enable(gl.BLEND);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.uniform1f(this.qp.u.uPick, 0);
    const i = px[3] ? px[0] + px[1] * 256 - 1 : -1;
    this.setHover(i >= 0 && draw[i] ? draw[i].s.key : null);
    this.cv.style.cursor = this.hoverKey ? 'pointer' : '';
  }
}

// The two constructors handle context creation failure themselves.
const ok = typeof WebGL2RenderingContext !== 'undefined';
return {Teardown, ok};
}
