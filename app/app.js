{
const ITEMS = window.ITEMS, DW = window.DOLL.W, DH = window.DOLL.H;
const byId = Object.fromEntries(ITEMS.map(i => [i.id, i]));
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));

/* scene: assets/scene.webp is 736x1308; the doll stands on the podium */
const SW = 736, SH = 1308;
const BOX = {x: 144, y: 275, w: 454.1};
const K = BOX.w / DW;

const TONES = [
  ['Porcelain', '#fde7d8'], ['Ivory', '#f6d6bf'], ['Sand', '#ecc3a2'], ['Honey', '#dfaa80'],
  ['Golden', '#d0966a'], ['Caramel', '#ba7f55'], ['Amber', '#a46b43'], ['Cinnamon', '#8b5735'],
  ['Mocha', '#73452a'], ['Espresso', '#5b3520'], ['Cocoa', '#472918'], ['Ebony', '#361f12'],
];
const TABS = [
  {key: 'tops', label: 'TOPS', cat: 'dresses', subs: ['Tops']},
  {key: 'bottoms', label: 'BOTTOMS', cat: 'dresses', subs: ['Bottoms']},
  {key: 'acc', label: 'ACCESSORIES', cat: 'accessories', subs: ['Glasses', 'Earrings', 'Necklaces', 'Bangles', 'Body jewellery', 'Hair flowers', 'Bags', 'Shoes', 'Fun']},
  {key: 'hair', label: 'HAIR', cat: 'hair', subs: []},
  {key: 'skin', label: 'SKIN', subs: []},
  {key: 'sets', label: 'SETS', subs: []},
];
const THEMES = [
  {tag: 'temple', name: 'Temple visit', short: 'Temple', hint: 'Graceful, traditional, lots of silver'},
  {tag: 'festive', name: 'Sangeet night', short: 'Festive', hint: 'Dress up and shine'},
  {tag: 'college', name: 'College fest', short: 'College', hint: 'Smart, comfy, a little fun'},
  {tag: 'beach', name: 'Beach day', short: 'Beach', hint: 'Sun, shades and a cold drink'},
  {tag: 'garden', name: 'Garden party', short: 'Garden', hint: 'Florals and soft colours'},
  {tag: 'brunch', name: 'Sunday brunch', short: 'Brunch', hint: 'Relaxed but put-together'},
  {tag: 'street', name: 'Street style', short: 'Street', hint: 'Bold and effortless'},
  {tag: 'party', name: 'Party night', short: 'Party', hint: 'Statement pieces only'},
];
const BASICS = ['top', 'bottom', 'hair', 'shoes'];
const ACC_SLOTS = ['glasses', 'earrings', 'necklace', 'choker', 'bangles', 'hairacc', 'bag', 'waist', 'nose', 'prop'];
const CARD_ORDER = ['top', 'bottom', 'glasses', 'necklace', 'choker', 'earrings', 'shoes', 'bag', 'hairacc', 'bangles', 'waist', 'nose', 'prop', 'hair'];
const ANCHOR = {bangles: [588, 628], top: [400, 420], bottom: [378, 860], hair: [430, 70], necklace: [400, 336], choker: [400, 318]};
const CHALLENGE_SECS = 90;
const STORE = 'dressup.v1', BEST = 'dressup.best.v1', SETS = 'dressup.sets.v1', PROFILE = 'dressup.profile.v1';
const PRESETS = [
  {name: 'Temple morning', tag: 'temple', base: ['kurti-indigo', 'skirt-cream', 'hair-08', 'kolhapuri-drawn'], skin: 4},
  {name: 'Sangeet night', tag: 'festive', base: ['halter-red', 'skirt-cream', 'hair-09', 'jutti-maroon'], skin: 7},
  {name: 'Beach day', tag: 'beach', base: ['halter-blue', 'jeans-wide', 'hair-04', 'chappal-tan', 'cola-bottle'], skin: 9},
  {name: 'College fest', tag: 'college', base: ['kurti-indigo', 'jeans-wide', 'hair-02', 'sneaker-white'], skin: 2},
  {name: 'Garden party', tag: 'garden', base: ['halter-blue', 'skirt-cream', 'hair-14', 'flats-blush'], skin: 5},
  {name: 'Street style', tag: 'street', base: ['halter-red', 'jeans-wide', 'hair-05', 'sandal-gold'], skin: 11},
];

const blankOff = () => ({dx: 0, dy: 0, ds: 1, dr: 0});
const store = {
  get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
};
function presetState(p) {
  const st = {skin: p.skin, hairFront: false, slots: {}};
  const put = id => { const it = byId[id]; if (it) st.slots[it.slot] = {id, off: [blankOff(), blankOff()]}; };
  p.base.forEach(put);
  for (const slot of ACC_SLOTS) {
    if ((slot === 'choker' && st.slots.necklace) || st.slots[slot]) continue;
    const it = ITEMS.find(i => i.slot === slot && i.tags.includes(p.tag));
    if (it) put(it.id);
  }
  return st;
}
const DEFAULT = presetState(PRESETS[1]);
DEFAULT.skin = 3;
let state = JSON.parse(JSON.stringify(DEFAULT));
const ui = {tab: 'tops', sub: 'Tops', sel: null, challenge: null, cardLayout: []};
const hist = [], fut = [];
let sets = store.get(SETS);
if (!Array.isArray(sets)) sets = [];

