/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit "Vox Explainer" module: a voiceover-led paper collage.
   CARDS.vox = one full-screen collage scene: aged paper, then elements that arrive on their words and drift in 2.5D:
     {kind: 'photo'  (polaroid, red pin, optional handwritten caption) | 'clip' (torn-edge halftone photo) |
            'cutout' (transparent PNG with a white sticker edge, halftone) | 'paper' (torn coloured backdrop) |
            'plate' (title block: words in yellow / white on maroon) | 'circle_word' (big word on a disc) |
            'magnifier' (lens revealing src) | 'tv' (retro TV showing src) | 'string' (red string between two pins),
      t, x, y (centre, 0-1), w (px), rot, depth (parallax 0-1), enter: 'pop'|'slide_left'|'slide_right'|'drop', src, text...}
   Scene fields: paper ('#e8dcc6'), push (zoom over the scene, .06), jitter (stop-motion, true), ink_out (ink-blot exit).
   CAP.vox = lowercase italic serif caption, soft glow, one keyword turns yellow. */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const bk = x => { x = cl(x); const s = 1.7; return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
const mk = h => { const d = document.createElement('div'); d.innerHTML = h.trim(); return d.firstChild; };
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
const hash = (s, i = 0) => { let h = 2166136261 ^ i; for (const ch of String(s)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return ((h >>> 0) % 10000) / 10000; };
const YEL = () => V('voxYellow', '#f2c230'), MAROON = () => V('voxPlate', '#5a2a22'), ROSE = () => V('voxRose', '#b98a80'), RED = () => V('voxRed', '#c8201e');
const SERIF = () => V('voxSerif', 'DM Serif'), SANS = () => V('voxSans', 'Jost');
function plateSize(e, ws){                       // fit the longest line inside ~880 px
  const lines = []; ws.forEach((w, i) => { if (!i || w.br) lines.push(''); lines[lines.length - 1] += (lines[lines.length - 1] ? ' ' : '') + w.w; });
  const longest = Math.max(...lines.map(l => l.length)); return Math.min(e.size ?? 120, 880 / (.56 * Math.max(3, longest)));
}

function torn(seed, n = 26, a = 2.2){            // jagged clip-path polygon for torn paper
  const p = [], side = (from, to, fix, vert) => { for (let i = 0; i <= n; i++) { const q = from + (to - from) * i / n, j = (hash(seed, p.length) - .5) * a;
    p.push(vert ? `${fix + j}% ${q}%` : `${q}% ${fix + j}%`); } };
  side(0, 100, 1.2, false); side(0, 100, 98.8, true); side(100, 0, 98.8, false); side(100, 0, 1.2, true);
  return `polygon(${p.join(',')})`;
}
const HALFTONE = 'grayscale(1) contrast(1.35) brightness(1.05)';
const STICKER = 'drop-shadow(5px 0 0 #fff) drop-shadow(-5px 0 0 #fff) drop-shadow(0 5px 0 #fff) drop-shadow(0 -5px 0 #fff) drop-shadow(0 16px 18px rgba(40,25,10,.4))';

function paperBg(c){
  const col = c.paper || V('voxPaper', '#e8dcc6');
  return `<div class="abs" style="inset:0;background:${col}"></div>
    <svg class="abs" width="1080" height="1920" style="left:0;top:0;opacity:.55"><filter id="pn"><feTurbulence type="fractalNoise" baseFrequency=".012 .02" numOctaves="4" seed="${Math.round(hash(c.t0) * 90)}"/><feColorMatrix values="0 0 0 0 .45  0 0 0 0 .33  0 0 0 0 .2  0 0 0 .55 0"/></filter><rect width="1080" height="1920" filter="url(#pn)"/></svg>
    <svg class="abs" width="1080" height="1920" style="left:0;top:0;opacity:.35;mix-blend-mode:multiply"><filter id="pf"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="7"/><feColorMatrix values="0 0 0 0 .5  0 0 0 0 .42  0 0 0 0 .32  0 0 0 .5 0"/></filter><rect width="1080" height="1920" filter="url(#pf)"/></svg>
    ${c.grid === false ? '' : `<div class="abs" style="inset:0;background-image:linear-gradient(rgba(120,90,60,.13) 1.5px,transparent 1.5px),linear-gradient(90deg,rgba(120,90,60,.13) 1.5px,transparent 1.5px);background-size:72px 72px"></div>`}
    <div class="abs" style="left:-5%;top:${30 + hash(c.t0, 3) * 30}%;width:110%;height:3px;background:linear-gradient(90deg,transparent,rgba(255,255,255,.5),rgba(90,60,30,.25),transparent);transform:rotate(${(hash(c.t0, 4) - .5) * 4}deg)"></div>
    <div class="abs" style="inset:0;background:radial-gradient(ellipse at 50% 46%,transparent 52%,rgba(60,35,15,.45))"></div>`;
}

function enterOf(e, k){
  const p = e.enter === 'pop' || !e.enter ? bk(k / .32) : eo(k / .42);
  if (e.enter === 'slide_left') return { tx: (1 - p) * -900, ty: 0, s: 1, o: cl(k / .1) };
  if (e.enter === 'slide_right') return { tx: (1 - p) * 900, ty: 0, s: 1, o: cl(k / .1) };
  if (e.enter === 'drop') return { tx: 0, ty: (1 - p) * -500, s: 1, o: cl(k / .1) };
  return { tx: 0, ty: 0, s: .4 + .6 * p, o: cl(k / .08) };
}
const EL = {
  photo(e){ return `<div style="background:#f7f4ec;padding:18px 18px 70px;box-shadow:0 18px 30px rgba(40,25,10,.35)">
      <img src="${e.src}" style="display:block;width:${e.w}px;height:${Math.round(e.w * (e.aspect ?? .82))}px;object-fit:cover;filter:${e.color ? 'sepia(.35)' : HALFTONE + ' sepia(.25)'}">
      ${e.text ? `<div style="position:absolute;left:0;right:0;bottom:14px;text-align:center;font:600 36px 'Caveat';color:#3b2a1c">${esc(e.text)}</div>` : ''}
      <div style="position:absolute;left:50%;top:-14px;width:34px;height:34px;margin-left:-17px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#ff7a6a,${RED()} 60%,#7a0d0b);box-shadow:0 6px 8px rgba(0,0,0,.35)"></div></div>`; },
  clip(e){ return `<img src="${e.src}" style="display:block;width:${e.w}px;height:${Math.round(e.w * (e.aspect ?? .7))}px;object-fit:cover;clip-path:${torn(e.src + e.t, 22, 2.6)};filter:${HALFTONE} sepia(.2) drop-shadow(0 14px 16px rgba(40,25,10,.35))">`; },
  cutout(e){ return `<img src="${e.src}" style="display:block;width:${e.w}px;filter:${e.color ? '' : HALFTONE} ${STICKER}">`; },
  paper(e){ return `<div style="width:${e.w}px;height:${e.h ?? e.w * 1.1}px;background:${e.color || ROSE()};clip-path:${torn('p' + e.t + e.x, 30, 2.4)};box-shadow:inset 0 0 60px rgba(60,30,20,.25)"></div>`; },
  plate(e, t){ const ws = e.words || [{ w: e.text, t: e.t }];
    return `<div style="padding:22px 46px 30px;background:${e.color || MAROON()};box-shadow:0 14px 26px rgba(30,15,8,.4);${e.dotted ? 'outline:4px dotted rgba(255,255,255,.75);outline-offset:14px;' : ''}">
      <div style="font:800 ${plateSize(e, ws)}px/1.02 '${SANS()}';letter-spacing:-.02em;white-space:nowrap;text-align:center">${ws.map((w, i) => { const k = t - w.t;
        return `${w.br && i ? '<br>' : (i ? ' ' : '')}<span style="display:inline-block;opacity:${k < 0 ? 0 : 1};transform:scale(${k < 0 ? .6 : (.7 + .3 * bk(k / .22)).toFixed(3)});color:${w.yellow ? YEL() : (w.color || '#f4efe4')}">${esc(w.w)}</span>`; }).join('')}</div></div>`; },
  circle_word(e, t){ const k = t - e.t;
    return `<div style="width:${e.w}px;height:${e.w}px;border-radius:50%;background:radial-gradient(circle at 45% 40%,${e.color || '#8a4d44'},#5b2c26);display:grid;place-items:center;box-shadow:0 18px 40px rgba(40,20,10,.35)">
      <div style="text-align:center;font:800 ${e.size ?? 110}px/0.95 '${SANS()}';letter-spacing:-.02em"><div style="color:#1d140e">${esc(e.small || '')}</div>
      <div style="color:${YEL()};opacity:${cl((k - .35) / .15)};transform:scale(${(.6 + .4 * bk((k - .35) / .3)).toFixed(3)})">${esc(e.text)}</div></div></div>`; },
  magnifier(e, t){ const k = t - e.t, z = 1.6 + .4 * eo(k / 1.5), r = e.w / 2;
    return `<div style="position:relative;width:${e.w}px;height:${e.w}px">
      <div style="position:absolute;inset:0;border-radius:50%;overflow:hidden;box-shadow:inset 0 0 40px rgba(0,0,0,.35)"><img src="${e.src}" style="width:100%;height:100%;object-fit:cover;transform:scale(${z.toFixed(3)});filter:sepia(.35) contrast(1.05)"></div>
      <div style="position:absolute;inset:-18px;border-radius:50%;border:18px solid #2b2b2b;box-shadow:0 0 0 4px #777 inset,0 20px 30px rgba(0,0,0,.4)"></div>
      <div style="position:absolute;left:${r * 1.55}px;top:${r * 1.55}px;width:${r * .9}px;height:44px;border-radius:20px;background:linear-gradient(#3a3a3a,#111);transform:rotate(45deg);transform-origin:0 50%"></div></div>`; },
  tv(e){ return `<div style="position:relative;width:${e.w - 210}px;padding:36px 170px 40px 40px;background:linear-gradient(#6b4a2f,#4a3220);border-radius:36px;box-shadow:0 24px 40px rgba(30,15,5,.45)">
      <div style="position:relative;height:${Math.round((e.w - 210) * .72)}px;border-radius:40px/30px;overflow:hidden;background:#111;box-shadow:inset 0 0 50px rgba(0,0,0,.8)">
        <img src="${e.src}" style="width:100%;height:100%;object-fit:cover;filter:sepia(.3) saturate(.8) contrast(1.1)">
        <div style="position:absolute;inset:0;background:repeating-linear-gradient(0deg,rgba(0,0,0,.22) 0 3px,transparent 3px 6px)"></div></div>
      <div style="position:absolute;right:46px;top:60px;width:84px;height:84px;border-radius:50%;background:radial-gradient(#ccc,#666)"></div>
      <div style="position:absolute;right:46px;top:180px;width:84px;height:84px;border-radius:50%;background:radial-gradient(#ccc,#666)"></div></div>`; }
};
Object.assign(CARDS, {
  vox(t, c){
    const k0 = t - c.t0, L = Math.max(.5, c.t1 - c.t0), push = 1 + (c.push ?? .06) * cl(k0 / L);
    const tq = c.jitter === false ? t : Math.floor(t * 12) / 12;                    // stop-motion: 12 fps positions
    const items = (c.items || []).map((e, i) => ({ ...e, __i: i }));
    let html = '', pins = {};
    items.filter(e => e.kind !== 'string').forEach(e => {
      const k = t - (e.t ?? c.t0); if (k < 0) return;
      const en = enterOf(e, k), dep = e.depth ?? .5, drift = (tq - c.t0) * (12 + 30 * dep) * (e.dir ?? (e.__i % 2 ? -1 : 1));
      const jx = c.jitter === false ? 0 : (hash(e.__i, Math.floor(t * 12)) - .5) * 3, jy = c.jitter === false ? 0 : (hash(e.__i + 9, Math.floor(t * 12)) - .5) * 3;
      const x = (e.x ?? .5) * 1080 + en.tx + drift + jx, y = (e.y ?? .5) * 1920 + en.ty + jy;
      if (e.id) pins[e.id] = [x, y - (e.kind === 'photo' ? (e.w * (e.aspect ?? .82) + 88) / 2 - 3 : 0)];
      const out = c.items_out_at && t > c.items_out_at ? cl(1 - (t - c.items_out_at) / .25) : 1;
      html += `<div class="abs" style="left:${x}px;top:${y}px;transform:translate(-50%,-50%) rotate(${e.rot ?? 0}deg) scale(${(en.s * (e.scale ?? 1)).toFixed(3)});opacity:${(en.o * out).toFixed(3)};z-index:${e.z ?? (e.kind === 'paper' ? 0 : 2)}">${EL[e.kind] ? EL[e.kind](e, t) : ''}</div>`;
    });
    items.filter(e => e.kind === 'string').forEach(e => {                          // red string drawn between two pins
      const a = pins[e.from], b = pins[e.to], k = t - e.t; if (!a || !b || k < 0) return; const p = eo(k / .5);
      const mx = (a[0] + b[0]) / 2, my = Math.max(a[1], b[1]) + 60;
      html += `<svg class="abs" width="1080" height="1920" style="left:0;top:0;z-index:3"><path d="M${a[0]} ${a[1]} Q${mx} ${my} ${b[0]} ${b[1]}" fill="none" stroke="${RED()}" stroke-width="5" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - p}"/></svg>`;
    });
    let circ = '';                                                                      // hand-drawn red ellipse (around a plate / word)
    (c.circles || []).forEach(o => { const k = t - o.t; if (k < 0) return; const p = eo(k / .45);
      circ += `<svg class="abs" width="${o.w}" height="${o.h}" style="left:${o.x * 1080 - o.w / 2}px;top:${o.y * 1920 - o.h / 2}px;overflow:visible;z-index:4"><path d="M${o.w * .1} ${o.h * .55} C ${o.w * .1} ${o.h * .05}, ${o.w * .95} ${o.h * .02}, ${o.w * .96} ${o.h * .5} S ${o.w * .2} ${o.h * 1.05}, ${o.w * .06} ${o.h * .45} S ${o.w * .5} ${o.h * .02}, ${o.w * .8} ${o.h * .12}" fill="none" stroke="${RED()}" stroke-width="7" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - p}"/></svg>`; });
    let ink = '';                                                                       // ink-blot exit: splats grow and swallow the frame
    if (c.ink_out) { const k = (t - (c.t1 - (c.ink_s ?? .5))) / (c.ink_s ?? .5);
      if (k > 0) ink = `<svg class="abs" width="1080" height="1920" style="left:0;top:0;z-index:9">${Array.from({ length: 14 }, (_, i) => { const r = eo(k * 1.15 - hash(i, 5) * .3) * (260 + hash(i, 6) * 520);
        return r > 0 ? `<circle cx="${hash(i, 1) * 1080}" cy="${hash(i, 2) * 1920}" r="${r.toFixed(0)}" fill="#120c08"/>` : ''; }).join('')}</svg>`; }
    return `<div class="abs" style="inset:0;transform:scale(${push.toFixed(4)});transform-origin:50% 46%">${paperBg(c)}${html}${circ}</div>${ink}
      <div class="abs" style="inset:0;background:radial-gradient(ellipse at 50% 48%,transparent 58%,rgba(30,18,8,.5));pointer-events:none"></div>`;
  }
});

window.CAP.vox = (t, c) => {
  const ws = c.words || []; let shown = ws.filter(w => t >= w.t - .02); if (!shown.length) return null;
  const out = cl((c.t1 + .05 - t) / .2), hl = (c.accent_words || []).map(s => s.toLowerCase());
  const html = ws.map(w => { const k = t - w.t; const on = k >= -.02, e = eo(k / .25), y = hl.includes(String(w.w).toLowerCase().replace(/[^a-z0-9']/g, ''));
    const hl2 = y ? `background:linear-gradient(transparent 52%,${YEL()}cc 52%,${YEL()}cc 92%,transparent 92%);padding:0 .08em;` : '';
    return `<span style="display:inline-block;visibility:${on ? 'visible' : 'hidden'};opacity:${e.toFixed(3)};filter:blur(${((1 - e) * 6).toFixed(1)}px);color:${c.ink || V('voxInk', '#2a1b11')};${hl2}">${esc(String(w.w).toLowerCase())}</span>`; }).join(' ');
  return mk(`<div class="abs" style="left:60px;width:960px;top:${c.y ?? 1380}px;transform:translateY(-50%);text-align:center;opacity:${out};
    font:italic 400 ${c.size ?? 92}px/1.12 '${SERIF()}';letter-spacing:-.01em;text-shadow:0 1px 0 rgba(255,250,235,.5)">${html}</div>`);
};
})();
