/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit Gen Z module: chunky pop captions, die-cut stickers (paper fold, stacks, versus, counters, text),
   and loud explainer cards (fold counter, tower vs mountain / moon). Pure functions of time t. */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const PAL_ = () => [V('accent', '#c6ff3d'), V('accent2', '#ffe14d'), V('accent3', '#ff4fa3'), V('accent4', '#3de0ff')];
const PAL = new Proxy([], { get: (_, k) => k === 'length' ? 4 : PAL_()[k] });   // brand colours from the plan's theme
const FONT = () => V('capsFont', 'Archivo Black');
// thick outline done with stacked shadows (works on every Chromium build) + a hard drop shadow
function stroke(r, col = '#000', drop = 8){
  const s = []; for (let a = 0; a < 16; a++){ const q = a / 16 * 2 * Math.PI; s.push(`${(r * Math.cos(q)).toFixed(1)}px ${(r * Math.sin(q)).toFixed(1)}px 0 ${col}`); }
  if (drop) s.push(`${drop * .4}px ${drop}px 0 ${col}`); return 'text-shadow:' + s.join(',') + ';';
}
const DIECUT = (b = 7) => `filter:drop-shadow(${b}px 0 0 #fff) drop-shadow(-${b}px 0 0 #fff) drop-shadow(0 ${b}px 0 #fff) drop-shadow(0 -${b}px 0 #fff) drop-shadow(0 14px 16px rgba(0,0,0,.38));`;
const tick = x => x - Math.floor(x);

