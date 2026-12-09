{
const ITEMS = window.ITEMS, DW = window.DOLL.W, DH = window.DOLL.H;
const byId = Object.fromEntries(ITEMS.map(i => [i.id, i]));
const $ = id => document.getElementById(id);

const TONES = [
  ['Porcelain', '#fde7d8'], ['Ivory', '#f6d6bf'], ['Sand', '#ecc3a2'], ['Honey', '#dfaa80'],
  ['Golden', '#d0966a'], ['Caramel', '#ba7f55'], ['Amber', '#a46b43'], ['Cinnamon', '#8b5735'],
  ['Mocha', '#73452a'], ['Espresso', '#5b3520'], ['Cocoa', '#472918'], ['Ebony', '#361f12'],
];
const CATS = [
  {key: 'dresses', label: 'Dresses', subs: ['Tops', 'Bottoms']},
  {key: 'accessories', label: 'Accessories', subs: ['Glasses', 'Earrings', 'Necklaces', 'Bangles', 'Body jewellery', 'Hair flowers', 'Bags', 'Shoes', 'Fun']},
  {key: 'hair', label: 'Hair', subs: []},
  {key: 'skin', label: 'Skin', subs: []},
];
const THEMES = [
  {tag: 'temple', name: 'Temple visit', hint: 'Graceful, traditional, lots of silver'},
  {tag: 'festive', name: 'Sangeet night', hint: 'Dress up and shine'},
  {tag: 'college', name: 'College fest', hint: 'Smart, comfy, a little fun'},
  {tag: 'beach', name: 'Beach day', hint: 'Sun, shades and a cold drink'},
  {tag: 'garden', name: 'Garden party', hint: 'Florals and soft colours'},
  {tag: 'brunch', name: 'Sunday brunch', hint: 'Relaxed but put-together'},
  {tag: 'street', name: 'Street style', hint: 'Bold and effortless'},
  {tag: 'party', name: 'Party night', hint: 'Statement pieces only'},
];
const BASICS = ['top', 'bottom', 'hair', 'shoes'];
const CHALLENGE_SECS = 90;
const STORE = 'dressup.v1', BEST = 'dressup.best.v1';

const blankOff = () => ({dx: 0, dy: 0, ds: 1, dr: 0});
const DEFAULT = {skin: 3, hairFront: false, slots: {}};
for (const id of ['halter-red', 'skirt-cream', 'hair-09', 'jhumka-silver', 'bangles-navy', 'kolhapuri-tan', 'flower-05']) {
  const it = byId[id]; if (it) DEFAULT.slots[it.slot] = {id, off: [blankOff(), blankOff()]};
}
let state = JSON.parse(JSON.stringify(DEFAULT));
const ui = {cat: 'dresses', sub: 'Tops', sel: null, challenge: null};
const hist = [];
const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
};

/* ---------------------------------------------------------- state helpers */
function snapshotState() { return JSON.stringify(state); }
function commit() { hist.push(snapshotState()); if (hist.length > 80) hist.shift(); $('btnUndo').disabled = false; }
function persist() { store.set(STORE, state); }
function zOf(it) { return it.slot === 'hair' ? (state.hairFront ? 42 : 16) : it.z; }
function parts(it, entry) {
  const list = [{src: it.src, fit: it.fit, off: entry.off[0]}];
  if (it.pair) list.push({src: it.pair.src, fit: it.pair.fit, off: entry.off[1] || (entry.off[1] = blankOff()), mirror: true});
  return list;
}
function geom(p) {
  const f = p.fit, o = p.off;
  return {cx: f.cx + o.dx, cy: f.cy + o.dy, w: f.w * o.ds, rot: f.rot + (p.mirror ? -o.dr : o.dr)};
}
function valid(s) {
  if (!s || typeof s !== 'object' || !s.slots) return null;
  const out = {skin: Number.isInteger(s.skin) && s.skin >= 0 && s.skin < TONES.length ? s.skin : 3, hairFront: !!s.hairFront, slots: {}};
  for (const [slot, e] of Object.entries(s.slots)) {
    const it = e && byId[e.id];
    if (it && it.slot === slot) out.slots[slot] = {id: e.id, off: (e.off || []).slice(0, 2).map(o => ({...blankOff(), ...o}))};
    if (out.slots[slot] && !out.slots[slot].off.length) out.slots[slot].off = [blankOff(), blankOff()];
  }
  return out;
}

