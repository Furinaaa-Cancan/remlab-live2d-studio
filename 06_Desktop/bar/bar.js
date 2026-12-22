'use strict';
// Floating toolbar: the capsule's buttons send actions, the settings panel
// changes settings; the shell sends back the character's state and settings.
const $ = id => document.getElementById(id);
const cap = $('cap'), tip = $('tip'), more = $('more'), who = $('who');

for (const b of document.querySelectorAll('[data-action]')) b.addEventListener('click', () => bar.action(b.dataset.action));

// Only the capsule and the open panel take the mouse; the rest of the
// window lets clicks through to her and the desktop.
let inside = false;
const setInside = on => { if (on !== inside) bar.interactive(inside = on); };
addEventListener('mousemove', e => setInside(!!e.target.closest?.('.cap, .panel.open')));
document.documentElement.addEventListener('mouseleave', () => { setInside(false); hideTip(); });
// The shell saw the pointer outside while this page still thinks it is here.
// A slider being dragged keeps the pointer, wherever it goes.
let pressed = false;
addEventListener('pointerdown', () => { pressed = true; }, true);
for (const type of ['pointerup', 'pointercancel']) addEventListener(type, () => { pressed = false; }, true);
bar.onLeft(() => { if (!pressed) { setInside(false); hideTip(); } });

// Names pop out to the left after a short hover (not while the panel is open).
let tipFor = null, tipTimer = 0;
function showTip(b) {
  const name = b.dataset.tip, note = b.dataset.note || '';
  if (!name || open) return hideTip();
  tip.querySelector('b').textContent = name;
  // A long note (the camera's live status) wraps between its 「 · 」 parts,
  // so it stays in the box (bar.css).
  const parts = note ? note.split(' · ') : [];
  tip.querySelector('span').replaceChildren(...parts.flatMap((part, i) => {
    const piece = document.createElement('i');
    piece.textContent = i < parts.length - 1 ? `${part} ·` : part;
    return i ? [' ', piece] : [piece];
  }));
  const r = b.getBoundingClientRect();
  tip.style.top = `${r.top + r.height / 2}px`;
  tip.classList.add('on');
}
function hideTip() { clearTimeout(tipTimer); tipFor = null; tip.classList.remove('on'); }
cap.addEventListener('mouseover', e => {
  const b = e.target.closest('button');
  if (b === tipFor) return;
  clearTimeout(tipTimer); tipFor = b;
  if (!b) return hideTip();
  tipTimer = setTimeout(() => showTip(b), tip.classList.contains('on') ? 0 : 280);
});
cap.addEventListener('mouseleave', hideTip);

// ---------------------------------------------------------------- panels
// Two panels open beside the capsule, one at a time: the character chooser
// (avatar button) and the settings (sliders button).
const PANELS = {chars: [$('chars'), who], settings: [$('panel'), more]};
let open = null, prefs = null;
function setOpen(name) {
  if (name === open) return;
  const was = open;
  open = name;
  hideTip();
  for (const [key, [section, button]] of Object.entries(PANELS)) {
    section.classList.toggle('open', key === name);
    section.setAttribute('aria-hidden', String(key !== name));
    button.setAttribute('aria-expanded', String(key === name));
  }
  if (!was !== !name) bar.panel(!!name);   // the shell holds the toolbar still while one is open
}
more.addEventListener('click', () => setOpen(open === 'settings' ? null : 'settings'));
who.addEventListener('click', () => setOpen(open === 'chars' ? null : 'chars'));
for (const x of document.querySelectorAll('[data-close]')) x.addEventListener('click', () => setOpen(null));

// Characters: a card each; picking another one switches her (the panel
// closes, the camera is turned off first).
const avatar = id => `remlab://app/assets/avatar-${id}.png`;
let shownChars = '';
function showCharacters(list, current) {
  const key = JSON.stringify([list, current]);
  if (key === shownChars) return;
  shownChars = key;
  const now = list.find(c => c.id === current);
  if (now) {
    $('who-img').src = avatar(now.id);
    who.dataset.tip = `角色：${now.name}`;
    who.dataset.note = list.length > 1 ? '点开换成' + list.filter(c => c.id !== current).map(c => c.name).join('、') : '';
  }
  $('char-list').replaceChildren(...list.map(c => {
    const b = document.createElement('button');
    b.className = 'card'; b.dataset.id = c.id; b.setAttribute('aria-pressed', String(c.id === current));
    const img = document.createElement('img'); img.src = avatar(c.id); img.alt = '';
    const t = document.createElement('span'); t.className = 't';
    const name = document.createElement('b'); name.textContent = c.name;
    const note = document.createElement('span'); note.textContent = c.note || '';
    t.append(name, note);
    b.append(img, t);
    b.insertAdjacentHTML('beforeend', '<svg class="ok" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>');
    b.addEventListener('click', () => {
      if (c.id !== current) bar.set('character', c.id);
      setOpen(null);
    });
    return b;
  }));
}