/* ---------------------------------------------------------- pixel icons */
const PX = {
  heart: {c: {X: '#e98a86', o: '#c4615d'}, r: ['.oo.oo.', 'oXXoXXo', 'oXXXXXo', '.oXXXo.', '..oXo..', '...o...']},
  star: {c: {X: '#f2c94c', o: '#b8901f'}, r: ['...o...', '..oXo..', 'ooXXXoo', '.oXXXo.', '.oXoXo.', 'oo...oo']},
  spark: {c: {X: '#8fb28a'}, r: ['..X..', '..X..', 'XXXXX', '..X..', '..X..']},
  leaf: {c: {X: '#2f6b3a', o: '#8fb28a'}, r: ['....XX', '..XXXX', '.XXoXX', 'XXoXX.', 'XoXX..', 'o.....']},
};
const pxURL = {};
for (const [k, {c, r}] of Object.entries(PX)) {
  const w = r[0].length, h = r.length;
  let rects = '';
  r.forEach((row, y) => [...row].forEach((ch, x) => { if (c[ch]) rects += `<rect x="${x}" y="${y}" width="1.02" height="1.02" fill="${c[ch]}"/>`; }));
  pxURL[k] = `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" shape-rendering="crispEdges">${rects}</svg>`)}")`;
}
const pxIcons = root => root.querySelectorAll('.pxi[data-px]').forEach(el => { el.style.backgroundImage = pxURL[el.dataset.px]; });
pxIcons(document);

/* ---------------------------------------------------------- state helpers */
function snapshotState() { return JSON.stringify(state); }
function commit() { hist.push(snapshotState()); if (hist.length > 80) hist.shift(); fut.length = 0; }
function persist() { store.set(STORE, state); }
function zOf(it, st = state) { return it.slot === 'hair' ? (st.hairFront ? 42 : 16) : it.z; }
/* drawable parts of a worn item. role: main (selectable), back (selectable, drawn behind the body),
   under (the far half of a bangle, behind the body, follows the item) */
function parts(it, entry, st = state) {
  const off = entry.off[0];
  if (it.slot === 'hair' && it.front && !st.hairFront) {
    return [{src: it.back || it.src, fit: it.fit, off, z: -10, k: 0, role: 'back'}, {src: it.front, fit: it.fit, off, z: 16, k: 0, role: 'main'}];
  }
  const list = [{src: it.src, fit: it.fit, off, z: zOf(it, st), k: 0, role: 'main'}];
  if (it.under) list.push({src: it.under, fit: it.fit, off, z: -5, k: 0, role: 'under'});
  if (it.pair) list.push({src: it.pair.src, fit: it.pair.fit, off: entry.off[1] || (entry.off[1] = blankOff()), mirror: true, z: zOf(it, st), k: 1, role: 'main'});
  return list;
}
function geom(p) {
  const f = p.fit, o = p.off;
  return {cx: f.cx + o.dx, cy: f.cy + o.dy, w: f.w * o.ds, rot: f.rot + (p.mirror ? -o.dr : o.dr)};
}
const FULL = {cx: DW / 2, cy: DH / 2, w: DW, rot: 0};
/* every drawable layer above the body + skin, in paint order */
function layersFor(st) {
  const out = [];
  if (!st.slots.bottom) out.push({src: 'under_bottom', g: FULL, z: 2, under: true});
  if (!st.slots.top) out.push({src: 'under_top', g: FULL, z: 3, under: true});
  for (const [slot, e] of Object.entries(st.slots)) {
    const it = byId[e.id];
    parts(it, e, st).forEach(p => out.push({src: p.src, g: geom(p), z: p.z, slot, k: p.k, role: p.role, p}));
  }
  return out.sort((a, b) => a.z - b.z);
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
const ready = im => (im.complete && im.naturalWidth) ? Promise.resolve() : im.decode().catch(() => {});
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
  } catch (e) { alphaCache[src] = null; }
  return alphaCache[src];
}