/* ---------------------------------------------------------- image + alpha cache */
const imgCache = {}, alphaCache = {};
function img(src) {
  if (!imgCache[src]) { const im = new Image(); im.src = `assets/${src}.webp`; im.decoding = 'async'; imgCache[src] = im; }
  return imgCache[src];
}
function alphaMap(src) {
  if (src in alphaCache) return alphaCache[src];
  const im = img(src);
  if (!im.complete || !im.naturalWidth) return undefined;
  try {
    const w = 96, h = Math.max(1, Math.round(96 * im.naturalHeight / im.naturalWidth));
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d', {willReadFrequently: true}); x.drawImage(im, 0, 0, w, h);
    const d = x.getImageData(0, 0, w, h).data, a = new Uint8Array(w * h);
    for (let i = 0; i < a.length; i++) a[i] = d[i * 4 + 3];
    alphaCache[src] = {w, h, a};
  } catch (e) { alphaCache[src] = null; } // file:// taint: fall back to box hits
  return alphaCache[src];
}

/* ---------------------------------------------------------- skin recolour */
const skinCv = $('skinCv'), skinCtx = skinCv.getContext('2d');
let skinRatio = null;
function paintSkin() {
  if (!skinRatio) return;
  const [r, g, b] = TONES[state.skin][1].match(/\w\w/g).map(h => parseInt(h, 16));
  const out = skinCtx.createImageData(DW, DH), o = out.data, s = skinRatio;
  for (let i = 0; i < s.length; i += 4) {
    const a = s[i + 3];
    if (!a) continue;
    o[i] = s[i] * r / 200; o[i + 1] = s[i + 1] * g / 200; o[i + 2] = s[i + 2] * b / 200; o[i + 3] = a;
  }
  skinCtx.putImageData(out, 0, 0);
}
{
  const im = new Image();
  im.onload = () => {
    const c = document.createElement('canvas'); c.width = DW; c.height = DH;
    const x = c.getContext('2d', {willReadFrequently: true}); x.drawImage(im, 0, 0);
    try { skinRatio = x.getImageData(0, 0, DW, DH).data; paintSkin(); } catch (e) { skinRatio = null; }
  };
  im.src = window.SKIN_URI || 'assets/skin.png';
}

/* ---------------------------------------------------------- stage render */
const layersEl = $('layers');
function renderStage() {
  const frag = document.createDocumentFragment();
  const entries = Object.entries(state.slots).map(([slot, e]) => [slot, e, byId[e.id]]).sort((a, b) => zOf(a[2]) - zOf(b[2]));
  for (const [slot, e, it] of entries) {
    parts(it, e).forEach((p, k) => {
      const g = geom(p), d = document.createElement('div');
      d.className = 'layer' + (ui.sel === slot ? ' sel' : '');
      d.dataset.slot = slot; d.dataset.part = k;
      placeEl(d, g); d.style.zIndex = zOf(it);
      const im = document.createElement('img'); im.src = img(p.src).src; im.alt = ''; im.draggable = false;
      im.onload = () => alphaMap(p.src);
      d.append(im); frag.append(d);
    });
  }
  layersEl.replaceChildren(frag);
}
function placeEl(d, g) {
  d.style.left = (g.cx / DW * 100) + '%';
  d.style.top = (g.cy / DH * 100) + '%';
  d.style.width = (g.w / DW * 100) + '%';
  d.style.transform = `translate(-50%,-50%) rotate(${g.rot}deg)`;
}
function renderTools() {
  const e = ui.sel && state.slots[ui.sel];
  $('tools').hidden = !e;
  $('hint').hidden = !!e || !!ui.challenge;
  if (e) $('tName').textContent = byId[e.id].name;
  $('btnHair').textContent = state.hairFront ? 'Hair: in front' : 'Hair: behind';
  $('btnHair').setAttribute('aria-pressed', String(state.hairFront));
  $('btnUndo').disabled = !hist.length;
}