// Size: the window follows the slider while it moves; the new size is saved
// on release.
const size = $('size'), sizeLabel = $('size-v'), ticks = $('ticks');
let sliding = false, sizeFrame = 0;
function showSize(h) {
  const lo = +size.min, hi = +size.max;
  size.style.setProperty('--fill', `${(h - lo) / (hi - lo) * 100}%`);
  const preset = prefs?.sizes.find(([, v]) => Math.abs(v - h) <= 4);
  sizeLabel.textContent = preset ? `${preset[0]} · 高 ${h}` : `高 ${h}`;
  for (const t of ticks.children) t.classList.toggle('on', Math.abs(+t.dataset.h - h) <= 4);
}
size.addEventListener('input', () => {
  sliding = true;
  showSize(+size.value);
  if (!sizeFrame) sizeFrame = requestAnimationFrame(() => { sizeFrame = 0; bar.set('size', +size.value); });
});
size.addEventListener('change', () => { sliding = false; bar.set('size-done', +size.value); });

// Frame rate.
const RATE_NOTES = {auto: '闲置时 30 帧，拖动、跟随时 60 帧', 60: '一直 60 帧，最顺，更耗电', 30: '一直 30 帧，最省电'};
const rate = $('rate'), rateNote = $('rate-note');
for (const [id, label] of [['auto', '自动'], ['60', '60 帧'], ['30', '30 帧']]) {
  const b = document.createElement('button');
  b.textContent = label; b.dataset.rate = id;
  b.addEventListener('click', () => bar.set('rate', id));
  rate.append(b);
}

$('wind').addEventListener('change', e => bar.set('wind', e.target.checked));
$('top').addEventListener('change', e => bar.set('top', e.target.checked));
$('login').addEventListener('change', e => bar.set('login', e.target.checked));
$('home').addEventListener('click', () => bar.set('home'));

function showPrefs(p) {
  prefs = p;
  if (!ticks.children.length || ticks.dataset.range !== `${p.min}-${p.max}`) {
    ticks.dataset.range = `${p.min}-${p.max}`;
    ticks.replaceChildren(...p.sizes.filter(([, h]) => h >= p.min && h <= p.max).map(([label, h]) => {
      const t = document.createElement('button');
      t.textContent = label; t.dataset.h = h;
      t.style.left = `${(h - p.min) / (p.max - p.min) * 100}%`;
      t.addEventListener('click', () => { size.value = h; showSize(h); bar.set('size-done', h); });
      return t;
    }));
  }
  size.min = p.min; size.max = p.max;
  if (!sliding) { size.value = p.height; showSize(p.height); }
  for (const b of rate.children) b.setAttribute('aria-pressed', String(b.dataset.rate === p.rate));
  rateNote.textContent = RATE_NOTES[p.rate] || '';
  $('wind').checked = !!p.wind;
  $('top').checked = p.top;
  $('login-row').hidden = p.login === null;
  $('login').checked = !!p.login;
}

// ---------------------------------------------------------------- state
const press = (id, on) => $(id).setAttribute('aria-pressed', String(!!on));

bar.onState(s => {
  const c = s.camera || {}, cam = $('camera'), status = $('status'), live = s.mode === 'live';
  document.body.classList.toggle('live', live && !s.switching);
  // The player's own status line: 校准中 / 跟随中 / 没看到脸 … (first part only).
  const text = (c.text || '').split('：')[0].replace(/\s+/g, ' ');
  const state = s.switching ? (live ? 'starting' : '') : c.starting ? 'starting' : c.running ?
    (/校准/.test(text) ? 'calibrating' : /没看到|请露出/.test(text) ? 'lost' : 'tracking') : live && c.error ? 'error' : '';
  if (state) cam.dataset.state = state; else delete cam.dataset.state;
  cam.disabled = !!s.switching && !live;
  status.textContent = s.switching ? (live ? '开启中' : '关闭中') : c.starting ? '开启中' :
    state === 'calibrating' ? '校准中' : state === 'lost' ? '没看到脸' : state === 'tracking' ? '跟随中' :
    state === 'error' ? '没开成' : live ? (c.available ? '未开启' : '载入中') : '摄像头';
  status.classList.toggle('warn', state === 'lost' || state === 'error');
  cam.dataset.tip = live ? (state === 'error' ? '重试开启摄像头' : '关闭摄像头') : '开启摄像头跟随';
  cam.dataset.note = live ? [c.error && !c.running ? c.error : c.text, c.detail].filter(Boolean).join(' · ') : '面部、身体、双手跟着你动，只在本机识别';
  $('calibrate').disabled = !c.running;
  $('wide').disabled = !!s.switching;
  press('wide', s.wide);
  press('lock', s.locked);
  $('lock').dataset.tip = s.locked ? '解锁' : '锁定';
  if (s.prefs) showPrefs(s.prefs);
  if (Array.isArray(s.characters)) showCharacters(s.characters, s.character);
  who.disabled = !!s.switching;
  if (tipFor && tip.classList.contains('on')) showTip(tipFor);
});
// The shell says when the toolbar appears (entrance animation) and on which
// side of the capsule the panel has room.
bar.onShow(on => {
  document.body.classList.remove('in');
  if (on) requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.add('in')));
  else { setOpen(null); hideTip(); setInside(false); }
});
bar.onSide(side => document.body.classList.toggle('left', side === 'left'));
bar.ready();