/* ---------------------------------------------------------- skin recolour */
const skinCv = $('skinCv'), skinCtx = skinCv.getContext('2d');
let skinRatio = null, skinReady;
const skinTone = {};
function skinFor(tone) {
  if (!skinRatio) return null;
  if (skinTone[tone]) return skinTone[tone];
  const [r, g, b] = TONES[tone][1].match(/\w\w/g).map(h => parseInt(h, 16));
  const c = document.createElement('canvas'); c.width = DW; c.height = DH;
  const x = c.getContext('2d'), out = x.createImageData(DW, DH), o = out.data, s = skinRatio;
  for (let i = 0; i < s.length; i += 4) {
    const a = s[i + 3]; if (!a) continue;
    o[i] = s[i] * r / 200; o[i + 1] = s[i + 1] * g / 200; o[i + 2] = s[i + 2] * b / 200; o[i + 3] = a;
  }
  x.putImageData(out, 0, 0);
  return (skinTone[tone] = c);
}
function paintSkin() {
  const c = skinFor(state.skin); if (!c) return;
  skinCtx.clearRect(0, 0, DW, DH); skinCtx.drawImage(c, 0, 0);
}
skinReady = new Promise(res => {
  const im = new Image();
  im.onload = () => {
    const c = document.createElement('canvas'); c.width = DW; c.height = DH;
    const x = c.getContext('2d', {willReadFrequently: true}); x.drawImage(im, 0, 0);
    try { skinRatio = x.getImageData(0, 0, DW, DH).data; } catch (e) { skinRatio = null; }
    paintSkin(); res();
  };
  im.onerror = () => res();
  im.src = window.SKIN_URI || 'assets/skin.png';
});

/* draw the dressed doll (doll px) into ctx with transform already applied */
async function drawDoll(x, st) {
  const base = img('doll'); await ready(base);
  await skinReady;
  const list = layersFor(st);
  await Promise.all(list.map(L => ready(img(L.src))));
  const put = L => {
    const im = img(L.src); if (!im.naturalWidth) return;
    const g = L.g, h = g.w * im.naturalHeight / im.naturalWidth;
    x.save(); x.translate(g.cx, g.cy); x.rotate(g.rot * Math.PI / 180); x.drawImage(im, -g.w / 2, -h / 2, g.w, h); x.restore();
  };
  list.filter(L => L.z < 0).forEach(put);
  x.drawImage(base, 0, 0, DW, DH);
  const sk = skinFor(st.skin); if (sk) x.drawImage(sk, 0, 0, DW, DH);
  list.filter(L => L.z >= 0).forEach(put);
}

/* ---------------------------------------------------------- stage render */
const layersEl = $('layers'), stageEl = $('stage'), dollEl = $('doll');
function placeEl(d, g) {
  d.style.left = (g.cx / DW * 100) + '%';
  d.style.top = (g.cy / DH * 100) + '%';
  d.style.width = (g.w / DW * 100) + '%';
  d.style.transform = `translate(-50%,-50%) rotate(${g.rot}deg)`;
}
function renderStage() {
  const frag = document.createDocumentFragment();
  for (const L of layersFor(state)) {
    const d = document.createElement('div');
    d.className = 'layer' + (!L.under && ui.sel === L.slot ? ' sel' : '');
    if (!L.under) { d.dataset.slot = L.slot; d.dataset.part = L.k; d.dataset.role = L.role; }
    placeEl(d, L.g); d.style.zIndex = L.z;
    const im = document.createElement('img'); im.src = img(L.src).src; im.alt = ''; im.draggable = false;
    if (!L.under) im.onload = () => alphaMap(L.src);
    d.append(im); frag.append(d);
  }
  layersEl.replaceChildren(frag);
}
function anchorOf(slot) {
  const e = state.slots[slot], it = byId[e.id], o = e.off[0];
  const [ax, ay] = ANCHOR[slot] || [it.fit.cx, it.fit.cy];
  return [BOX.x + (ax + o.dx) * K, BOX.y + (ay + o.dy) * K];
}
const CW = 150, CH = 174, COLX = [16, SW - 16 - CW], ROWY = [150, 400, 650];
function renderCards() {
  const worn = CARD_ORDER.filter(s => state.slots[s]).slice(0, 6);
  const side = [[], []];
  for (const s of worn) side[anchorOf(s)[0] < SW / 2 ? 0 : 1].push(s);
  while (side[0].length > 3) side[1].push(side[0].pop());
  while (side[1].length > 3) side[0].push(side[1].pop());
  const layout = [];
  side.forEach((list, k) => {
    list.sort((a, b) => anchorOf(a)[1] - anchorOf(b)[1]);
    list.forEach((slot, j) => layout.push({slot, x: COLX[k], y: ROWY[j], side: k}));
  });
  ui.cardLayout = layout;
  $('cards').innerHTML = layout.map(c => {
    const it = byId[state.slots[c.slot].id];
    return `<div class="icard${ui.sel === c.slot ? ' on' : ''}" data-card="${c.slot}" role="button" tabindex="0" aria-label="Select ${esc(it.name)}"
      style="left:${c.x / SW * 100}%;top:${c.y / SH * 100}%">
      <div class="cbar"><span>${esc(it.sub === 'Hair' ? 'Hair' : it.name)}</span><button class="x" data-off="${c.slot}" aria-label="Take off ${esc(it.name)}">✕</button></div>
      <div class="cimg"><img src="assets/${it.thumb || it.src}.webp" alt=""></div></div>`;
  }).join('');
  renderWires();
}
function renderWires() {
  let svg = '';
  for (const c of ui.cardLayout) {
    if (!state.slots[c.slot]) continue;
    const [ax, ay] = anchorOf(c.slot);
    const inner = c.side === 0 ? c.x + CW : c.x, mid = c.x + CW / 2, top = c.y, bot = c.y + CH;
    let pts;
    if (ay > top + 14 && ay < bot - 14) pts = [[inner, ay], [ax, ay]];
    else { const yy = ay >= bot ? bot : top; pts = [[mid, yy], [mid, ay], [ax, ay]]; }
    const on = ui.sel === c.slot;
    svg += `<polyline points="${pts.map(p => p.join(',')).join(' ')}" fill="none" stroke="${on ? '#2f6b3a' : '#6f9a6a'}" stroke-width="2.4" stroke-dasharray="3 5" stroke-linecap="square"/>`
      + `<rect x="${ax - 5}" y="${ay - 5}" width="10" height="10" fill="#fff" stroke="${on ? '#2f6b3a' : '#6f9a6a'}" stroke-width="2.4"/>`;
  }
  $('wires').innerHTML = svg;
}
function renderTools() {
  const e = ui.sel && state.slots[ui.sel];
  $('tools').hidden = !e;
  $('hint').hidden = !!e || !!ui.challenge;
  if (e) $('tName').textContent = byId[e.id].name;
  $('btnUndo').disabled = !hist.length;
  $('btnRedo').disabled = !fut.length;
}