/* ---------------------------------------------------------- wardrobe render */
function renderTabs() {
  $('tabs').innerHTML = CATS.map(c => `<button class="tab" role="tab" data-cat="${c.key}" aria-selected="${ui.cat === c.key}">${c.label}</button>`).join('');
  const cat = CATS.find(c => c.key === ui.cat);
  $('chips').innerHTML = cat.subs.map(s => {
    const n = ITEMS.filter(i => i.cat === cat.key && i.sub === s).length;
    return n ? `<button class="chip" data-sub="${s}" aria-pressed="${ui.sub === s}">${s}</button>` : '';
  }).join('');
}
function renderGrid() {
  const grid = $('grid');
  if (ui.cat === 'skin') {
    grid.className = 'grid skins';
    grid.innerHTML = TONES.map(([n, c], k) => `<button class="sw" data-skin="${k}" aria-pressed="${state.skin === k}"><i style="background:${c}"></i><span>${n}</span></button>`).join('')
      + `<p class="note">Twelve tones from very light to very deep. Blush, lips and shading follow the tone.</p>`;
    return;
  }
  grid.className = 'grid';
  const list = ITEMS.filter(i => i.cat === ui.cat && (ui.cat === 'hair' || i.sub === ui.sub));
  grid.innerHTML = list.map(i => {
    const on = state.slots[i.slot]?.id === i.id;
    const pics = i.pair && i.slot === 'earrings'
      ? `<div class="thumb pair"><img src="assets/${i.src}.webp" alt=""><img src="assets/${i.pair.src}.webp" alt=""></div>`
      : `<div class="thumb"><img src="assets/${i.src}.webp" alt="" loading="lazy"></div>`;
    return `<button class="tile" data-id="${i.id}" aria-pressed="${on}">${pics}<span>${i.name}</span></button>`;
  }).join('');
}
function render() { renderStage(); renderTools(); renderTabs(); renderGrid(); persist(); }

/* ---------------------------------------------------------- actions */
function equip(id) {
  const it = byId[id]; commit();
  if (state.slots[it.slot]?.id === id) { delete state.slots[it.slot]; if (ui.sel === it.slot) ui.sel = null; }
  else { state.slots[it.slot] = {id, off: [blankOff(), blankOff()]}; ui.sel = it.slot; }
  render();
}
function adjust(fn) {
  const e = ui.sel && state.slots[ui.sel]; if (!e) return;
  commit(); e.off.forEach(fn); render();
}
function surprise() {
  commit();
  const pick = arr => arr[Math.floor(Math.random() * arr.length)];
  const slots = {};
  const put = it => { slots[it.slot] = {id: it.id, off: [blankOff(), blankOff()]}; };
  for (const s of BASICS) put(pick(ITEMS.filter(i => i.slot === s)));
  const extras = ['glasses', 'earrings', 'necklace', 'choker', 'bangles', 'hairacc', 'bag', 'waist', 'nose', 'prop'].sort(() => Math.random() - .5);
  for (const s of extras.slice(0, 3 + Math.floor(Math.random() * 3))) put(pick(ITEMS.filter(i => i.slot === s)));
  state.slots = slots; ui.sel = null; render();
}

