/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit style module: template themes, caption styles, big-word styles and template cards.
   Loaded after the core engine (stellar.html), extends it. All animation is a pure function of time t. */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const hexA = (h, a) => { h = h.replace('#',''); const n = parseInt(h.length===3 ? h.split('').map(x=>x+x).join('') : h, 16);
  return `rgba(${n>>16&255},${n>>8&255},${n&255},${a})`; };
THEME.silver = 'linear-gradient(100deg,#ffffff 0%,#e9e9ee 30%,#a9adb6 45%,#ffffff 50%,#c7cad1 55%,#8d929b 75%,#f2f2f5 100%)';
THEME.navy = 'linear-gradient(180deg,#2c4f8f,#1f3a6e 60%,#16294f)';
THEME.yellow = 'linear-gradient(180deg,#ffe45a,#f4d21c 60%,#e2b90d)';
GLOW.silver = 'rgba(255,255,255,.35)'; GLOW.navy = 'rgba(255,255,255,0)'; GLOW.yellow = 'rgba(0,0,0,.35)';
ACC.silver = '#ffffff'; ACC.navy = '#1f3a6e'; ACC.yellow = '#f4d21c';

/* ---------------- shared helpers ---------------- */
const wordsOf = c => (c.words || []);
const markOf = (c, x) => x.mark || (c.accent_words && c.accent_words.map(s=>s.toUpperCase()).includes(String(x.w).toUpperCase().replace(/[^A-Z0-9']/g,'')) ? 'accent' : null);
function fitSize(text, maxW, perChar, cap){ return Math.min(cap, maxW / Math.max(1, perChar * String(text).length)); }

/* ---------------- caption styles ---------------- */
const CAP = {};
CAP.marker = (t, c) => {               // Midnight Confessional: handwritten caps stacking beside the head
  const out = C((c.t1 - t) / .2), x = c.x ?? 120, y = c.y ?? 520, w = c.w ?? 600, fs = c.size ?? 60;
  let s = '';
  wordsOf(c).forEach(o => { const p = C((t - o.t + .02) / .1); if (p <= 0) return;
    const acc = markOf(c, o) === 'accent'; s += `<span style="display:inline-block;margin:0 14px 4px 0;opacity:${p};transform:scale(${1 + .18 * (1 - p)});color:${acc ? V('accent', '#ff2b22') : V('ink', '#fff')}">${o.w}</span>`; });
  if (c.accent) { const p = C((t - c.accent.t + .02) / .12); if (p > 0) s += `<span style="display:inline-block;margin-right:14px;opacity:${p};color:${V('accent', '#ff2b22')};transform:scale(${1 + .2 * (1 - p)})">${String(c.accent.w).toUpperCase()}</span>`; }
  return el(`<div class="abs" style="left:${x}px;top:${y}px;width:${w}px;opacity:${out};font:400 ${fs}px/1.08 '${V('capsFont', 'Marker')}';text-transform:uppercase;transform:rotate(${c.rot ?? -2}deg);
    text-shadow:0 2px 4px rgba(0,0,0,.8),0 4px 22px rgba(0,0,0,.7)">${s}</div>`);
};
CAP.scatter = (t, c) => {              // Pop Culture Hot Take: yellow condensed serif words spread across the frame
  const out = C((c.t1 - t) / .12), ws = wordsOf(c).slice(); if (c.accent) ws.push({ w: c.accent.w, t: c.accent.t, mark: 'accent' });
  const y0 = c.y ?? 380, rr = rnd(Math.round((c.t0 || 0) * 100) + 7); let s = '';
  const n = ws.length, cols = n <= 3 ? n : Math.ceil(n / 2);
  ws.forEach((o, i) => { const p = C((t - o.t + .02) / .1); if (p <= 0) return;
    const row = Math.floor(i / cols), col = i % cols, acc = markOf(c, o) === 'accent' || o.mark === 'accent';
    const fs = (c.size ?? 70) * (acc ? 1.45 : 1), x = 70 + (col + .5) * (940 / cols) + (rr() - .5) * 60, y = y0 + row * (c.size ?? 70) * 1.55 + (rr() - .5) * 24;
    s += `<div class="abs" style="left:${x}px;top:${y}px;transform:translate(-50%,0) scale(${.85 + .15 * back(p)});opacity:${p};white-space:nowrap;
      font:600 ${fs}px/1 '${V('capsFont', 'Caslon Cond')}';color:${V('ink', '#f4d21c')};text-shadow:0 3px 14px rgba(0,0,0,.55)">${o.w}</div>`; });
  return el(`<div class="abs" style="inset:0;opacity:${out}">${s}</div>`);
};
CAP.editorial = (t, c) => {            // Notebook Explainer: heavy black paragraph with highlighter, serif accent, pen circle
  const L = Object.assign({}, window.__LAYOUT || {}); ((window.PLAN && window.PLAN.layout_segments) || []).forEach(sg => { if (t >= sg.t0 && t < sg.t1) Object.assign(L, sg); });
  const side = c.side || L.side || 'right', textLeft = side === 'right';
  const x = c.x ?? (textLeft ? 56 : 610), w = c.w ?? 450, y = c.y ?? ((L.y ?? .45) * 1920 - 270), fs = c.size ?? 72, out = C((c.t1 - t) / .15);
  let s = '';
  wordsOf(c).forEach(o => { const p = eo((t - o.t + .03) / .18); if (p <= 0) return;
    const m = markOf(c, o) || o.mark, txt = o.w;
    if (m === 'accent') { const u = eo((t - o.t - .15) / .4);
      s += `<span style="position:relative;display:inline-block;margin-right:.24em;opacity:${p};transform:translateY(${(1 - p) * 26}px);font:italic 400 ${fs * 1.08}px/1 '${V('accentFont', 'Serif')}';color:${V('accent', '#c96b42')}">${txt}
        <svg style="position:absolute;left:-4%;bottom:-.22em;width:108%;height:.3em;overflow:visible" viewBox="0 0 100 10" preserveAspectRatio="none"><path d="M2 6 C 25 2, 55 9, 98 4" fill="none" stroke="${V('accent', '#c96b42')}" stroke-width="2.4" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - u}"/></svg></span>`;
    } else if (m === 'highlight') { const u = eo((t - o.t - .05) / .3);
      s += `<span style="display:inline-block;margin-right:.24em;opacity:${p};transform:translateY(${(1 - p) * 26}px);padding:0 .08em;background:linear-gradient(${V('highlight', '#f6cd55')},${V('highlight', '#f6cd55')}) no-repeat 0 72%/${u * 100}% 46%">${txt}</span>`;
    } else if (m === 'circle') { const u = eo((t - o.t - .1) / .45);
      s += `<span style="position:relative;display:inline-block;margin-right:.24em;opacity:${p};transform:translateY(${(1 - p) * 26}px)">${txt}
        <svg style="position:absolute;left:-18%;top:-22%;width:136%;height:144%;overflow:visible" viewBox="0 0 100 60" preserveAspectRatio="none"><path d="M50 4 C 90 2, 99 30, 80 50 C 60 62, 15 60, 5 38 C -2 18, 25 3, 58 6" fill="none" stroke="${V('accent', '#c96b42')}" stroke-width="2.2" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - u}"/></svg></span>`;
    } else s += `<span style="display:inline-block;margin-right:.24em;opacity:${p};transform:translateY(${(1 - p) * 26}px)">${txt}</span>`; });
  if (c.accent) { const o = { w: c.accent.w, t: c.accent.t, mark: 'accent' }; const p = eo((t - o.t + .03) / .18), u = eo((t - o.t - .15) / .4);
    if (p > 0) s += `<span style="position:relative;display:inline-block;opacity:${p};transform:translateY(${(1 - p) * 26}px);font:italic 400 ${fs * 1.08}px/1 '${V('accentFont', 'Serif')}';color:${V('accent', '#c96b42')}">${o.w}<svg style="position:absolute;left:-4%;bottom:-.22em;width:108%;height:.3em;overflow:visible" viewBox="0 0 100 10" preserveAspectRatio="none"><path d="M2 6 C 25 2, 55 9, 98 4" fill="none" stroke="${V('accent', '#c96b42')}" stroke-width="2.4" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - u}"/></svg></span>`; }
  const kick = c.kicker ? `<div style="font:500 30px/1.2 '${V('capsFont', 'Inter Tight')}';color:${V('muted', '#8a7d74')};margin-bottom:18px;opacity:${eo((t - c.t0) / .2)}">${c.kicker}</div>` : '';
  return el(`<div class="abs" style="left:${x}px;top:${y}px;width:${w}px;opacity:${out};color:${V('ink', '#191411')};font:800 ${fs}px/1.06 '${V('capsFont', 'Inter Tight')}';letter-spacing:-1px">${kick}${s}</div>`);
};
CAP.script = (t, c) => {               // Velvet Masterclass: small white bold with gold script accent, progressive
  const out = C((c.t1 - t) / .15), y = c.y ?? 1560, fs = c.size ?? 46; let s = '';
  const ws = wordsOf(c).slice(); if (c.accent) ws.push({ w: c.accent.w, t: c.accent.t, mark: 'accent' });
  ws.forEach(o => { const p = C((t - o.t + .03) / .14); if (p <= 0) return; const acc = (markOf(c, o) || o.mark) === 'accent';
    s += acc ? `<span style="display:inline-block;margin:0 10px;opacity:${p};transform:translateY(${(1 - p) * 10}px);font:400 ${fs * 1.45}px/1 '${V('accentFont', 'Playball')}';color:${V('accent', '#e6bf6e')};text-shadow:0 0 18px ${hexA(V('accent', '#e6bf6e'), .45)}">${o.w}</span>`
             : `<span style="display:inline-block;margin:0 7px;opacity:${p};transform:translateY(${(1 - p) * 10}px)">${o.w}</span>`; });
  return el(`<div class="abs" style="left:60px;width:960px;top:${y}px;text-align:center;opacity:${out};font:700 ${fs}px/1.1 '${V('capsFont', 'Inter')}';color:${V('ink', '#fff')};text-shadow:0 2px 14px rgba(0,0,0,.6)">${s}</div>`);
};
CAP.boxed = (t, c) => {                // Neon Podcast: words in black boxes, keyword in an electric-blue box with italic serif
  const out = C((c.t1 - t) / .1), y = c.y ?? 1340, fs = c.size ?? 46; let s = '';
  const ws = wordsOf(c).slice(); if (c.accent) ws.push({ w: c.accent.w, t: c.accent.t, mark: 'accent' });
  ws.forEach(o => { const p = C((t - o.t + .02) / .08); if (p <= 0) return; const acc = (markOf(c, o) || o.mark) === 'accent';
    s += acc ? `<span style="display:inline-block;margin:0 4px;padding:4px 16px 8px;border-radius:10px;background:${V('accent', '#2a4dff')};opacity:${p};transform:scale(${.8 + .2 * back(p)});font:italic 400 ${fs * 1.15}px/1 '${V('accentFont', 'Serif')}';color:#fff;box-shadow:0 0 24px ${hexA(V('accent', '#2a4dff'), .6)}">${o.w}</span>`
             : `<span style="display:inline-block;margin:0 4px;padding:8px 14px;border-radius:10px;background:rgba(0,0,0,.82);opacity:${p}">${o.w}</span>`; });
  return el(`<div class="abs" style="left:60px;width:960px;top:${y}px;text-align:center;opacity:${out};font:700 ${fs}px/1.25 '${V('capsFont', 'Inter')}';color:#fff">${s}</div>`);
};
CAP.paper_tag = (t, c) => {            // Paper Collage: small paper tag, serif words
  const out = C((c.t1 - t) / .15), y = c.y ?? 1530, fs = c.size ?? 46, p0 = back((t - c.t0) / .3); let s = '';
  const ws = wordsOf(c).slice(); if (c.accent) ws.push({ w: c.accent.w, t: c.accent.t, mark: 'accent' });
  ws.forEach(o => { const p = C((t - o.t + .03) / .14); if (p <= 0) return; const acc = (markOf(c, o) || o.mark) === 'accent';
    s += `<span style="display:inline-block;margin:0 8px;opacity:${p};${acc ? `font:700 ${fs * 1.35}px/1 '${V('bigFont', 'Playfair')}';color:${V('ink', '#1f3a6e')}` : ''}">${o.w}</span>`; });
  return el(`<div class="abs" style="left:540px;top:${y}px;transform:translate(-50%,0) rotate(${c.rot ?? -1.5}deg) scale(${.7 + .3 * C(p0)});opacity:${out * C(p0)};max-width:900px;padding:14px 30px 18px;
    background:#fbf8f1;box-shadow:0 8px 20px rgba(60,40,20,.28);font:italic 400 ${fs}px/1.15 '${V('capsFont', 'Garamond')}';color:#3b3328;text-align:center">${s}</div>`);
};
const _caption = caption;
window.caption = caption = function(t, c){
  const st = c.style || (window.PLAN && window.PLAN.caption_style) || 'lit';
  if (st !== 'lit' && CAP[st]) { if (t < c.t0 - .05 || t > c.t1) return null; return CAP[st](t, c); }
  return _caption(t, c);
};

/* ---------------- big-word styles ---------------- */
function slam(t, b){                   // Pop Culture: one huge word at a time, hard swaps with a fast blur-in
  const ws = b.words || [{ w: b.word, t: b.t0 }]; let cur = null, ct = 0;
  ws.forEach((o, i) => { const end = i + 1 < ws.length ? ws[i + 1].t : b.t1; if (t >= o.t && t < end) { cur = o; ct = o.t; } });
  if (!cur || t > b.t1) return null; const k = t - ct, p = C(k / .17);
  const fs = fitSize(cur.w, 980, .44, b.size ?? 260), col = b.color || V('bigColor', V('accent', '#f4d21c'));
  return el(`<div class="abs" style="left:0;width:1080px;top:${(b.y ?? 520) - fs * .5}px;text-align:center;font:700 ${fs}px/1 '${V('bigFont', 'Caslon Cond')}';color:${col};
    filter:blur(${(1 - p) * 9}px);transform:scale(${1.06 - .06 * p});text-shadow:0 6px 30px rgba(0,0,0,.45)">${cur.w}</div>`);
}
function marquee(t, b){                // Neon Podcast: repeated phrase scrolling sideways (neon glow or lime band)
  const p = env(t, b.t0, b.t1, .15, .15); if (p <= 0) return null;
  const hi = b.variant === 'highlight', txt = String(b.word).toUpperCase(), fs = b.size ?? (hi ? 96 : 150);
  const unit = (txt.length * .62 + 1.2) * fs, x = -(((t - b.t0) * (b.speed ?? 260)) % unit) - (hi ? 0 : unit * .4);
  const rep = Array(6).fill(txt).join('&nbsp;&nbsp;');
  if (hi) return el(`<div class="abs" style="left:0;width:1080px;top:${b.y ?? 1180}px;overflow:hidden;opacity:${p}"><div style="white-space:nowrap;transform:translateX(${x}px);
      font:400 ${fs}px/1 '${V('bigFont', 'Archivo Black')}';color:#111"><span style="background:${V('lime', '#c8f03a')};padding:4px 18px">${rep}</span></div></div>`);
  return el(`<div class="abs" style="left:0;width:1080px;top:${b.y ?? 250}px;overflow:hidden;opacity:${p}"><div style="white-space:nowrap;transform:translateX(${x}px);
      font:400 ${fs}px/1 '${V('bigFont', 'Archivo Black')}';color:#7f9bff;letter-spacing:4px;-webkit-text-stroke:2px ${V('glow', '#3d63ff')};
      text-shadow:0 0 6px ${V('glow', '#3d63ff')},0 0 22px ${V('glow', '#3d63ff')},0 0 60px ${hexA(V('glow', '#3d63ff'), .6)}">${rep}</div></div>`);
}
const _big = big;
window.big = big = function(t, b){
  const st = b.style || (window.PLAN && window.PLAN.big_style) || 'gradient';
  if (st === 'marquee') return marquee(t, b);
  if (st === 'slam') return null;      // drawn in the front layer
  const bb = Object.assign({}, b); if (!b.theme && V('bigTheme')) bb.theme = V('bigTheme');
  const e = _big(t, bb); if (e && V('bigFont')) e.style.fontFamily = `'${V('bigFont')}'`; return e;
};

/* ---------------- overlays for speaker shots ---------------- */
function glassCard(t, o){              // Velvet: frosted phone-shaped title card behind the head
  const p = env(t, o.t0, o.t1, .45, .3); if (p <= 0) return null; const k = t - o.t0, rise = (1 - eo(k / .6)) * 120;
  return el(`<div class="abs" style="left:540px;top:${o.y ?? 170}px;transform:translate(-50%,${rise}px);opacity:${p};width:${o.w ?? 470}px;height:${o.h ?? 640}px;border-radius:48px;
    background:linear-gradient(170deg,rgba(255,255,255,.34),rgba(255,255,255,.08) 60%,rgba(255,255,255,.16));border:2px solid rgba(255,255,255,.45);
    box-shadow:0 30px 80px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.6)">
    <div style="position:absolute;left:50%;top:22px;width:120px;height:14px;border-radius:9px;background:rgba(255,255,255,.65);transform:translateX(-50%)"></div>
    <div style="position:absolute;left:0;right:0;top:78px;text-align:center;font:400 34px '${V('accentFont', 'Playball')}';color:rgba(255,255,255,.85);opacity:${eo((k - .3) / .3)}">${o.kicker || 'the'}</div>
    <div style="position:absolute;left:0;right:0;top:120px;text-align:center;font:800 58px/1 '${V('headFont', 'Inter Tight')}';color:#fff;opacity:${eo((k - .45) / .3)}">${o.title || ''}</div>
    <div style="position:absolute;right:26px;top:26px;width:46px;height:46px;border-radius:50%;background:#fff;display:grid;place-items:center;transform:scale(${back((k - .8) / .35)})">
      <svg width="26" height="26" viewBox="0 0 24 24"><path d="M5 12l5 5 9-10" fill="none" stroke="${V('bgAccent', '#871f30')}" stroke-width="3.2"/></svg></div></div>`);
}
function labelChip(t, o){              // small dark label chip with a gold dot
  const p = env(t, o.t0, o.t1, .2, .2); if (p <= 0) return null;
  return el(`<div class="abs" style="left:${(o.x ?? .3) * 1080}px;top:${(o.y ?? .5) * 1920}px;transform:translate(-50%,-50%) scale(${.6 + .4 * back((t - o.t0) / .3)});opacity:${p};
    display:flex;align-items:center;gap:10px;padding:10px 20px;border-radius:99px;background:rgba(10,10,12,.82);font:800 26px '${V('headFont', 'Inter Tight')}';letter-spacing:2px;color:#fff">
    <span style="width:22px;height:22px;border-radius:50%;background:${V('accent', '#e6bf6e')}"></span>${String(o.label).toUpperCase()}</div>`);
}
function phraseChip(t, o){             // Neon: little chip that builds a phrase word by word (top-left)
  if (t < o.t0 || t > o.t1) return null; const ws = o.words || [{ w: o.label, t: o.t0 }];
  const s = ws.filter(x => t >= x.t).map(x => x.w).join(' ');
  return el(`<div class="abs" style="left:${o.x ?? 60}px;top:${o.y ?? 120}px;display:flex;align-items:center;gap:12px;padding:10px 20px;border-radius:99px;background:rgba(20,22,30,.85);
    font:600 28px '${V('capsFont', 'Inter')}';color:#fff;opacity:${env(t, o.t0, o.t1, .15, .15)}"><span style="width:26px;height:26px;border-radius:50%;background:${V('accent', '#2a4dff')}"></span>${s}</div>`);
}
const OVER = { glass_card: glassCard, label_chip: labelChip, phrase_chip: phraseChip };
window.CAP = CAP; window.OVER = OVER;

/* ---------------- template cards ---------------- */
Object.assign(CARDS, {
 blackout(t, c){                       // Midnight: pure black, a few marker words appear in the centre
  const k = t - c.t0, fin = C(k / .35); let s = '';
  (c.words || []).forEach(o => { const p = C((t - o.t + .02) / .12); if (p <= 0) return; const acc = o.mark === 'accent';
    s += `<span style="display:inline-block;margin:0 12px;opacity:${p};color:${acc ? V('accent', '#ff2b22') : V('ink', '#f6efe4')}">${o.w}</span>`; });
  return `<div class="abs" style="inset:0;background:#000"></div><div class="abs" style="left:90px;width:900px;top:${c.y ?? 900}px;text-align:center;opacity:${fin};
    font:400 ${c.size ?? 64}px/1.15 '${V('capsFont', 'Marker')}';text-transform:uppercase">${s}</div>`;
 },
 strip(t, c){                          // Pop: flat colour card, a strip of tiles sliding right-to-left, dark serif words around it
  const k = t - c.t0, col = c.color || V('card', '#cc74e2'), items = c.items || [];
  const tileW = c.tile_w ?? 420, gap = 30, x0 = (c.start_x ?? 560) - (k * (c.speed ?? 420));
  let tiles = '';
  items.forEach((it, i) => { const x = x0 + i * (tileW + gap);
    const inner = it.image ? `<img src="${it.image}" style="width:100%;height:100%;object-fit:cover">`
      : `<div style="width:100%;height:100%;display:grid;place-items:center;background:${it.bg || '#1b1726'};color:${it.color || '#fff'};font:700 ${it.size ?? 64}px/1 '${V('headFont', 'Caslon Cond')}';text-align:center;padding:20px">${it.text || ''}</div>`;
    tiles += `<div class="abs" style="left:${x}px;top:${c.strip_y ?? 760}px;width:${tileW}px;height:${c.tile_h ?? 300}px;overflow:hidden;box-shadow:0 14px 30px rgba(0,0,0,.25)">${inner}</div>`; });
  let ws = '';
  (c.words || []).forEach(o => { const p = C((t - o.t + .02) / .12); if (p <= 0) return;
    ws += `<div class="abs" style="left:${(o.x ?? .5) * 1080}px;top:${(o.y ?? .35) * 1920}px;transform:translate(-50%,0);opacity:${p};white-space:nowrap;font:600 ${o.size ?? 60}px '${V('headFont', 'Caslon Cond')}';color:${c.ink || '#1c1530'}">${o.w}</div>`; });
  return `<div class="abs" style="inset:0;background:${col}"></div>${tiles}${ws}`;
 },
 paper_number(t, c){                   // Paper Collage: big navy serif number/word + paper tags + collage layers
  const k = t - c.t0, P = V('paper', '#e9e0d2'), S = V('sky', '#b9cfe0'), INK = V('ink', '#1f3a6e');
  const sky = eo(k / .4), num = eo((k - .2) / .4), cl = eo((k - .35) / .5), sk = eo((k - .5) / .5), st = eo((k - .75) / .45);
  let val = c.headline || '';
  if (c.to != null) { const q = Math.pow(eo((t - (c.count_from ?? c.t0 + .2)) / ((c.count_to ?? c.t0 + 1) - (c.count_from ?? c.t0 + .2))), 1.3);
    const v = (c.from || 0) + (c.to - (c.from || 0)) * q; val = (c.prefix || '') + fmt(v, c.decimals) + (c.suffix || ''); }
  const fs = fitSize(val, 900, .55, c.size ?? 300), rr = rnd(5);
  let clouds = ''; for (let i = 0; i < 5; i++) { const cx = (rr() * 1200 - 60 + k * (12 + rr() * 18)) % 1240 - 80, cy = 380 + rr() * 520, s = .6 + rr() * .7;
    clouds += `<g transform="translate(${cx} ${cy}) scale(${s})" opacity="${cl}"><ellipse cx="0" cy="0" rx="90" ry="40" fill="#fff"/><ellipse cx="-55" cy="12" rx="60" ry="30" fill="#f7f7f7"/><ellipse cx="60" cy="10" rx="70" ry="32" fill="#f3f3f3"/><ellipse cx="10" cy="-26" rx="55" ry="38" fill="#fff"/></g>`; }
  let sky_ = ''; const rb = rnd(11); let x = 40; while (x < 1040) { const w = 40 + rb() * 70, h = 120 + rb() * 300;
    const shade = ['#6d4a33', '#8a5e3f', '#a87650', '#5a3d2b', '#93684a'][Math.floor(rb() * 5)]; const wcl = Math.min(w, 1040 - x);
    sky_ += `<rect x="${x}" y="${1440 - h}" width="${wcl - 4}" height="${h}" fill="${shade}"/>`;
    for (let wy = 1440 - h + 14; wy < 1430; wy += 22) for (let wx = x + 6; wx < x + wcl - 12; wx += 14) if (rb() > .5) sky_ += `<rect x="${wx}" y="${wy}" width="5" height="9" fill="#e8c48a" opacity=".7"/>`;
    x += w; }
  return `<div class="abs" style="inset:0;background:${P}"></div>
    <div class="abs" style="inset:0;background-image:radial-gradient(rgba(120,90,60,.07) 1px,transparent 1.4px);background-size:7px 7px"></div>
    <div class="abs" style="left:40px;right:40px;top:${60 + (1 - sky) * 60}px;height:1380px;opacity:${sky};background:linear-gradient(180deg,${S},#dfe9f0);box-shadow:0 10px 26px rgba(60,40,20,.25)"></div>
    <svg class="abs" width="1080" height="1920" style="left:0;top:0">${clouds}<g transform="translate(0 ${(1 - sk) * 420})" opacity="${sk}">${sky_}</g></svg>
    <div class="abs" style="left:0;width:1080px;top:${(c.y ?? 300)}px;text-align:center;opacity:${num};transform:translateY(${(1 - num) * 30}px);font:700 ${fs}px/1 '${V('bigFont', 'Playfair')}';color:${INK};
      text-shadow:0 4px 0 rgba(255,255,255,.25)">${val}</div>
    ${c.kicker ? `<div class="abs" style="left:${(c.kicker_x ?? .66) * 1080}px;top:${(c.y ?? 300) - 50}px;transform:rotate(-2deg) scale(${back((k - .45) / .35)});padding:8px 20px;background:#fbf8f1;box-shadow:0 6px 14px rgba(60,40,20,.25);font:italic 400 40px '${V('capsFont', 'Garamond')}';color:#3b3328">${c.kicker}</div>` : ''}
    ${c.sub ? `<div class="abs" style="left:540px;top:${(c.y ?? 300) + fs * 1.1}px;transform:translateX(-50%) rotate(1deg);opacity:${eo((t - (c.sub_at ?? c.t0 + .7)) / .3)};padding:8px 22px;background:#fbf8f1;box-shadow:0 6px 14px rgba(60,40,20,.25);font:italic 400 42px '${V('capsFont', 'Garamond')}';color:#3b3328;white-space:nowrap">${c.sub}</div>` : ''}
    <div class="abs" style="left:40px;right:40px;top:${1420 + (1 - st) * 300}px;height:330px;opacity:${st};background:repeating-linear-gradient(90deg,#7b6553 0 60px,#9b8372 60px 130px,#6a5444 130px 170px);
      clip-path:polygon(0 6%,8% 0,20% 5%,33% 1%,47% 6%,60% 0,74% 5%,88% 1%,100% 5%,100% 100%,0 100%);filter:sepia(.4)"></div>`;
 },
 map_route(t, c){                      // Paper Collage: vintage map, dashed route drawing between two pins
  const k = t - c.t0, INK = V('ink', '#1f3a6e'), m = eo(k / .4), r = eo((k - .5) / (c.route_s ?? 1.4));
  const a = c.from || { x: .25, y: .62, label: 'A' }, b = c.to || { x: .75, y: .45, label: 'B' };
  const ax = a.x * 1080, ay = a.y * 1920, bx = b.x * 1080, by = b.y * 1920, mx = (ax + bx) / 2, my = Math.min(ay, by) - 220;
  const rr = rnd(3); let roads = ''; for (let i = 0; i < 14; i++) roads += `<path d="M${rr() * 1080} ${300 + rr() * 1400} Q ${rr() * 1080} ${300 + rr() * 1400} ${rr() * 1080} ${300 + rr() * 1400}" stroke="#c9a77c" stroke-width="${2 + rr() * 3}" fill="none" opacity=".7"/>`;
  return `<div class="abs" style="inset:0;background:${V('paper', '#e9e0d2')}"></div>
    <div class="abs" style="left:60px;right:60px;top:${240 + (1 - m) * 40}px;height:1500px;opacity:${m};background:#eadfc6;box-shadow:0 12px 30px rgba(60,40,20,.3);overflow:hidden">
      <svg width="960" height="1500" viewBox="60 240 960 1500"><path d="M60 1100 C 300 1000, 420 1250, 640 1180 S 900 1300, 1020 1240 L1020 1740 L60 1740 Z" fill="#a9c7d8" opacity=".85"/>
      <path d="M60 520 C 220 600, 380 460, 560 560 S 860 470, 1020 560 L1020 240 L60 240 Z" fill="#a9c7d8" opacity=".6"/>${roads}
      <g stroke="#d8c8a8" stroke-width="1">${Array.from({ length: 12 }, (_, i) => `<line x1="${60 + i * 90}" y1="240" x2="${60 + i * 90}" y2="1740"/><line x1="60" y1="${240 + i * 130}" x2="1020" y2="${240 + i * 130}"/>`).join('')}</g></svg></div>
    <svg class="abs" width="1080" height="1920" style="left:0;top:0"><defs><mask id="rm"><path d="M${ax} ${ay} Q ${mx} ${my} ${bx} ${by}" fill="none" stroke="#fff" stroke-width="20" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - r}"/></mask></defs>
      <path d="M${ax} ${ay} Q ${mx} ${my} ${bx} ${by}" fill="none" stroke="${INK}" stroke-width="7" stroke-dasharray="18 14" mask="url(#rm)"/>
      ${[a, b].map((p, i) => { const s = back((k - .3 - i * (c.route_s ?? 1.4)) / .35); return `<g transform="translate(${p.x * 1080} ${p.y * 1920}) scale(${s})"><path d="M0 0 C -26 -34, -26 -70, 0 -78 C 26 -70, 26 -34, 0 0 Z" fill="${INK}"/><circle cx="0" cy="-52" r="10" fill="#fff"/></g>
        <g opacity="${C(s)}"><rect x="${p.x * 1080 - 110}" y="${p.y * 1920 + 14}" width="220" height="50" rx="25" fill="${INK}"/><text x="${p.x * 1080}" y="${p.y * 1920 + 48}" text-anchor="middle" font-family="Inter Tight" font-weight="800" font-size="26" fill="#fff">${p.label}</text></g>`; }).join('')}</svg>
    ${c.headline ? headline(t, c.headline, c.head_at ?? c.t0 + .2, c.y ?? 90, 'navy', 200).replace('class="headline"', `class="headline" data-x="1"`).replace(/drop-shadow\([^)]*\)/, '').replace("font-size:", `font-family:'${V('bigFont', 'Playfair')}';font-weight:700;font-size:`) : ''}`;
 },
 isotype(t, c){                        // Paper Collage: grid of little figures appearing in waves + big number
  const k = t - c.t0, n = c.count ?? 60, cols = c.cols ?? 10, INK = V('ink', '#1f3a6e'); let s = '';
  for (let i = 0; i < n; i++) { const r = Math.floor(i / cols), q = i % cols, p = back((k - .5 - (r * .06 + q * .02)) / .3); if (p <= 0) continue;
    const x = 150 + q * (780 / (cols - 1)), y = 900 + r * 120;
    s += `<g transform="translate(${x} ${y}) scale(${p})"><circle cx="0" cy="-34" r="13" fill="#5b4636"/><path d="M-16 -16 L16 -16 L12 22 L4 22 L4 44 L-4 44 L-4 22 L-12 22 Z" fill="#7a5d47"/></g>`; }
  return `<div class="abs" style="inset:0;background:${V('paper', '#e9e0d2')}"></div><svg class="abs" width="1080" height="1920" style="left:0;top:0">${s}</svg>
    <div class="abs" style="left:0;width:1080px;top:${c.y ?? 340}px;text-align:center;opacity:${eo((k - .2) / .4)};font:700 ${fitSize(c.headline || '', 900, .55, 260)}px/1 '${V('bigFont', 'Playfair')}';color:${INK}">${c.headline || ''}</div>
    ${c.kicker ? `<div class="abs" style="left:${.66 * 1080}px;top:${(c.y ?? 340) - 50}px;transform:rotate(-2deg) scale(${back((k - .45) / .35)});padding:8px 20px;background:#fbf8f1;box-shadow:0 6px 14px rgba(60,40,20,.25);font:italic 400 40px '${V('capsFont', 'Garamond')}';color:#3b3328">${c.kicker}</div>` : ''}
    ${c.label ? `<div class="abs" style="left:0;width:1080px;top:1720px;text-align:center;font:800 28px '${V('headFont', 'Inter Tight')}';letter-spacing:4px;color:#3b3328;opacity:${eo((k - 1) / .3)}">${c.label}</div>` : ''}`;
 },
 newspaper(t, c){                      // Paper Collage: newspaper drops in, stamp slams on
  const k = t - c.t0, d = eo(k / .45), st = C((t - (c.stamp_at ?? c.t0 + 1.1)) / .15), INK = V('ink', '#1f3a6e');
  const rr = rnd(9); let lines = ''; for (let col = 0; col < 3; col++) for (let i = 0; i < 22; i++) lines += `<rect x="${110 + col * 290}" y="${760 + i * 32}" width="${220 + rr() * 40}" height="10" fill="#7a7266" opacity=".55"/>`;
  return `<div class="abs" style="inset:0;background:${V('paper', '#e9e0d2')}"></div>
    <div class="abs" style="left:80px;top:${380 + (1 - d) * 200}px;width:920px;height:1180px;transform:rotate(${-2 + (1 - d) * 6}deg);opacity:${d};background:#f3efe6;box-shadow:0 20px 40px rgba(50,35,20,.35)">
      <div style="text-align:center;margin-top:50px;font:800 76px '${V('bigFont', 'Playfair')}';color:#2a2621">${c.headline || ''}</div>
      <div style="text-align:center;margin-top:8px;font:italic 400 30px '${V('capsFont', 'Garamond')}';color:#4a443b">${c.sub || ''}</div>
      <div style="height:3px;background:#2a2621;margin:22px 60px 0"></div></div>
    <svg class="abs" width="1080" height="1920" style="left:0;top:${(1 - d) * 200}px;opacity:${d}">${lines}</svg>
    ${st > 0 ? `<div class="abs" style="left:560px;top:1320px;transform:translate(-50%,-50%) rotate(-12deg) scale(${1 + 1.2 * (1 - st)});opacity:${st};padding:14px 40px;border:8px solid ${INK};border-radius:14px;font:800 92px '${V('headFont', 'Inter Tight')}';letter-spacing:6px;color:${INK};background:rgba(255,255,255,.35)">${c.stamp || 'DONE'}</div>` : ''}`;
 },
 bars(t, c){                           // Paper Collage: bars rising with labels
  const k = t - c.t0, items = c.items || [], INK = V('ink', '#1f3a6e'), max = Math.max(1, ...items.map(i => i.value || 0)); let s = '';
  const bw = Math.min(200, 760 / Math.max(1, items.length) - 40);
  items.forEach((it, i) => { const p = eo((k - .4 - i * .25) / .6), h = 900 * (it.value / max) * p, x = 160 + i * (bw + 40);
    s += `<rect x="${x}" y="${1600 - h}" width="${bw}" height="${h}" fill="${it.color || ['#7a5d47', '#9b8372', INK][i % 3]}"/>
      <text x="${x + bw / 2}" y="${1650}" text-anchor="middle" font-family="Garamond" font-style="italic" font-size="38" fill="#3b3328">${it.label || ''}</text>
      <text x="${x + bw / 2}" y="${1585 - h}" text-anchor="middle" font-family="Inter Tight" font-weight="800" font-size="34" fill="${INK}" opacity="${p}">${it.text || ''}</text>`; });
  return `<div class="abs" style="inset:0;background:${V('paper', '#e9e0d2')}"></div><svg class="abs" width="1080" height="1920" style="left:0;top:0"><line x1="120" y1="1600" x2="960" y2="1600" stroke="#3b3328" stroke-width="3"/>${s}</svg>
    <div class="abs" style="left:0;width:1080px;top:${c.y ?? 260}px;text-align:center;opacity:${eo((k - .1) / .4)};font:700 ${fitSize(c.headline || '', 900, .55, 220)}px/1 '${V('bigFont', 'Playfair')}';color:${INK}">${c.headline || ''}</div>`;
 },
 graph(t, c){                          // Velvet: black card, glowing red line graph drawing up, glass icon tile
  const k = t - c.t0, g = eo((k - .2) / (c.draw_s ?? 1.2)), col = c.color || '#ff2b3a';
  const pts = c.points || [[.05, .35], [.2, .45], [.32, .38], [.48, .58], [.6, .52], [.78, .74], [.95, .9]];
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0] * 1080} ${1920 * (1 - p[1]) - 200}`).join(' ');
  return `<div class="abs" style="inset:0;background:radial-gradient(ellipse at 50% 40%,#1a0508,#000 70%)"></div>
    <svg class="abs" width="1080" height="1920" style="left:0;top:0;filter:drop-shadow(0 0 14px ${col}) drop-shadow(0 0 34px ${col})"><path d="${d}" fill="none" stroke="${col}" stroke-width="7" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - g}"/></svg>
    <div class="abs" style="left:540px;top:${c.tile_y ?? 820}px;width:200px;height:200px;transform:translate(-50%,-50%) scale(${back((k - .1) / .4)});border-radius:44px;
      background:linear-gradient(160deg,rgba(255,255,255,.18),rgba(255,255,255,.04));border:2px solid rgba(255,255,255,.3);box-shadow:0 0 40px rgba(255,40,60,.35);display:grid;place-items:center">
      <svg width="90" height="90" viewBox="0 0 24 24" style="transform:rotate(${-45 + 90 * eo((k - .3) / .5)}deg)"><path d="M5 12h12M12 5l7 7-7 7" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/></svg></div>
    ${c.kicker ? `<div class="abs" style="left:0;width:1080px;top:${(c.tile_y ?? 820) + 150}px;text-align:center;font:700 40px '${V('capsFont', 'Inter')}';color:#fff;opacity:${eo((k - .4) / .3)}">${c.kicker}</div>` : ''}
    ${c.accent ? `<div class="abs" style="left:0;width:1080px;top:${(c.tile_y ?? 820) + 210}px;text-align:center;font:400 84px '${V('accentFont', 'Playball')}';color:${V('accent', '#e6bf6e')};opacity:${eo((t - (c.accent_at ?? c.t0 + .9)) / .3)}">${c.accent}</div>` : ''}`;
 },
 orbit_chips(t, c){                    // Velvet: warm plate in the centre with UI chips appearing around it
  const k = t - c.t0, chips = c.chips || ['Welcome', 'Excited', 'Sharing', 'Build', 'Success'];
  let s = ''; chips.forEach((ch, i) => { const a = -Math.PI / 2 + i * 2 * Math.PI / chips.length + k * .15, p = back((k - .5 - i * .18) / .35); if (p <= 0) return;
    const x = 540 + 330 * Math.cos(a), y = 960 + 300 * Math.sin(a), hot = c.hot === i;
    s += `<div class="abs" style="left:${x}px;top:${y}px;transform:translate(-50%,-50%) scale(${p});padding:12px 26px;border-radius:99px;background:${hot ? 'rgba(15,15,18,.9)' : 'rgba(255,255,255,.92)'};
      color:${hot ? '#fff' : '#3a2a20'};font:700 30px '${V('headFont', 'Inter Tight')}';box-shadow:0 10px 24px rgba(60,30,10,.25);display:flex;gap:10px;align-items:center">${hot ? `<span style="width:20px;height:20px;border-radius:50%;background:${V('accent', '#e6bf6e')}"></span>` : ''}${ch}</div>`; });
  return `<div class="abs" style="inset:0;background:radial-gradient(ellipse at 50% 50%,${c.color || '#d9bd84'},#9b7a4c 85%)"></div>
    <div class="abs" style="left:540px;top:960px;width:${360 + 20 * Math.sin(k * 2)}px;aspect-ratio:1;transform:translate(-50%,-50%) scale(${.9 + .1 * eo(k / .5)});border-radius:50%;
      background:radial-gradient(circle at 40% 35%,#fff6e0,#e8cf9e 45%,#b8925c);box-shadow:0 30px 60px rgba(80,40,10,.35),inset 0 -14px 30px rgba(120,70,20,.25)"></div>${s}
    ${c.kicker ? `<div class="abs" style="left:0;width:1080px;top:${c.y ?? 400}px;text-align:center;font:500 36px '${V('capsFont', 'Inter')}';color:#5a4126;opacity:${eo((k - .1) / .3)}">${c.kicker}</div>` : ''}
    ${c.headline ? `<div class="abs" style="left:0;width:1080px;top:${(c.y ?? 400) + 50}px;text-align:center;font:400 76px '${V('accentFont', 'Playball')}';color:#e07a1f;opacity:${eo((k - .3) / .3)}">${c.headline}</div>` : ''}`;
 }
});

/* ---------------- render (theme vars + new layers) ---------------- */
function moved(e,item,t){
  if (!e || (!item.motion_keys && !item.measure_motion)) return e;
  const wrapper=document.createElement('div');
  wrapper.className='abs';
  Object.assign(wrapper.style,{inset:'0',transformOrigin:'0 0'});
  wrapper.appendChild(e);
  if (item.measure_motion) wrapper.dataset.measureMotion='1';
  const keys=item.motion_keys;
  if (!Array.isArray(keys) || keys.length<2) return wrapper;
  const f=C((t-item.t0)/Math.max(.001,item.t1-item.t0));
  let i=1;
  while(i<keys.length-1 && keys[i].u<f) i++;
  const a=keys[i-1], b=keys[i];
  const k=C((f-a.u)/(b.u-a.u));
  const mix=field=>a[field]+k*(b[field]-a[field]);
  wrapper.style.transform='translate('+mix('x')+'px,'+mix('y')+'px) rotate('+mix('angle')+'rad) scale('+mix('scale')+')';
  return wrapper;
}
window.render = render = function(plan, t, layer){
  window.PLAN = plan; window.__THEME = plan.theme || {}; window.__LAYOUT = plan.layout || {};
  const st = document.getElementById('stage'); st.innerHTML = '';
  const add = (e,item) => { if (e) st.appendChild(item ? moved(e,item,t) : e) };
  const overlayAt = o => add(OVER[o.type] ? OVER[o.type](t, o) : overlay(t, o),o);
  const inCard = (plan.cards || []).some(c => t >= c.t0 && t <= c.t1);
  const bigs = plan.big || [], style = b => b.style || plan.big_style || 'gradient';
  if (layer === 'back') { if (inCard) return;
    (plan.orbits || []).forEach(o => add(orbits(t, o),o));
    (plan.overlays || []).filter(o => o.layer === 'back').forEach(overlayAt);
    bigs.filter(b => style(b) !== 'slam' && !(style(b) === 'marquee' && b.variant === 'highlight')).forEach(b => add(big(t, b),b));
  } else {
    (plan.cards || []).forEach(c => add(card(t, c),c));
    window.__INCARD = inCard;
    if (inCard) {                       // optional: stickers + captions that stay on top of full-screen cards
      (plan.overlays || []).filter(o => o.over_cards && o.layer !== 'back').forEach(overlayAt);
      if (plan.captions_over_cards) (plan.captions || []).forEach(c => add(caption(t, c)));
      return; }
    (plan.spoons || []).forEach(s => add(spoon(t, s),s));
    (plan.meters || []).forEach(m => add(meter(t, m),m));
    (plan.chips || []).forEach(c => add(chip(t, c),c));
    (plan.overlays || []).filter(o => o.layer !== 'back').forEach(overlayAt);
    bigs.filter(b => style(b) === 'slam').forEach(b => add(slam(t, b),b));
    bigs.filter(b => style(b) === 'marquee' && b.variant === 'highlight').forEach(b => add(marquee(t, b),b));
    (plan.captions || []).forEach(c => add(caption(t, c)));
  }
};
})();