/* ---------------------------------------------------------- profile: stats + portrait */
function lookStats(st) {
  const worn = Object.values(st.slots).map(e => byId[e.id]);
  if (!worn.length) return {style: '—', charisma: 0, theme: null};
  let best = null, bestN = 0;
  for (const t of THEMES) {
    const n = worn.filter(i => i.tags.includes(t.tag)).length;
    if (n > bestN) { best = t; bestN = n; }
  }
  const basics = BASICS.filter(s => st.slots[s]).length / BASICS.length;
  const charisma = Math.round(40 * basics + 35 * (bestN / worn.length) + 25 * Math.min(worn.length, 8) / 8);
  return {style: best ? best.short : 'Free', charisma, theme: best};
}
function renderProfile() {
  const s = lookStats(state);
  $('stStyle').textContent = s.style;
  $('stCharisma').textContent = s.charisma;
  $('stSkin').textContent = TONES[state.skin][0];
  const hairs = ITEMS.filter(i => i.slot === 'hair'), cur = state.slots.hair && hairs.findIndex(h => h.id === state.slots.hair.id);
  $('hairLbl').textContent = state.slots.hair ? `HAIR ${cur + 1}/${hairs.length}` : 'NO HAIR';
  schedulePortrait();
}
const portCv = $('portrait'), portCtx = portCv.getContext('2d');
let portToken = 0, portPending = false;
function schedulePortrait() {
  if (portPending) return; portPending = true;
  requestAnimationFrame(() => { portPending = false; drawPortrait(); });
}
async function drawPortrait() {
  const tok = ++portToken;
  const off = document.createElement('canvas'); off.width = portCv.width; off.height = portCv.height;
  const x = off.getContext('2d');
  const g = x.createLinearGradient(0, 0, 0, off.height);
  g.addColorStop(0, '#f3f8f1'); g.addColorStop(1, '#d9e8d4');
  x.fillStyle = g; x.fillRect(0, 0, off.width, off.height);
  // head and shoulders: doll x 188..618, y 0..478
  const k = off.width / 430;
  x.save(); x.scale(k, k); x.translate(-188, -4);
  await drawDoll(x, state);
  x.restore();
  if (tok !== portToken) return;
  portCtx.clearRect(0, 0, portCv.width, portCv.height); portCtx.drawImage(off, 0, 0);
}