/* ---------------------------------------------------------- pointer: pick + drag */
const dollEl = $('doll'), stageEl = $('stage');
function toDoll(ev) {
  const r = dollEl.getBoundingClientRect();
  return {x: (ev.clientX - r.left) / r.width * DW, y: (ev.clientY - r.top) / r.height * DH, k: DW / r.width};
}
function hitTest(pt) {
  const cand = [];
  for (const [slot, e] of Object.entries(state.slots)) {
    const it = byId[e.id];
    parts(it, e).forEach((p, k) => cand.push({slot, k, p, z: zOf(it)}));
  }
  cand.sort((a, b) => b.z - a.z);
  for (const c of cand) {
    const g = geom(c.p), im = img(c.p.src);
    if (!im.naturalWidth) continue;
    const h = g.w * im.naturalHeight / im.naturalWidth, t = -g.rot * Math.PI / 180;
    const dx = pt.x - g.cx, dy = pt.y - g.cy;
    const lx = dx * Math.cos(t) - dy * Math.sin(t) + g.w / 2, ly = dx * Math.sin(t) + dy * Math.cos(t) + h / 2;
    if (lx < 0 || ly < 0 || lx >= g.w || ly >= h) continue;
    const am = alphaMap(c.p.src);
    if (am) {
      const ax = Math.floor(lx / g.w * am.w), ay = Math.floor(ly / h * am.h);
      let hit = false; // small tolerance so thin chains and frames are still grabbable
      for (let oy = -1; oy <= 1 && !hit; oy++) for (let ox = -1; ox <= 1 && !hit; ox++) {
        const xx = ax + ox, yy = ay + oy;
        if (xx >= 0 && yy >= 0 && xx < am.w && yy < am.h && am.a[yy * am.w + xx] > 40) hit = true;
      }
      if (!hit) continue;
    }
    return c;
  }
  return null;
}
let drag = null;
stageEl.addEventListener('pointerdown', ev => {
  if (ev.target.closest('.tools,.banner')) return;
  if (!ev.target.closest('.doll')) { if (ui.sel) { ui.sel = null; renderStage(); renderTools(); } return; }
  const pt = toDoll(ev), hit = hitTest(pt);
  if (!hit) { ui.sel = null; renderStage(); renderTools(); return; }
  ui.sel = hit.slot;
  drag = {hit, start: pt, before: snapshotState(), moved: false, off: hit.p.off, ox: hit.p.off.dx, oy: hit.p.off.dy};
  try { stageEl.setPointerCapture(ev.pointerId); } catch (e) {}
  stageEl.classList.add('dragging');
  renderStage(); renderTools();
});
stageEl.addEventListener('pointermove', ev => {
  if (!drag) return;
  const pt = toDoll(ev);
  drag.off.dx = drag.ox + (pt.x - drag.start.x);
  drag.off.dy = drag.oy + (pt.y - drag.start.y);
  drag.moved = true;
  const el = layersEl.querySelector(`.layer[data-slot="${drag.hit.slot}"][data-part="${drag.hit.k}"]`);
  if (el) placeEl(el, geom(drag.hit.p));
});
const endDrag = () => {
  if (!drag) return;
  if (drag.moved) { hist.push(drag.before); persist(); renderTools(); }
  drag = null; stageEl.classList.remove('dragging');
};
stageEl.addEventListener('pointerup', endDrag);
stageEl.addEventListener('pointercancel', endDrag);
stageEl.addEventListener('wheel', ev => {
  if (!ui.sel || !ev.target.closest('.doll')) return;
  ev.preventDefault();
  const f = ev.deltaY < 0 ? 1.04 : 1 / 1.04;
  const e = state.slots[ui.sel]; e.off.forEach(o => { o.ds = Math.min(3, Math.max(.3, o.ds * f)); });
  renderStage(); persist();
}, {passive: false});
document.addEventListener('keydown', ev => {
  if (!ui.sel || ev.target.closest('input,textarea') || !$('modal').hidden) return;
  const step = ev.shiftKey ? 10 : 2;
  const map = {ArrowLeft: o => { o.dx -= step; }, ArrowRight: o => { o.dx += step; }, ArrowUp: o => { o.dy -= step; }, ArrowDown: o => { o.dy += step; },
    '+': o => { o.ds *= 1.05; }, '=': o => { o.ds *= 1.05; }, '-': o => { o.ds /= 1.05; }};
  if (map[ev.key]) { ev.preventDefault(); adjust(map[ev.key]); }
  else if (ev.key === 'Delete' || ev.key === 'Backspace') { ev.preventDefault(); equip(state.slots[ui.sel].id); }
  else if (ev.key === 'Escape') { ui.sel = null; render(); }
});

/* ---------------------------------------------------------- wardrobe + toolbar events */
$('tabs').addEventListener('click', ev => {
  const b = ev.target.closest('[data-cat]'); if (!b) return;
  ui.cat = b.dataset.cat; ui.sub = (CATS.find(c => c.key === ui.cat).subs[0]) || ''; renderTabs(); renderGrid();
  $('grid').scrollTop = 0;
});
$('chips').addEventListener('click', ev => {
  const b = ev.target.closest('[data-sub]'); if (!b) return;
  ui.sub = b.dataset.sub; renderTabs(); renderGrid(); $('grid').scrollTop = 0;
});
$('grid').addEventListener('click', ev => {
  const t = ev.target.closest('[data-id]'); if (t) return equip(t.dataset.id);
  const s = ev.target.closest('[data-skin]');
  if (s) { commit(); state.skin = +s.dataset.skin; paintSkin(); renderGrid(); renderTools(); persist(); }
});
$('tSmaller').onclick = () => adjust(o => { o.ds = Math.max(.3, o.ds / 1.08); });
$('tBigger').onclick = () => adjust(o => { o.ds = Math.min(3, o.ds * 1.08); });
$('tRotL').onclick = () => adjust(o => { o.dr -= 6; });
$('tRotR').onclick = () => adjust(o => { o.dr += 6; });
$('tFit').onclick = () => adjust(o => Object.assign(o, blankOff()));
$('tRemove').onclick = () => { const e = state.slots[ui.sel]; if (e) equip(e.id); };
$('btnSurprise').onclick = surprise;
$('btnHair').onclick = () => { commit(); state.hairFront = !state.hairFront; render(); };
$('btnUndo').onclick = () => {
  const prev = hist.pop(); if (!prev) return;
  state = JSON.parse(prev); if (ui.sel && !state.slots[ui.sel]) ui.sel = null; paintSkin(); render();
};
$('btnReset').onclick = () => { commit(); state.slots = {}; ui.sel = null; render(); };

