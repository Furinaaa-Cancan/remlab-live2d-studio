'use strict';
// Floating toolbar: buttons send an action or open a native menu beside the
// capsule; the shell sends back the character's state.
const $ = id => document.getElementById(id);
const cap = $('cap'), tip = $('tip');

for (const b of document.querySelectorAll('[data-action]')) b.addEventListener('click', () => bar.action(b.dataset.action));
for (const b of document.querySelectorAll('[data-menu]')) b.addEventListener('click', () => {
  const r = cap.getBoundingClientRect(), t = b.getBoundingClientRect();
  hideTip();
  bar.menu(b.dataset.menu, r.right + 6, t.top);
});

// Only the capsule takes the mouse; the rest of the window lets clicks through.
let inside = false;
const setInside = on => { if (on !== inside) bar.interactive(inside = on); };
addEventListener('mousemove', e => setInside(!!e.target.closest?.('.cap')));
document.documentElement.addEventListener('mouseleave', () => { setInside(false); hideTip(); });

// Names pop out to the left after a short hover.
let tipFor = null, tipTimer = 0;
function showTip(b) {
  const name = b.dataset.tip, note = b.dataset.note || '';
  if (!name) return hideTip();
  tip.querySelector('b').textContent = name;
  tip.querySelector('span').textContent = note;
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
  press('voice', s.voice);
  $('voice').disabled = !s.voiceLines || !!s.switching;
  $('voice').dataset.tip = s.voice ? '停止语音' : '听一句语音';
  press('lock', s.locked);
  $('lock').dataset.tip = s.locked ? '解锁' : '锁定';
  if (tipFor && tip.classList.contains('on')) showTip(tipFor);
});
// The shell says when the toolbar appears, for the entrance animation.
bar.onShow(on => {
  document.body.classList.remove('in');
  if (on) requestAnimationFrame(() => requestAnimationFrame(() => document.body.classList.add('in')));
  else { hideTip(); setInside(false); }
});
bar.ready();