/* ---------------------------------------------------------- wardrobe render */
function curTab() { return TABS.find(t => t.key === ui.tab); }
function renderTabs() {
  $('tabs').innerHTML = TABS.map(t => `<button class="px tab" data-tab="${t.key}" aria-selected="${ui.tab === t.key}">${t.label}</button>`).join('')
    + `<button class="px primary save" id="btnSave">SAVE LOOK</button>`;
  const t = curTab();
  $('wTitle').textContent = t.key === 'acc' ? ui.sub.toUpperCase() : t.label;
  let chips = '';
  if (t.subs.length > 1) chips = t.subs.map(s => ITEMS.some(i => i.cat === t.cat && i.sub === s)
    ? `<button class="px chip" data-sub="${s}" aria-pressed="${ui.sub === s}">${s}</button>` : '').join('');
  if (t.key === 'hair') chips = `<button class="px toggle" id="btnHair" aria-pressed="${state.hairFront}">${state.hairFront ? 'Hair over shoulders' : 'Hair behind shoulders'}</button>`;
  if (t.key === 'sets') chips = `<button class="px toggle" id="btnAddSet">♥ Save current look</button>`;
  $('chips').innerHTML = chips;
}
function tileFor(i) {
  const on = state.slots[i.slot]?.id === i.id;
  const pics = i.pair && i.slot === 'earrings'
    ? `<div class="thumb pair"><img src="assets/${i.src}.webp" alt=""><img src="assets/${i.pair.src}.webp" alt=""></div>`
    : `<div class="thumb"><img src="assets/${i.thumb || i.src}.webp" alt="" loading="lazy"></div>`;
  return `<button class="px tile" data-id="${i.id}" aria-pressed="${on}">${pics}<span>${esc(i.name)}</span></button>`;
}
function renderGrid() {
  const grid = $('grid'), t = curTab();
  if (t.key === 'skin') {
    grid.innerHTML = TONES.map(([n, c], k) => `<button class="px sw" data-skin="${k}" aria-pressed="${state.skin === k}"><i style="background:${c}"></i><span>${n}</span></button>`).join('')
      + `<p class="note">Twelve tones from very light to very deep. Blush, lips and shading follow the tone.</p>`;
    return;
  }
  if (t.key === 'sets') {
    const setTile = (st, name, attr, del) => `<button class="px tile" ${attr}>${del ? `<span class="del" data-del="${del}" role="button" aria-label="Delete ${esc(name)}">✕</span>` : ''}<canvas width="150" height="230" data-thumb></canvas><span>${esc(name)}</span></button>`;
    grid.innerHTML = `<p class="sub">MY LOOKS</p>`
      + (sets.length ? sets.map((s, k) => setTile(s.state, s.name, `data-set="${k}"`, String(k))).join('') : `<p class="note">Tap the heart to keep a look here.</p>`)
      + `<p class="sub">STYLED SETS</p>` + PRESETS.map((p, k) => setTile(null, p.name, `data-preset="${k}"`)).join('');
    const thumbs = grid.querySelectorAll('canvas[data-thumb]');
    const states = [...sets.map(s => s.state), ...PRESETS.map(presetState)];
    thumbs.forEach((cv, k) => drawThumb(cv, states[k]));
    return;
  }
  const list = ITEMS.filter(i => i.cat === t.cat && (t.cat === 'hair' || i.sub === ui.sub));
  grid.innerHTML = list.map(tileFor).join('');
}
async function drawThumb(cv, st) {
  const x = cv.getContext('2d'), k = cv.height / 1380;
  x.fillStyle = '#f3f8f1'; x.fillRect(0, 0, cv.width, cv.height);
  x.save(); x.translate((cv.width - DW * k) / 2, 12 * k); x.scale(k, k);
  await drawDoll(x, st);
  x.restore();
}
function render() { renderStage(); renderCards(); renderTools(); renderTabs(); renderGrid(); renderProfile(); persist(); }
function renderLight() { renderStage(); renderCards(); renderTools(); renderProfile(); persist(); }

/* ---------------------------------------------------------- actions */
function equip(id) {
  const it = byId[id]; commit();
  if (state.slots[it.slot]?.id === id) { delete state.slots[it.slot]; if (ui.sel === it.slot) ui.sel = null; }
  else { state.slots[it.slot] = {id, off: [blankOff(), blankOff()]}; ui.sel = it.slot; }
  render();
}
function takeOff(slot) { const e = state.slots[slot]; if (e) equip(e.id); }
function adjust(fn) {
  const e = ui.sel && state.slots[ui.sel]; if (!e) return;
  commit(); e.off.forEach(fn); renderLight();
}
function loadLook(st) { commit(); state = JSON.parse(JSON.stringify(st)); ui.sel = null; paintSkin(); render(); }
function surprise() {
  const pick = arr => arr[Math.floor(Math.random() * arr.length)];
  const st = {skin: state.skin, hairFront: Math.random() < .3, slots: {}};
  const put = it => { st.slots[it.slot] = {id: it.id, off: [blankOff(), blankOff()]}; };
  for (const s of BASICS) put(pick(ITEMS.filter(i => i.slot === s)));
  const extras = [...ACC_SLOTS].sort(() => Math.random() - .5);
  for (const s of extras.slice(0, 3 + Math.floor(Math.random() * 3))) put(pick(ITEMS.filter(i => i.slot === s)));
  loadLook(st);
}
function cycleHair(d) {
  const hairs = ITEMS.filter(i => i.slot === 'hair');
  const cur = state.slots.hair ? hairs.findIndex(h => h.id === state.slots.hair.id) : (d > 0 ? -1 : 0);
  const nx = hairs[(cur + d + hairs.length) % hairs.length];
  commit(); state.slots.hair = {id: nx.id, off: [blankOff(), blankOff()]}; render();
}
function undo() {
  const prev = hist.pop(); if (!prev) return;
  fut.push(snapshotState()); state = JSON.parse(prev); if (ui.sel && !state.slots[ui.sel]) ui.sel = null; paintSkin(); render();
}
function redo() {
  const nx = fut.pop(); if (!nx) return;
  hist.push(snapshotState()); state = JSON.parse(nx); if (ui.sel && !state.slots[ui.sel]) ui.sel = null; paintSkin(); render();
}
let toastT;
function toast(msg) { const t = $('toast'); t.textContent = msg; t.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => { t.hidden = true; }, 1800); }
function profile() { return store.get(PROFILE) || {name: '', group: ''}; }
function saveSet() {
  if (!Object.keys(state.slots).length) { toast('Put something on first'); return; }
  const p = profile();
  sets.unshift({name: p.name || `Look ${sets.length + 1}`, state: JSON.parse(snapshotState())});
  sets = sets.slice(0, 18); store.set(SETS, sets);
  toast('Saved to SETS ♥');
  if (ui.tab === 'sets') renderGrid();
}