/* ---------------- captions: 'pop' ---------------- */
function chunks(c){
  const ws = (c.words || []).slice(); if (c.accent) ws.push({ w: c.accent.w, t: c.accent.t, mark: 'accent' });
  ws.sort((a, b) => a.t - b.t); const out = []; let cur = [];
  const max = c.max_words ?? 3;
  ws.forEach((o, i) => {
    const prev = cur[cur.length - 1], chars = cur.reduce((n, x) => n + String(x.w).length + 1, 0);
    if (cur.length && (cur.length >= max || chars + String(o.w).length > (c.max_chars ?? 16) || /[.,?!:;]$/.test(prev.w) || o.t - prev.t > .55 || o.cut)) { out.push(cur); cur = []; }
    cur.push(o);
  });
  if (cur.length) out.push(cur); return out;
}
const isAcc = (c, o) => o.mark === 'accent' || (c.accent_words || []).map(s => s.toUpperCase()).includes(String(o.w).toUpperCase().replace(/[^A-Z0-9',]/g, '').replace(/,/g, ''));
window.CAP.pop = (t, c) => {
  const ch = chunks(c); let ci = -1;
  ch.forEach((g, i) => { if (t >= g[0].t - .03) ci = i; });
  if (ci < 0) return null;
  const g = ch[ci], end = ci + 1 < ch.length ? ch[ci + 1][0].t - .03 : c.t1;
  if (t > end) return null;
  const txt = g.map(o => o.w).join(' '), fs = Math.min(c.size ?? 122, 990 / (.68 * Math.max(5, txt.length)) * (txt.includes(' ') ? 1.55 : 1));
  const rot = [-3, 2.5, -1.5, 3, -2.5, 1.5][ci % 6], k0 = t - g[0].t, ent = back(k0 / .2);
  const y = window.__INCARD ? (c.card_y ?? 1770) : (c.y ?? 1420);
  let s = '';
  g.forEach((o, i) => {
    const k = (t - o.t + .03) / .16, on = k > 0, sc = on ? .45 + .55 * back(k) : 1;
    const acc = isAcc(c, o), col = o.color || (acc ? (c.accent_color || (window.PLAN || {}).caption_accent || PAL[(ci + i) % 3]) : V('ink', '#ffffff'));
    s += `<span style="display:inline-block;margin:0 .14em;visibility:${on ? 'visible' : 'hidden'};transform:scale(${sc.toFixed(3)}) rotate(${acc ? (i % 2 ? 3 : -3) : 0}deg);color:${col};${acc ? `font-size:${(fs * 1.12).toFixed(0)}px;` : ''}">${o.w}</span>`;
  });
  return el(`<div class="abs" style="left:45px;width:990px;top:${y}px;text-align:center;transform:translateY(-50%) rotate(${rot}deg) translateY(${(1 - ent) * 30}px);
    font:400 ${fs.toFixed(0)}px/1.02 '${FONT()}';text-transform:uppercase;letter-spacing:-1px;${stroke(Math.max(5, fs * .075))}">${s}</div>`);
};

/* ---------------- icons (SVG, drawn in a w x h box) ---------------- */
const ICON = {
  paper: (w, h) => `<svg width="${w}" height="${h}" viewBox="0 0 300 400"><rect x="4" y="4" width="292" height="392" rx="6" fill="#fff" stroke="#111" stroke-width="8"/>
    ${Array.from({ length: 10 }, (_, i) => `<line x1="34" x2="266" y1="${80 + i * 30}" y2="${80 + i * 30}" stroke="#9cc7ff" stroke-width="5"/>`).join('')}<line x1="60" x2="60" y1="10" y2="390" stroke="#ff8fb1" stroke-width="5"/></svg>`,
  notebook: (w, h) => `<svg width="${w}" height="${h}" viewBox="0 0 300 400"><rect x="30" y="10" width="262" height="380" rx="14" fill="#3d7bff" stroke="#111" stroke-width="8"/>
    <rect x="30" y="10" width="40" height="380" fill="#2a5fd6" stroke="#111" stroke-width="8"/>${Array.from({ length: 9 }, (_, i) => `<ellipse cx="32" cy="${40 + i * 40}" rx="22" ry="9" fill="none" stroke="#111" stroke-width="7"/>`).join('')}
    <rect x="110" y="90" width="150" height="70" rx="8" fill="#fff" stroke="#111" stroke-width="6"/><line x1="125" x2="245" y1="115" y2="115" stroke="#111" stroke-width="5"/><line x1="125" x2="215" y1="138" y2="138" stroke="#111" stroke-width="5"/></svg>`,
  mountain: (w, h) => `<svg width="${w}" height="${h}" viewBox="0 0 400 300" preserveAspectRatio="none"><path d="M10 292 L150 40 L215 150 L262 90 L392 292 Z" fill="#7a8aa6" stroke="#111" stroke-width="9" stroke-linejoin="round"/>
    <path d="M150 40 L188 108 L168 98 L150 118 L132 96 L118 104 Z" fill="#fff" stroke="#111" stroke-width="6" stroke-linejoin="round"/><path d="M262 90 L286 128 L262 120 L244 128 Z" fill="#fff" stroke="#111" stroke-width="6" stroke-linejoin="round"/></svg>`,
  moon: (w, h) => `<svg width="${w}" height="${h}" viewBox="0 0 300 300"><circle cx="150" cy="150" r="140" fill="#e9e6dc" stroke="#111" stroke-width="9"/>
    <circle cx="100" cy="110" r="30" fill="#cfcabb" stroke="#111" stroke-width="5"/><circle cx="190" cy="180" r="42" fill="#cfcabb" stroke="#111" stroke-width="5"/><circle cx="185" cy="80" r="16" fill="#cfcabb" stroke="#111" stroke-width="5"/><circle cx="95" cy="205" r="18" fill="#cfcabb" stroke="#111" stroke-width="5"/></svg>`,
  earth: (w, h) => `<svg width="${w}" height="${h}" viewBox="0 0 300 300"><circle cx="150" cy="150" r="140" fill="#3d8bff" stroke="#111" stroke-width="9"/>
    <path d="M70 70 C 110 50, 150 90, 130 120 S 70 160, 60 120 Z M170 140 C 220 120, 260 160, 240 200 S 180 260, 160 220 Z M120 230 C 140 220, 160 240, 140 260 Z" fill="#5fd36a" stroke="#111" stroke-width="6"/></svg>`,
  bedsheet: (w, h) => `<svg width="${w}" height="${h}" viewBox="0 0 400 320"><path d="M40 70 C 90 20, 160 60, 200 40 S 320 20, 360 70 C 390 120, 350 160, 372 210 S 330 300, 270 286 C 220 276, 190 300, 140 290 S 40 300, 30 240 C 20 190, 60 160, 36 120 Z"
      fill="#bfe3ff" stroke="#111" stroke-width="9" stroke-linejoin="round"/><path d="M90 110 C 140 140, 170 100, 220 130 M110 190 C 160 170, 220 220, 290 180 M250 90 C 270 120, 300 110, 320 140" fill="none" stroke="#7fb6e6" stroke-width="8" stroke-linecap="round"/>
    ${[[52, 84], [350, 78], [44, 250], [356, 236]].map(([x, y]) => `<path d="M${x - 18} ${y} q 9 -12 18 0 t 18 0" fill="none" stroke="#ff4fa3" stroke-width="7" stroke-linecap="round"/>`).join('')}</svg>`,
  person: (w, h) => `<svg width="${w}" height="${h}" viewBox="0 0 60 120"><circle cx="30" cy="20" r="14" fill="#ffd2a8" stroke="#111" stroke-width="5"/><path d="M12 44 h36 v40 h-8 v32 h-20 v-32 h-8 z" fill="#ff4fa3" stroke="#111" stroke-width="5" stroke-linejoin="round"/></svg>`,
};
window.ICON = ICON;

/* ---------------- a sheet of paper that really folds (CSS 3D) ---------------- */
// folds alternate: even = right half flips over to the left, odd = bottom half flips up. Each fold halves the sheet.
function foldSheet(t, start, dur, gap, n, W, H, grow = 1.18){
  let done = 0, f = 0;
  for (let i = 0; i < n; i++){ const a = start + i * (dur + gap); if (t >= a + dur) done = i + 1; else if (t > a) { f = eio((t - a) / dur); break; } else break; }
  let w = W, h = H; for (let i = 0; i < done; i++) i % 2 === 0 ? w /= 2 : h /= 2;
  const zoom = Math.pow(grow, done + f), axis = done % 2, layers = Math.pow(2, done);
  const face = (ww, hh, back) => `<div style="position:absolute;inset:0;backface-visibility:hidden;${back ? 'transform:rotateY(180deg);' : ''}background:${back ? '#eef3ff' : '#fff'};
    border:5px solid #111;border-radius:4px;background-image:repeating-linear-gradient(180deg,transparent 0 ${Math.max(6, 26 * hh / H)}px,${back ? '#cfdcf5' : '#a9cdfa'} ${Math.max(6, 26 * hh / H)}px ${Math.max(8, 26 * hh / H) + 3}px)"></div>`;
  const edges = Array.from({ length: Math.min(layers - 1, 7) }, (_, i) => `<div style="position:absolute;left:${(i + 1) * 4}px;top:${(i + 1) * 5}px;width:${w}px;height:${h}px;background:#f4f4f4;border:5px solid #111;border-radius:4px;box-sizing:border-box"></div>`).reverse().join('');
  let body;
  if (f <= 0) body = `<div style="position:absolute;inset:0">${face(w, h)}</div>`;
  else if (axis === 0) body = `<div style="position:absolute;left:0;top:0;width:${w / 2}px;height:${h}px">${face(w / 2, h)}</div>
      <div style="position:absolute;left:${w / 2}px;top:0;width:${w / 2}px;height:${h}px;transform-origin:0 50%;transform:translateZ(2px) rotateY(${-180 * f}deg);transform-style:preserve-3d">${face(w / 2, h)}${face(w / 2, h, 1)}</div>`;
  else body = `<div style="position:absolute;left:0;top:0;width:${w}px;height:${h / 2}px">${face(w, h / 2)}</div>
      <div style="position:absolute;left:0;top:${h / 2}px;width:${w}px;height:${h / 2}px;transform-origin:50% 0;transform:translateZ(2px) rotateX(${180 * f}deg);transform-style:preserve-3d">${face(w, h / 2)}<div style="position:absolute;inset:0;backface-visibility:hidden;transform:rotateX(180deg);background:#eef3ff;border:5px solid #111;border-radius:4px"></div></div>`;
  const vw = (f > 0 && axis === 0) ? w : w, vh = h;
  return { html: `<div style="position:relative;width:${vw}px;height:${vh}px;transform:scale(${zoom.toFixed(3)});perspective:1600px;transform-style:preserve-3d">${edges}${body}</div>`,
           done, f, layers: Math.pow(2, done + (f > .5 ? 1 : 0)), w, h };
}
window.foldSheet = foldSheet;

/* ---------------- stickers (overlays) ---------------- */
function sticker(t, o, inner){
  if (t < o.t0 || t > o.t1) return null;
  const k = t - o.t0, inp = back(k / .26), out = C((o.t1 - t) / .1);
  const sc = (o.scale ?? 1) * (.15 + .85 * inp) * (.7 + .3 * out);
  const rot = (o.rot ?? -4) + 7 * Math.sin(k * 14) * Math.exp(-k * 6) + 1.5 * Math.sin(k * 2.6);
  const bob = 6 * Math.sin(k * 3.1);
  return el(`<div class="abs" style="left:${(o.x ?? .5) * 1080}px;top:${(o.y ?? .3) * 1920 + bob}px;transform:translate(-50%,-50%) rotate(${rot.toFixed(2)}deg) scale(${sc.toFixed(3)});opacity:${out};${o.diecut === false ? '' : DIECUT(o.border ?? 8)}">${inner}</div>`);
}
const LBL = (txt, bg = '#111', col = '#fff', fs = 44, rot = 0) => txt ? `<div style="display:inline-block;margin-top:18px;padding:8px 22px 10px;background:${bg};color:${col};border:5px solid #111;border-radius:14px;transform:rotate(${rot}deg);
  font:400 ${fs}px/1 '${FONT()}';text-transform:uppercase;white-space:nowrap">${txt}</div>` : '';

function stackHTML(n, w = 260, maxH = 260, t = 0, t0 = 0){
  if (n > 40){ const hh = maxH * eo((t - t0) / .35);
    return `<div style="position:relative;width:${w}px;height:${maxH}px"><div style="position:absolute;left:0;bottom:0;width:${w}px;height:${hh}px;border:5px solid #111;border-radius:4px;box-sizing:border-box;
      background:repeating-linear-gradient(180deg,#fff 0 5px,#dfe8ff 5px 7px)"></div></div>`; }
  const vis = Math.min(n, 40), lh = Math.max(4, Math.min(n <= 4 ? 60 : 22, maxH / vis)); let s = '';
  for (let i = 0; i < vis; i++){
    const drop = n <= 40 ? C((t - t0 - i * .04) / .18) : 1, dy = (1 - eo(drop)) * -80;
    const jit = n <= 16 ? ((i * 37) % 11 - 5) : 0;
    s += `<div style="position:absolute;left:${jit}px;bottom:${i * lh}px;width:${w}px;height:${lh}px;background:${i % 2 ? '#fff' : '#f2f6ff'};border:${lh > 8 ? 4 : 2}px solid #111;border-radius:3px;box-sizing:border-box;
      transform:translateY(${dy}px);opacity:${drop > 0 ? 1 : 0}"></div>`;
  }
  return `<div style="position:relative;width:${w}px;height:${vis * lh}px">${s}</div>`;
}

const OV = window.OVER;
OV.fold = (t, o) => {
  const W = o.w ?? 330, H = o.h ?? 440, fs = foldSheet(t, o.fold_at ?? o.t0 + .2, o.fold_s ?? .42, o.gap ?? .12, o.folds ?? 1, W, H, o.grow ?? 1.18);
  const lab = o.counter ? `×${fs.layers}` : (o.label || '');
  return sticker(t, o, `<div style="display:flex;flex-direction:column;align-items:center"><div style="width:${W}px;height:${H}px;display:grid;place-items:center">${fs.html}</div>${LBL(lab, o.label_bg || PAL[0], '#111', o.label_size ?? 56, -3)}</div>`);
};
OV.stack = (t, o) => {
  const steps = o.steps || [{ t: o.t0, n: o.n ?? 2, label: o.label }]; let cur = steps[0];
  steps.forEach(s => { if (t >= s.t) cur = s; });
  return sticker(t, o, `<div style="display:flex;flex-direction:column;align-items:center">${LBL(cur.label, o.label_bg || PAL[1], '#111', o.label_size ?? 64, 3)}
    <div style="margin-top:24px">${stackHTML(cur.n, o.w ?? 280, o.max_h ?? 240, t, cur.t)}</div></div>`);
};
function thing(spec, t, t0){
  if (!spec) return '';
  const inner = spec.icon === 'stack' ? stackHTML(spec.n ?? 128, spec.w ?? 200, spec.max_h ?? 200, t, t0) : (ICON[spec.icon] || ICON.paper)(spec.w ?? 210, spec.h ?? 270);
  return `<div style="display:flex;flex-direction:column;align-items:center;justify-content:flex-end;min-height:${(spec.h ?? 270) + 10}px">${inner}${LBL(spec.label, spec.label_bg || '#111', spec.label_color || '#fff', spec.label_size ?? 36)}</div>`;
}
OV.versus = (t, o) => {
  const k = t - o.t0, rp = back((k - (o.right_delay ?? .35)) / .25), mp = back((k - (o.mid_delay ?? .2)) / .2);
  return sticker(t, o, `<div style="display:flex;align-items:flex-end;gap:26px;padding:26px 30px;background:${o.bg || PAL[2]};border:6px solid #111;border-radius:30px">
    ${thing(o.left, t, o.t0)}<div style="align-self:center;transform:scale(${mp.toFixed(3)});font:400 110px/1 '${FONT()}';color:#fff;${stroke(6)}">${o.mid ?? '='}</div>
    <div style="transform:scale(${rp.toFixed(3)});transform-origin:50% 100%">${thing(o.right, t, o.t0)}</div></div>`);
};
OV.icon = (t, o) => sticker(t, o, `<div style="display:flex;flex-direction:column;align-items:center">${(ICON[o.icon] || ICON.paper)(o.w ?? 300, o.h ?? 300)}${LBL(o.label, o.label_bg || '#111', o.label_color || '#fff', o.label_size ?? 46, -2)}</div>`);
OV.counter = (t, o) => {
  const a = o.count_from ?? o.t0 + .1, b = o.count_to ?? o.t0 + .9, q = Math.pow(eo((t - a) / Math.max(.01, b - a)), 1.4);
  const v = (o.from ?? 0) + ((o.to ?? 100) - (o.from ?? 0)) * q, done = t >= b, pulse = done ? 1 + .12 * Math.exp(-(t - b) * 9) : 1;
  return sticker(t, o, `<div style="padding:18px 34px 22px;background:${o.bg || PAL[0]};border:7px solid #111;border-radius:26px;text-align:center;transform:scale(${pulse.toFixed(3)})">
    <div style="font:400 ${o.size ?? 120}px/1 '${FONT()}';color:#111;white-space:nowrap">${o.prefix || ''}${fmt(v, o.decimals)}${o.suffix || ''}</div>
    ${o.unit ? `<div style="font:400 ${o.unit_size ?? 48}px/1.1 '${FONT()}';color:#111;text-transform:uppercase">${o.unit}</div>` : ''}</div>`);
};
OV.text = (t, o) => {
  const box = o.bg !== 'none';
  const ws = (o.words || null); let txt = o.text || '';
  if (ws) txt = ws.filter(w => t >= w.t - .02).map(w => w.w).join(' ');
  return sticker(t, Object.assign({ diecut: box }, o), box
    ? `<div style="padding:14px 30px 18px;background:${o.bg || PAL[1]};border:7px solid #111;border-radius:22px;font:400 ${o.size ?? 90}px/1.02 '${FONT()}';color:${o.color || '#111'};text-transform:uppercase;text-align:center;max-width:${o.max_w ?? 900}px">${txt}</div>`
    : `<div style="font:400 ${o.size ?? 110}px/1 '${FONT()}';color:${o.color || '#fff'};text-transform:uppercase;text-align:center;max-width:${o.max_w ?? 960}px;${stroke(o.stroke ?? 8)}">${txt}</div>`);
};
const fileURL = p => /^(file|data|https?):/.test(p) ? p : encodeURI('file://' + (/^[A-Za-z]:/.test(p) ? '/' : '') + String(p).replace(/\\/g, '/'));
OV.photo = (t, o) => sticker(t, o, `<div style="display:flex;flex-direction:column;align-items:center"><div style="width:${o.w ?? 520}px;${o.h ? `height:${o.h}px;` : ''}background:#fff;padding:${o.frame ?? 14}px;border-radius:${o.radius ?? 18}px;box-shadow:0 0 0 6px #111">
  <img src="${fileURL(o.src || '')}" style="display:block;width:100%;${o.h ? 'height:100%;object-fit:cover;' : ''}border-radius:${Math.max(0, (o.radius ?? 18) - 8)}px"></div>${LBL(o.label, o.label_bg || PAL[0], o.label_color || '#111', o.label_size ?? 44, -2)}</div>`);
window.fileURL = fileURL;
OV.bedsheet = (t, o) => OV.icon(t, Object.assign({ icon: 'bedsheet', w: 380, h: 300 }, o));

/* ---------------- cards ---------------- */
const rays = (k, col1, col2, op = .5) => `<div class="abs" style="left:-460px;top:-60px;width:2000px;height:2000px;opacity:${op};transform:rotate(${k * 22}deg);
  background:repeating-conic-gradient(from 0deg at 50% 50%,${col1} 0deg 9deg,${col2} 9deg 18deg)"></div>`;
const halftone = (col = 'rgba(0,0,0,.12)', sz = 22) => `<div class="abs" style="inset:0;background-image:radial-gradient(${col} 3px,transparent 3.6px);background-size:${sz}px ${sz}px"></div>`;
const head = (txt, y, k, col = '#fff', fs = 150) => txt ? `<div class="abs" style="left:0;width:1080px;top:${y}px;text-align:center;transform:rotate(-3deg) scale(${(.3 + .7 * back(k / .25)).toFixed(3)});
  font:400 ${fitTxt(txt, fs)}px/1 '${FONT()}';color:${col};text-transform:uppercase;${stroke(9)}">${txt}</div>` : '';
const fitTxt = (s, cap) => Math.min(cap, 1000 / (.7 * Math.max(4, String(s).length)));

Object.assign(CARDS, {
 fold_counter(t, c){                   // loud card: counter racing up while a sheet folds again and again
  const k = t - c.t0, a = c.count_from ?? c.t0 + .15, b = c.count_to ?? c.t1 - .2;
  const q = Math.pow(C((t - a) / Math.max(.01, b - a)), c.curve ?? 1.6), v = Math.round((c.from ?? 1) + ((c.to ?? 42) - (c.from ?? 1)) * q);
  const sub = (t - a) * (c.to ?? 42) / Math.max(.01, b - a), bump = 1 + .1 * (1 - tick(Math.max(0, ((c.from ?? 1) + ((c.to ?? 42) - (c.from ?? 1)) * q))));
  const nf = c.folds ?? 6, fs = foldSheet(t, c.t0 + .1, Math.max(.08, (c.t1 - c.t0 - .3) / nf - .03), .03, nf, 300, 400, 1.12);
  const bg = c.bg || PAL[1];
  return `<div class="abs" style="inset:0;background:${bg}"></div>${rays(k, 'rgba(255,255,255,.35)', 'rgba(255,255,255,0)', .8)}${halftone()}
    ${head(c.headline, c.head_y ?? 200, k, '#fff', 140)}
    <div class="abs" style="left:540px;top:${c.sheet_y ?? 760}px;transform:translate(-50%,-50%) rotate(${-6 + 4 * Math.sin(k * 5)}deg);${DIECUT(8)}">${fs.html}</div>
    <div class="abs" style="left:0;width:1080px;top:${c.num_y ?? 1040}px;text-align:center;transform:scale(${(bump * (.4 + .6 * back(k / .2))).toFixed(3)})">
      <span style="font:400 ${c.size ?? 330}px/1 '${FONT()}';color:${c.num_color || PAL[2]};${stroke(14, '#111', 16)}">${v}</span></div>
    <div class="abs" style="left:0;width:1080px;top:${(c.num_y ?? 1040) + 360}px;text-align:center"><span style="display:inline-block;padding:10px 34px 14px;background:#111;color:#fff;border-radius:16px;transform:rotate(2deg);font:400 64px '${FONT()}'">${c.label || 'FOLDS'}</span></div>`;
 },
 tower(t, c){                          // the folded stack rising past a mountain - or all the way to the Moon
  const k = t - c.t0, moon = c.target === 'moon';
  const g0 = c.grow_from ?? c.t0 + .2, g1 = c.grow_to ?? c.t1 - .4, gp = moon ? Math.pow(C((t - g0) / (g1 - g0)), 1.8) : eio((t - g0) / (g1 - g0));
  const base = moon ? 1640 : 1700, topY = moon ? (c.moon_y ?? 470) + 160 : (c.top_y ?? 560), colTop = base - (base - topY) * gp, cx = moon ? 540 : (c.col_x ?? 300);
  const arrived = t >= g1, hitK = t - g1;
  let bgHTML, target = '', extra = '';
  if (moon){
    const rr = rnd(21); let stars = '';
    for (let i = 0; i < 90; i++){ const x = rr() * 1080, y0 = rr() * 1920, sp = 200 + rr() * 900, y = (y0 + sp * gp * 2.2) % 1920, sz = 2 + rr() * 4;
      stars += `<div class="abs" style="left:${x}px;top:${y}px;width:${sz}px;height:${sz + (gp < 1 && t > g0 ? 30 * sp / 1100 : 0)}px;background:#fff;border-radius:3px;opacity:${.4 + .6 * rr()}"></div>`; }
    bgHTML = `<div class="abs" style="inset:0;background:linear-gradient(180deg,#05051a,#1b1050 60%,#3a1c7a)"></div>${stars}`;
    const ms = arrived ? 1 + .25 * Math.exp(-hitK * 6) * Math.cos(hitK * 25) : 1;
    target = `<div class="abs" style="left:540px;top:${c.moon_y ?? 470}px;transform:translate(-50%,-50%) scale(${ms.toFixed(3)}) rotate(${k * 8}deg)">${ICON.moon(340, 340)}</div>`;
    extra = `<div class="abs" style="left:540px;top:2040px;transform:translate(-50%,-50%)">${ICON.earth(1100, 1100)}</div>`;
    if (arrived) for (let i = 0; i < 10; i++){ const a = i / 10 * 2 * Math.PI, r = 170 + 260 * eo(hitK / .5);
      extra += `<div class="abs" style="left:${540 + r * Math.cos(a)}px;top:${(c.moon_y ?? 470) + r * Math.sin(a)}px;width:26px;height:26px;transform:translate(-50%,-50%) rotate(45deg) scale(${C(1 - hitK / .7)});background:${PAL[i % 4]};border:4px solid #111"></div>`; }
  } else {
    bgHTML = `<div class="abs" style="inset:0;background:linear-gradient(180deg,#59c3ff,#bfe9ff 70%,#e8f7ff)"></div>
      <div class="abs" style="left:820px;top:180px;width:170px;height:170px;border-radius:50%;background:#ffe14d;border:7px solid #111"></div>
      <div class="abs" style="left:0;right:0;top:${base}px;bottom:0;background:#5fd36a;border-top:8px solid #111"></div>`;
    target = `<div class="abs" style="left:${c.mt_x ?? 470}px;top:${c.mt_top ?? 820}px">${ICON.mountain(620, base - (c.mt_top ?? 820) + 6)}</div>
      ${c.mt_label ? `<div class="abs" style="left:${(c.mt_x ?? 470) + 430}px;top:${(c.mt_top ?? 820) + 120}px;transform:translateX(-50%) rotate(3deg)">${LBL(c.mt_label, '#fff', '#111', 40)}</div>` : ''}`;
    extra = `<div class="abs" style="left:${cx + 70}px;top:${base - 118}px">${ICON.person(60, 120)}</div>`;
  }
  const colW = moon ? 90 : 110, lines = `repeating-linear-gradient(180deg,#fff 0 7px,#dfe8ff 7px 9px,#111 9px 10px)`;
  const column = `<div class="abs" style="left:${cx - colW / 2}px;top:${colTop}px;width:${colW}px;height:${Math.max(0, base - colTop)}px;background:${lines};border:6px solid #111;border-bottom:none;box-sizing:border-box;border-radius:6px 6px 0 0"></div>`;
  const speed = (!arrived && t > g0) ? Array.from({ length: 8 }, (_, i) => `<div class="abs" style="left:${cx - colW / 2 - 40 - (i % 2) * 20 + (i > 3 ? colW + 80 + (i % 2) * 40 : 0)}px;top:${colTop + 40 + ((k * 900 + i * 97) % 300)}px;width:8px;height:90px;background:#fff;border-radius:6px;opacity:.85"></div>`).join('') : '';
  const val = (c.from ?? 0) + ((c.to ?? 840) - (c.from ?? 0)) * gp;
  const tag = t > g0 ? `<div class="abs" style="left:${moon ? cx + 70 : cx + 80}px;top:${colTop - 30}px;transform:rotate(-4deg)">${LBL(`${c.prefix || ''}${fmt(val)}${c.suffix || ''}`, c.tag_bg || PAL[0], '#111', c.tag_size ?? 62)}</div>` : '';
  const stamp = arrived && c.stamp ? `<div class="abs" style="left:0;width:1080px;top:${c.stamp_y ?? (moon ? 1150 : 1180)}px;text-align:center;transform:rotate(-8deg) scale(${(1 + 1.4 * (1 - C(hitK / .14))).toFixed(3)});opacity:${C(hitK / .1)}">
      <span style="display:inline-block;padding:10px 34px 16px;background:${c.stamp_bg || PAL[2]};border:8px solid #111;border-radius:20px;font:400 ${c.stamp_size ?? 96}px/1 '${FONT()}';color:#fff;text-transform:uppercase;${stroke(5, '#111', 6)}">${c.stamp}</span></div>` : '';
  return bgHTML + extra + target + speed + column + tag + head(c.headline, c.head_y ?? 120, k, '#fff', 140) + stamp;
 }
});
})();