/* ---------------------------------------------------------- modal */
function openModal(title, bodyHTML, buttons) {
  $('mTitle').textContent = title;
  $('mBody').innerHTML = bodyHTML;
  $('mBtns').replaceChildren(...buttons.map(([label, fn, hot]) => {
    const b = document.createElement('button'); b.className = 'btn' + (hot ? ' hot' : ''); b.textContent = label;
    b.onclick = () => { closeModal(); fn && fn(); }; return b;
  }));
  $('modal').hidden = false;
  $('mBtns').lastElementChild?.focus();
}
function closeModal() { $('modal').hidden = true; }
$('modal').addEventListener('click', ev => { if (ev.target === $('modal')) closeModal(); });
document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && !$('modal').hidden) closeModal(); });

/* ---------------------------------------------------------- snapshot */
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
async function snapshot() {
  const S = 1, c = document.createElement('canvas'); c.width = DW * S + 160; c.height = DH * S + 120;
  const x = c.getContext('2d');
  const g = x.createLinearGradient(0, 0, c.width * .3, c.height);
  g.addColorStop(0, '#ff6cb8'); g.addColorStop(.55, '#e0247f'); g.addColorStop(1, '#c4176c');
  x.fillStyle = g; x.fillRect(0, 0, c.width, c.height);
  const rg = x.createRadialGradient(c.width / 2, c.height * .36, 10, c.width / 2, c.height * .36, c.width * .6);
  rg.addColorStop(0, 'rgba(255,224,239,.9)'); rg.addColorStop(1, 'rgba(255,224,239,0)');
  x.fillStyle = rg; x.fillRect(0, 0, c.width, c.height);
  x.translate(80, 60);
  const base = $('dollImg'); if (!base.complete) await base.decode().catch(() => {});
  const items = Object.values(state.slots).map(e => [e, byId[e.id]]).sort((a, b) => zOf(a[1]) - zOf(b[1]));
  const draw = p => {
    const gg = geom(p), im = img(p.src), h = gg.w * im.naturalHeight / im.naturalWidth;
    x.save(); x.translate(gg.cx, gg.cy); x.rotate(gg.rot * Math.PI / 180); x.drawImage(im, -gg.w / 2, -h / 2, gg.w, h); x.restore();
  };
  const under = items.filter(([, it]) => zOf(it) < 0);
  under.forEach(([e, it]) => parts(it, e).forEach(draw));
  x.drawImage(base, 0, 0, DW, DH); x.drawImage(skinCv, 0, 0, DW, DH);
  for (const [e, it] of items) { for (const p of parts(it, e)) { const im = img(p.src); if (!im.complete) await im.decode().catch(() => {}); draw(p); } }
  let url;
  try { url = c.toDataURL('image/png'); } catch (e) { url = null; }
  openModal('Snapshot', url
    ? `<img class="snap" src="${url}" alt="Your styled doll"><p>Right-click or long-press the picture to save it.</p>`
    : `<p>Snapshots need the app to be opened from a web address. Run <code>python -m http.server</code> in the app folder and open <code>localhost:8000</code>.</p>`,
    [['Close', null, true]]);
}
$('btnSnap').onclick = snapshot;