/* ---------------------------------------------------------- pointer: pick + drag */
function toDoll(ev) {
  const r = dollEl.getBoundingClientRect();
  return {x: (ev.clientX - r.left) / r.width * DW, y: (ev.clientY - r.top) / r.height * DH};
}
function hitTest(pt) {
  const cand = layersFor(state).filter(L => !L.under && L.role !== 'under').reverse();
  for (const c of cand) {
    const g = c.g, im = img(c.src);
    if (!im.naturalWidth) continue;
    const h = g.w * im.naturalHeight / im.naturalWidth, t = -g.rot * Math.PI / 180;
    const dx = pt.x - g.cx, dy = pt.y - g.cy;
    const lx = dx * Math.cos(t) - dy * Math.sin(t) + g.w / 2, ly = dx * Math.sin(t) + dy * Math.cos(t) + h / 2;
    if (lx < 0 || ly < 0 || lx >= g.w || ly >= h) continue;
    const am = alphaMap(c.src);
    if (am) {
      const ax = Math.floor(lx / g.w * am.w), ay = Math.floor(ly / h * am.h);
      let hit = false;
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
function select(slot) { ui.sel = slot; renderStage(); renderCards(); renderTools(); }
let drag = null;
stageEl.addEventListener('pointerdown', ev => {
  if (ev.target.closest('.topbar,.corner-l,.corner-r')) return;
  const card = ev.target.closest('[data-card]');
  if (card) {
    if (ev.target.closest('[data-off]')) return;
    return select(card.dataset.card);
  }
  if (!ev.target.closest('.doll')) { if (ui.sel) select(null); return; }
  const pt = toDoll(ev), hit = hitTest(pt);
  if (!hit) { select(null); return; }
  const e = state.slots[hit.slot];
  drag = {slot: hit.slot, k: hit.k, start: pt, before: snapshotState(), moved: false, off: e.off[hit.k], ox: e.off[hit.k].dx, oy: e.off[hit.k].dy};
  try { stageEl.setPointerCapture(ev.pointerId); } catch (err) {}
  stageEl.classList.add('dragging');
  select(hit.slot);
});
stageEl.addEventListener('pointermove', ev => {
  if (!drag) return;
  const pt = toDoll(ev);
  drag.off.dx = drag.ox + (pt.x - drag.start.x);
  drag.off.dy = drag.oy + (pt.y - drag.start.y);
  drag.moved = true;
  const it = byId[state.slots[drag.slot].id];
  for (const p of parts(it, state.slots[drag.slot])) {
    if (p.k !== drag.k) continue;
    const el = layersEl.querySelector(`.layer[data-slot="${drag.slot}"][data-part="${p.k}"][data-role="${p.role}"]`);
    if (el) placeEl(el, geom(p));
  }
  renderWires();
});
const endDrag = () => {
  if (!drag) return;
  if (drag.moved) { hist.push(drag.before); fut.length = 0; renderCards(); renderTools(); renderProfile(); persist(); }
  drag = null; stageEl.classList.remove('dragging');
};
stageEl.addEventListener('pointerup', endDrag);
stageEl.addEventListener('pointercancel', endDrag);
stageEl.addEventListener('click', ev => {
  const off = ev.target.closest('[data-off]'); if (off) takeOff(off.dataset.off);
});
$('cards').addEventListener('keydown', ev => {
  const card = ev.target.closest('[data-card]');
  if (card && (ev.key === 'Enter' || ev.key === ' ') && ev.target === card) { ev.preventDefault(); select(card.dataset.card); }
});
stageEl.addEventListener('wheel', ev => {
  if (!ui.sel || !ev.target.closest('.doll')) return;
  ev.preventDefault();
  const f = ev.deltaY < 0 ? 1.04 : 1 / 1.04;
  state.slots[ui.sel].off.forEach(o => { o.ds = Math.min(3, Math.max(.3, o.ds * f)); });
  renderStage(); renderWires(); persist(); schedulePortrait();
}, {passive: false});
document.addEventListener('keydown', ev => {
  if (ev.target.closest('input,textarea') || !$('modal').hidden) return;
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'z') { ev.preventDefault(); return ev.shiftKey ? redo() : undo(); }
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'y') { ev.preventDefault(); return redo(); }
  if (!ui.sel) return;
  const step = ev.shiftKey ? 10 : 2;
  const map = {ArrowLeft: o => { o.dx -= step; }, ArrowRight: o => { o.dx += step; }, ArrowUp: o => { o.dy -= step; }, ArrowDown: o => { o.dy += step; },
    '+': o => { o.ds *= 1.05; }, '=': o => { o.ds *= 1.05; }, '-': o => { o.ds /= 1.05; }};
  if (map[ev.key]) { ev.preventDefault(); adjust(map[ev.key]); }
  else if (ev.key === 'Delete' || ev.key === 'Backspace') { ev.preventDefault(); takeOff(ui.sel); }
  else if (ev.key === 'Escape') select(null);
});

/* ---------------------------------------------------------- wardrobe + toolbar events */
$('tabs').addEventListener('click', ev => {
  if (ev.target.closest('#btnSave')) return saveLook();
  const b = ev.target.closest('[data-tab]'); if (!b) return;
  ui.tab = b.dataset.tab; ui.sub = curTab().subs[0] || ''; renderTabs(); renderGrid();
  $('grid').scrollTop = 0;
});
$('chips').addEventListener('click', ev => {
  if (ev.target.closest('#btnHair')) { commit(); state.hairFront = !state.hairFront; return render(); }
  if (ev.target.closest('#btnAddSet')) return saveSet();
  const b = ev.target.closest('[data-sub]'); if (!b) return;
  ui.sub = b.dataset.sub; renderTabs(); renderGrid(); $('grid').scrollTop = 0;
});
$('grid').addEventListener('click', ev => {
  const del = ev.target.closest('[data-del]');
  if (del) { sets.splice(+del.dataset.del, 1); store.set(SETS, sets); renderGrid(); return; }
  const t = ev.target.closest('[data-id]'); if (t) return equip(t.dataset.id);
  const s = ev.target.closest('[data-skin]');
  if (s) { commit(); state.skin = +s.dataset.skin; paintSkin(); renderGrid(); renderTools(); renderProfile(); persist(); return; }
  const st = ev.target.closest('[data-set]'); if (st) { const v = valid(sets[+st.dataset.set]?.state); if (v) loadLook(v); return; }
  const pr = ev.target.closest('[data-preset]'); if (pr) loadLook(presetState(PRESETS[+pr.dataset.preset]));
});
$('tSmaller').onclick = () => adjust(o => { o.ds = Math.max(.3, o.ds / 1.08); });
$('tBigger').onclick = () => adjust(o => { o.ds = Math.min(3, o.ds * 1.08); });
$('tRotL').onclick = () => adjust(o => { o.dr -= 6; });
$('tRotR').onclick = () => adjust(o => { o.dr += 6; });
$('tFit').onclick = () => adjust(o => Object.assign(o, blankOff()));
$('tRemove').onclick = () => takeOff(ui.sel);
$('btnStar').onclick = surprise;
$('btnHeart').onclick = saveSet;
$('hairPrev').onclick = () => cycleHair(-1);
$('hairNext').onclick = () => cycleHair(1);
$('btnUndo').onclick = undo;
$('btnRedo').onclick = redo;
$('btnReset').onclick = () => { commit(); state.slots = {}; ui.sel = null; render(); };
{
  const p = profile();
  $('inName').value = p.name || ''; $('inGroup').value = p.group || '';
  const save = () => store.set(PROFILE, {name: $('inName').value.trim(), group: $('inGroup').value.trim()});
  $('inName').addEventListener('input', save); $('inGroup').addEventListener('input', save);
}

/* ---------------------------------------------------------- modal */
function openModal(title, bodyHTML, buttons) {
  $('mTitle').textContent = title;
  $('mBody').innerHTML = bodyHTML;
  pxIcons($('mBody'));
  $('mBtns').replaceChildren(...buttons.map(b => {
    if (b.el) return b.el;
    const [label, fn, hot] = b;
    const el = document.createElement('button'); el.className = 'px' + (hot ? ' primary' : ''); el.textContent = label;
    el.onclick = () => { closeModal(); fn && fn(); }; return el;
  }));
  $('modal').hidden = false;
  $('mBtns').lastElementChild?.focus();
}
function closeModal() { $('modal').hidden = true; }
$('mClose').onclick = closeModal;
$('modal').addEventListener('click', ev => { if (ev.target === $('modal')) closeModal(); });
document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && !$('modal').hidden) closeModal(); });

