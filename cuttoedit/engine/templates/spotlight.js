/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit "Lime Spotlight" module - dark, warm talking-head reels with one huge lime keyword per line.
   Type: small white Inter Tight words sandwiching ONE heavy Inter Display keyword in lime.
   - CAP.lime       caption: small white words above/below one huge lime hero word (c.hero = the word, or the longest).
   - strike         a word that gets a red hand-drawn scribble through it, then (optional) the replacement in lime.
   - timeline       a sliding track of steps or years; the current one lights up lime as time passes.
   - verdict        a neon card with a green tick ("yes") or a red cross ("no") and a short label.
   Reuse from other modules: ring + glass_pill (label on the ring), warn (red glass pop-ups), viewfinder, giant_word.
   Spotlight on black = plan.shrink [{shape:'cutout', scale:1, bg:'#0b0806', glow:'#f7ae1d'}]. */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const bk = x => { x = cl(x); const s = 1.7; return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
const mk = h => { const d = document.createElement('div'); d.innerHTML = h.trim(); return d.firstChild; };
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
const fade = (t, o, a = .2, b = .2) => cl(Math.min((t - o.t0) / a, (o.t1 - t) / b));
const LIME = () => V('lime', '#DCF953'), RED = () => V('limeRed', '#FF3B30'), INK = () => V('ink', '#FFFFFF');
const HEAVY = () => V('limeHeavy', 'Inter Display'), SANS = () => V('limeSans', 'Inter Tight');
const SH = '0 3px 6px rgba(0,0,0,.55),0 6px 26px rgba(0,0,0,.55)';
const norm = s => String(s || '').toLowerCase().replace(/[^a-z0-9']/g, '');

/* caption: [small words] / HERO / [small words]; each word pops in on its own time */
window.CAP.lime = (t, c) => {
  const ws = c.words || []; if (!ws.length || t < (c.t0 ?? ws[0].t) - .02) return null;
  const want = (c.hero ? [].concat(c.hero) : []).map(norm);
  let hi = ws.findIndex(w => want.includes(norm(w.w)));
  if (hi < 0) hi = ws.reduce((b, w, i) => (String(w.w).length > String(ws[b].w).length ? i : b), 0);
  let hj = hi; while (hj + 1 < ws.length && want.includes(norm(ws[hj + 1].w))) hj++;      // multi-word hero ("two days")
  const out = cl((c.t1 - t) / .08);
  const small = arr => arr.map(w => { const p = cl((t - w.t + .03) / .1); if (p <= 0) return '';
    return `<span style="display:inline-block;margin:0 .16em;opacity:${p};transform:translateY(${(1 - eo(p)) * 10}px)">${esc(w.w)}</span>`; }).join('');
  const heroWords = ws.slice(hi, hj + 1), ht = heroWords[0].t, p = cl((t - ht + .03) / .14);
  const heroTxt = heroWords.map(w => w.w).join(' ').replace(/[,.;:!?]+$/, '');
  const fs = Math.min(c.size ?? 190, 960 / (.56 * Math.max(3, heroTxt.length)));
  const hero = p > 0 ? `<div style="font:900 ${fs}px/.86 '${HEAVY()}';letter-spacing:-.055em;color:${c.accent || LIME()};text-transform:${c.upper === false ? 'none' : 'uppercase'};
    transform:scale(${(.78 + .22 * bk(p)).toFixed(3)});opacity:${cl(p * 2)};margin:.04em 0 .02em">${esc(heroTxt)}</div>` : `<div style="height:${fs * .86}px"></div>`;
  const before = small(ws.slice(0, hi)), after = small(ws.slice(hj + 1)), sfs = c.small_size ?? 54;
  return mk(`<div class="abs" style="left:60px;width:960px;top:${c.y ?? 1340}px;text-align:center;opacity:${out};
    font:700 ${sfs}px/1.1 '${SANS()}';letter-spacing:-.015em;color:${c.ink || INK()};text-shadow:${SH}">
    ${before ? `<div>${before}</div>` : ''}${hero}${after ? `<div>${after}</div>` : ''}</div>`);
};

/* a word struck through with a red hand-drawn scribble, then the replacement in lime */
window.OVER.strike = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const k = t - o.t0, w = String(o.text || '');
  const fs = Math.min(o.size ?? 150, 960 / (.56 * Math.max(3, w.length))), e = bk(k / .25);
  const p = eo((k - (o.strike_at ?? .35)) / .3), W = Math.min(980, w.length * fs * .58), H = fs;
  const wob = [0, 1, 2, 3, 4, 5, 6].map(i => `${(i / 6 * W).toFixed(0)},${(H * .52 + Math.sin(i * 2.3 + 1) * H * .06).toFixed(0)}`).join(' ');
  const rep = o.replace ? eo((k - (o.replace_at ?? .8)) / .3) : 0;
  return mk(`<div class="abs" style="left:0;width:1080px;top:${(o.y ?? .18) * 1920}px;text-align:center;opacity:${f}">
    <div style="position:relative;display:inline-block;transform:scale(${(.85 + .15 * e).toFixed(3)});opacity:${cl(e * 2)}">
      <div style="font:900 ${fs}px/1 '${HEAVY()}';letter-spacing:-.05em;color:${o.color || INK()};text-transform:uppercase;text-shadow:${SH};opacity:${(1 - .35 * p).toFixed(3)}">${esc(w)}</div>
      <svg class="abs" style="left:50%;top:0;transform:translateX(-50%);overflow:visible" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
        <polyline points="${wob}" fill="none" stroke="${RED()}" stroke-width="${Math.max(10, fs * .11)}" stroke-linecap="round" stroke-linejoin="round"
          pathLength="1" stroke-dasharray="1" stroke-dashoffset="${(1 - p).toFixed(3)}" style="filter:drop-shadow(0 3px 6px rgba(0,0,0,.45))"/></svg></div>
    ${o.replace && rep > 0 ? `<div style="margin-top:${Math.round(fs * .05)}px;font:900 ${Math.round(fs * (o.replace_scale ?? .9))}px/1 '${HEAVY()}';letter-spacing:-.05em;color:${LIME()};
      text-transform:uppercase;text-shadow:${SH};opacity:${rep};transform:translateY(${(1 - rep) * 30}px)">${esc(o.replace)}</div>` : ''}</div>`);
};

/* sliding steps / years: the track moves so the current item sits in the centre and lights up */
window.OVER.timeline = (t, o) => {
  const f = fade(t, o, .2, .2); if (f <= 0) return null; const items = o.items || [], n = items.length; if (!n) return null;
  const k = t - o.t0, span = (o.t1 - o.t0) / n, gap = o.gap ?? 330;
  const at = (o.at || []).length ? o.at : items.map((_, i) => o.t0 + i * span);
  let cur = 0, prog = 0; at.forEach((a, i) => { if (t >= a) { cur = i; prog = eo((t - a) / .45); } });
  const pos = (cur - 1 + prog) * gap;
  const dots = items.map((it, i) => { const on = i <= cur, now = i === cur, x = 540 + i * gap - pos;
    const lab = typeof it === 'string' ? it : it.label, sub = typeof it === 'string' ? '' : it.sub || '';
    return `<div class="abs" style="left:${x}px;top:0;transform:translateX(-50%);text-align:center;width:${gap - 20}px">
      <div style="margin:0 auto;width:${now ? 34 : 22}px;height:${now ? 34 : 22}px;margin-top:${now ? 0 : 6}px;border-radius:50%;background:${on ? LIME() : 'rgba(255,255,255,.35)'};
        box-shadow:${now ? `0 0 26px ${LIME()},0 0 60px ${LIME()}88` : 'none'}"></div>
      <div style="margin-top:22px;font:900 ${now ? 86 : 62}px/1 '${HEAVY()}';letter-spacing:-.04em;color:${now ? LIME() : 'rgba(255,255,255,.55)'};text-shadow:${SH}">${esc(lab)}</div>
      ${sub ? `<div style="margin-top:10px;font:600 34px/1.15 '${SANS()}';color:rgba(255,255,255,${now ? .95 : .5})">${esc(sub)}</div>` : ''}</div>`; }).join('');
  return mk(`<div class="abs" style="left:0;top:${(o.y ?? .14) * 1920}px;width:1080px;height:260px;opacity:${f};
    -webkit-mask-image:linear-gradient(90deg,transparent,#000 18%,#000 82%,transparent)">
    <div class="abs" style="left:0;right:0;top:16px;height:3px;background:rgba(255,255,255,.3)"></div>${dots}</div>`);
};

/* verdict card: neon green tick / red cross + label */
window.OVER.verdict = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const k = t - o.t0, e = bk(k / .32), yes = (o.kind || 'yes') !== 'no';
  const col = o.color || (yes ? V('limeGreen', '#2BFF6A') : RED()), d = eo((k - .15) / .3);
  const icon = yes ? `<path d="M14 33 L27 46 L52 18" fill="none" stroke="${col}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - d}"/>`
                   : `<path d="M17 17 L47 47 M47 17 L17 47" fill="none" stroke="${col}" stroke-width="7" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - d}"/>`;
  return mk(`<div class="abs" style="left:${(o.x ?? .5) * 1080}px;top:${(o.y ?? .3) * 1920}px;transform:translate(-50%,-50%) scale(${e.toFixed(3)}) rotate(${o.tilt ?? -2}deg);opacity:${f}">
    <div style="display:flex;align-items:center;gap:26px;padding:24px 44px 24px 26px;border-radius:30px;background:rgba(10,10,10,.78);border:2.5px solid ${col};
      box-shadow:0 0 34px ${col}99,0 0 90px ${col}44,inset 0 0 24px ${col}22;backdrop-filter:blur(10px);white-space:nowrap">
      <svg width="86" height="86" viewBox="0 0 64 64" style="filter:drop-shadow(0 0 8px ${col})"><circle cx="32" cy="32" r="29" fill="none" stroke="${col}" stroke-width="3.5" opacity=".7"/>${icon}</svg>
      <span style="font:800 ${o.size ?? 60}px/1 '${SANS()}';letter-spacing:-.02em;color:#fff">${esc(o.text || '')}</span></div></div>`);
};
})();