/* ---------------------------------------------------------- style challenge */
function bestScores() { return store.get(BEST) || {}; }
function chooseTheme() {
  const best = bestScores();
  openModal('Style challenge', `<p>Pick a theme. You have ${CHALLENGE_SECS} seconds to dress the doll for it. Pieces that suit the theme score most, and a full look (top, bottom, hair, shoes) earns a bonus.</p>
    <div class="themes">${THEMES.map(t => `<button data-theme="${t.tag}">${esc(t.name)}<small>${best[t.tag] ? 'Best ' + best[t.tag] : esc(t.hint)}</small></button>`).join('')}
    <button data-theme="random">Random theme<small>Feeling lucky</small></button></div>`, [['Cancel', null]]);
  $('mBody').querySelectorAll('[data-theme]').forEach(b => b.onclick = () => {
    closeModal();
    const t = b.dataset.theme === 'random' ? THEMES[Math.floor(Math.random() * THEMES.length)] : THEMES.find(x => x.tag === b.dataset.theme);
    startChallenge(t);
  });
}
function startChallenge(theme) {
  commit(); state.slots = {}; ui.sel = null; render();
  ui.challenge = {theme, ends: Date.now() + CHALLENGE_SECS * 1000};
  $('bTheme').textContent = theme.name; $('bHint').textContent = theme.hint;
  $('banner').hidden = false; $('hint').hidden = true;
  clearInterval(ui.timer); ui.timer = setInterval(tick, 250); tick();
}
function tick() {
  const c = ui.challenge; if (!c) return;
  const left = Math.max(0, Math.ceil((c.ends - Date.now()) / 1000));
  $('bClock').textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
  $('bClock').classList.toggle('low', left <= 10);
  if (left === 0) judge();
}
function stopChallenge() { clearInterval(ui.timer); ui.challenge = null; $('banner').hidden = true; renderTools(); }
function judge() {
  const c = ui.challenge; if (!c) return;
  const left = Math.max(0, Math.ceil((c.ends - Date.now()) / 1000));
  stopChallenge();
  const tag = c.theme.tag, rows = [];
  let score = 0, max = 0;
  const slotsAll = [...new Set(ITEMS.map(i => i.slot))];
  for (const slot of slotsAll) if (ITEMS.some(i => i.slot === slot && i.tags.includes(tag))) max += 10;
  max += BASICS.length * 5;
  for (const e of Object.values(state.slots)) {
    const it = byId[e.id], fit = it.tags.includes(tag), pts = fit ? 10 : 1;
    score += pts; rows.push([it.name + (fit ? '' : ' (off-theme)'), pts]);
  }
  const basics = BASICS.filter(s => state.slots[s]).length;
  if (basics) { score += basics * 5; rows.push([`Complete look (${basics} of ${BASICS.length} basics)`, basics * 5]); }
  const speed = Object.keys(state.slots).length >= 3 ? Math.floor(left / 6) : 0;
  if (speed) { score += speed; rows.push(['Time bonus', speed]); }
  const ratio = (score - speed) / max;
  const stars = ratio >= .7 ? 3 : ratio >= .45 ? 2 : ratio > 0 ? 1 : 0;
  const best = bestScores(), prev = best[tag] || 0, isBest = score > prev;
  if (isBest) { best[tag] = score; store.set(BEST, best); }
  const msg = ['Nothing on yet. Try again!', 'A good start.', 'Looking great!', 'Showstopper!'][stars];
  openModal(c.theme.name, `<div class="stars">${[1, 2, 3].map(n => `<span class="${n <= stars ? '' : 'off'}">★</span>`).join('')}</div>
    <div class="score">${score}</div><p><strong>${msg}</strong> ${isBest && score ? 'New best for this theme.' : prev ? 'Best: ' + prev + '.' : ''}</p>
    <ul class="rows">${rows.map(([n, p]) => `<li><span>${esc(n)}</span><b>+${p}</b></li>`).join('') || '<li><span>No items worn</span><b>0</b></li>'}</ul>`,
    [['Keep styling', null], ['Play again', chooseTheme, true]]);
  if (stars === 3) confetti();
}
function confetti() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const box = $('confetti'), cols = ['#e0247f', '#ffb627', '#2b2c7c', '#ff6cb8', '#ffffff', '#4fc3f7'];
  box.innerHTML = Array.from({length: 60}, (_, i) =>
    `<i style="left:${Math.random() * 100}%;background:${cols[i % cols.length]};animation-delay:${Math.random() * .6}s;animation-duration:${1.8 + Math.random() * 1.4}s"></i>`).join('');
  setTimeout(() => { box.innerHTML = ''; }, 3600);
}
$('btnChallenge').onclick = chooseTheme;
$('bDone').onclick = judge;
$('bQuit').onclick = stopChallenge;

/* ---------------------------------------------------------- boot */
function start(data) {
  const saved = valid(data) || valid(store.get(STORE));
  if (saved) state = saved;
  ITEMS.forEach(i => { img(i.src); if (i.pair) img(i.pair.src); });
  paintSkin(); render();
}
window.claude?.hot?.snapshot?.(() => state);
if (window.claude?.hot?.ready) window.claude.hot.ready(start); else start(window.claude?.hot?.data ?? null);
}