/* ---------------------------------------------------------- save look: picture card */
async function lookCard() {
  const c = document.createElement('canvas'); c.width = SW; c.height = SH;
  const x = c.getContext('2d');
  const scene = img('scene'); await ready(scene);
  x.drawImage(scene, 0, 0, SW, SH);
  x.save(); x.translate(BOX.x, BOX.y); x.scale(K, K); await drawDoll(x, state); x.restore();
  try { await document.fonts.load('600 30px "Pixelify Sans"'); } catch (e) {}
  const p = profile(), s = lookStats(state);
  const rows = [['NAME', p.name || 'My doll'], ['GROUP', p.group || 'Leaf Studio'], ['STYLE', s.style], ['CHARISMA', String(s.charisma)]];
  const bx = 28, by = 28, bw = 300, bh = 34 + rows.length * 34;
  x.fillStyle = '#b9d3b3'; x.fillRect(bx - 6, by - 6, bw + 12, bh + 12);
  x.fillStyle = '#ffffff'; x.fillRect(bx - 3, by - 3, bw + 6, bh + 6);
  x.fillStyle = '#8fb28a'; x.fillRect(bx, by, bw, bh);
  x.fillStyle = '#ffffff'; x.fillRect(bx + 3, by + 3, bw - 6, bh - 6);
  x.fillStyle = '#e6efe3'; x.fillRect(bx + 3, by + 3, bw - 6, 22);
  x.fillStyle = '#2f6b3a'; x.font = '500 15px "Pixelify Sans", sans-serif'; x.textBaseline = 'middle';
  x.fillText('leaf studio · look card', bx + 12, by + 14);
  rows.forEach(([k, v], i) => {
    const yy = by + 46 + i * 34;
    x.fillStyle = '#1d3b24'; x.font = '500 18px "Pixelify Sans", sans-serif'; x.fillText(k, bx + 14, yy);
    x.fillStyle = '#2f6b3a'; x.font = '600 20px "Pixelify Sans", sans-serif'; x.textAlign = 'right';
    x.fillText(String(v).toUpperCase().slice(0, 16), bx + bw - 14, yy); x.textAlign = 'left';
  });
  return c;
}
async function saveLook() {
  let url = null;
  try { url = (await lookCard()).toDataURL('image/png'); } catch (e) { url = null; }
  if (!url) {
    openModal('Save look', `<p>Pictures need the app to be opened from a web address. Run <code>python -m http.server</code> in the app folder and open <code>localhost:8000</code>.</p>`, [['Close', null, true]]);
    return;
  }
  const a = document.createElement('a'); a.className = 'px primary'; a.href = url;
  a.download = `${(profile().name || 'my-look').replace(/[^\w-]+/g, '-').toLowerCase()}.png`; a.textContent = 'DOWNLOAD';
  openModal('Save look', `<img class="snap" src="${url}" alt="Your doll's look card"><p>Download the card, or keep the outfit in SETS to wear again.</p>`,
    [['Add to sets', saveSet], {el: a}]);
}

/* ---------------------------------------------------------- style challenge */
function bestScores() { return store.get(BEST) || {}; }
function chooseTheme() {
  const best = bestScores();
  openModal('Style challenge', `<p>Pick a theme. You have ${CHALLENGE_SECS} seconds to dress her for it. Pieces that suit the theme score most, and a full look (top, bottom, hair, shoes) earns a bonus.</p>
    <div class="themes">${THEMES.map(t => `<button class="px" data-theme="${t.tag}">${esc(t.name)}<small>${best[t.tag] ? 'Best ' + best[t.tag] : esc(t.hint)}</small></button>`).join('')}
    <button class="px" data-theme="random">Random theme<small>Feeling lucky</small></button></div>`, [['Cancel', null]]);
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
  openModal(c.theme.name, `<div class="stars">${[1, 2, 3].map(n => `<i class="pxi${n <= stars ? '' : ' off'}" data-px="star"></i>`).join('')}</div>
    <div class="score">${score}</div><p><strong>${msg}</strong> ${isBest && score ? 'New best for this theme.' : prev ? 'Best: ' + prev + '.' : ''}</p>
    <ul class="rows">${rows.map(([n, p]) => `<li><span>${esc(n)}</span><b>+${p}</b></li>`).join('') || '<li><span>No items worn</span><b>0</b></li>'}</ul>`,
    [['Keep styling', null], ['Play again', chooseTheme, true]]);
  if (stars === 3) confetti();
}
function confetti() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const box = $('confetti'), cols = ['#2f6b3a', '#8fb28a', '#b9d3b3', '#ffffff', '#f2c94c', '#e98a86'];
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
  ['doll', 'under_top', 'under_bottom', 'scene'].forEach(img);
  ITEMS.forEach(i => { for (const k of ['src', 'back', 'front', 'under']) if (i[k]) img(i[k]); if (i.pair) img(i.pair.src); });
  paintSkin(); render();
}
window.claude?.hot?.snapshot?.(() => state);
if (window.claude?.hot?.ready) window.claude.hot.ready(start); else start(window.claude?.hot?.data ?? null);
}
