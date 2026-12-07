/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit "Split Screen" module: speaker on the bottom half (done by the compositor), and on the top half
   (0-960 px) b-roll, drawn graphics or big text. Captions sit on the seam.
   - CAP.seam: 1-3 words at a time, clean medium sans, white on a black box, centred on the seam.
   - Top-half graphics (o.y / o.h are fractions of the TOP HALF): app_window (title bar + terminal | table | image |
     list body), flow (chips joined by a dotted line with diamond nodes), counter (big number counting up),
     headline (big text, words land one by one, a keyword gets a sweeping highlight box). */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const bk = x => { x = cl(x); const s = 1.5; return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
const mk = h => { const d = document.createElement('div'); d.innerHTML = h.trim(); return d.firstChild; };
const TOP = 960, UI = () => V('uiFont', 'Inter Tight'), MONO = "'Space Grotesk'", GOOD = () => V('good', '#3fd07a'), BAD = () => V('bad', '#ff5252'), ACC = () => V('accent', '#ffffff');
const fade = (t, o, a = .22, b = .22) => cl(Math.min((t - o.t0) / a, (o.t1 - t) / b));
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');

/* ---------- seam captions ---------- */
function groups(c){
  const ws = (c.words || []).slice().sort((a, b) => a.t - b.t), out = []; let cur = [];
  ws.forEach(o => { const prev = cur[cur.length - 1], chars = cur.reduce((n, x) => n + String(x.w).length + 1, 0);
    if (cur.length && (cur.length >= (c.max_words ?? 3) || chars + String(o.w).length > (c.max_chars ?? 18) || /[.,?!:;]$/.test(prev.w) || o.t - prev.t > .6 || o.cut)) { out.push(cur); cur = []; }
    cur.push(o); });
  if (cur.length) out.push(cur); return out;
}
window.CAP.seam = (t, c) => {
  const gs = groups(c); let gi = -1; gs.forEach((g, i) => { if (t >= g[0].t - .03) gi = i; });
  if (gi < 0) return null; const g = gs[gi], end = gi + 1 < gs.length ? gs[gi + 1][0].t - .03 : c.t1; if (t > end) return null;
  const e = bk((t - g[0].t + .03) / .16), hot = (c.accent_words || []).map(s => s.toLowerCase());
  const words = g.map(o => { const on = t >= o.t - .03, h = hot.includes(String(o.w).toLowerCase().replace(/[^a-z0-9']/g, ''));
    return `<span style="visibility:${on ? 'visible' : 'hidden'};${h ? `color:${c.accent_color || V('accent', '#ffd400')}` : ''}">${esc(o.w)}</span>`; }).join(' ');
  return mk(`<div class="abs" style="left:0;width:1080px;top:${c.y ?? TOP}px;display:flex;justify-content:center;transform:translateY(-50%) scale(${(.85 + .15 * e).toFixed(3)});opacity:${cl(e * 2)}">
    <div style="padding:10px 26px 14px;border-radius:14px;background:${c.box || 'rgba(0,0,0,.86)'};font:600 ${c.size ?? 58}px/1.1 '${V('seamFont', 'Inter Tight')}';color:#fff;letter-spacing:-.01em;white-space:nowrap;box-shadow:0 6px 20px rgba(0,0,0,.35)">${words}</div></div>`);
};

/* ---------- app window (top half) ---------- */
function chrome(o, inner, hgt){
  const e = eo((o.__t - o.t0) / .3), f = fade(o.__t, o), w = o.w ?? 940, y = (o.y ?? (1 - (o.h ?? .62)) / 2 - .03) * TOP;
  return mk(`<div class="abs" style="left:${540 - w / 2}px;top:${y}px;width:${w}px;opacity:${f};transform:translateY(${(1 - e) * 40}px) scale(${.96 + .04 * e});transform-origin:50% 0;
    border-radius:26px;background:${o.bg || '#141416'};border:1.5px solid rgba(255,255,255,.1);box-shadow:0 24px 50px rgba(0,0,0,.5);overflow:hidden">
    <div style="height:58px;display:flex;align-items:center;gap:12px;padding:0 24px;border-bottom:1px solid rgba(255,255,255,.07)">
      <i style="width:16px;height:16px;border-radius:50%;background:#ff5f57"></i><i style="width:16px;height:16px;border-radius:50%;background:#febc2e"></i><i style="width:16px;height:16px;border-radius:50%;background:#28c840"></i>
      <span style="flex:1;text-align:center;font:500 26px '${UI()}';color:rgba(255,255,255,.55);margin-right:76px">${esc(o.title || '')}</span></div>
    <div style="position:relative;height:${hgt}px">${inner}</div></div>`);
}
const BODY = {
  terminal(t, o){                            // lines type in; status words (PASS / OK / FAIL) light up on the right
    const L = o.lines || []; let s = '';
    L.forEach(l => { const k = t - l.t; if (k < 0) return; const txt = String(l.text || ''), n = l.prompt ? Math.floor(cl(k / (txt.length * .035)) * txt.length) : txt.length;
      const st = l.status && k > (l.prompt ? txt.length * .035 : 0) + .25 ? `<span style="color:${/fail|error/i.test(l.status) ? BAD() : GOOD()};font-weight:700">${esc(l.status)}</span>` : '';
      s += `<div style="display:flex;justify-content:space-between;opacity:${eo(k / .15)}"><span>${l.prompt ? `<span style="color:${GOOD()}">$ </span>` : ''}${esc(txt.slice(0, n))}</span>${st}</div>`; });
    return `<div style="padding:26px 34px;font:500 34px/1.55 ${MONO};color:#e9e9ee">${s}</div>`;
  },
  table(t, o){                               // comparison: header row + rows appearing on their words
    const cols = o.cols || []; let s = `<div style="display:grid;grid-template-columns:1.1fr ${cols.map(() => '1fr').join(' ')};padding:18px 34px;font:600 26px '${UI()}';letter-spacing:.08em;color:rgba(255,255,255,.45)"><span></span>${cols.map(c => `<span style="text-align:center">${esc(c)}</span>`).join('')}</div>`;
    (o.rows || []).forEach(r => { const k = t - r.t; if (k < 0) return; const e = eo(k / .25);
      s += `<div style="display:grid;grid-template-columns:1.1fr ${cols.map(() => '1fr').join(' ')};padding:18px 34px;border-top:1px solid rgba(255,255,255,.07);opacity:${e};transform:translateY(${(1 - e) * 16}px);font:500 34px '${UI()}';color:rgba(255,255,255,.6)">
        <span>${esc(r.label)}</span>${(r.values || []).map(v => `<span style="text-align:center;font-weight:700;color:${r.color || GOOD()}">${esc(v)}</span>`).join('')}</div>`; });
    return s;
  },
  image(t, o){                               // screenshot or photo inside the window, slow push, optional highlight box
    const k = cl((t - o.t0) / Math.max(1, o.t1 - o.t0)), z = 1 + (o.zoom ?? .06) * k;
    let hl = ''; if (o.highlight) { const H = o.highlight, p = eo((t - H.t) / .35);
      hl = `<div style="position:absolute;left:${H.x * 100}%;top:${H.y * 100}%;width:${H.w * 100 * p}%;height:${H.h * 100}%;background:${H.color || 'rgba(255,212,0,.35)'};border:3px solid ${H.border || '#ffd400'};border-radius:6px;opacity:${p > 0 ? 1 : 0}"></div>`; }
    return `<div style="position:absolute;inset:0;overflow:hidden"><img src="${o.src}" style="width:100%;height:100%;object-fit:${o.fit || 'cover'};transform:scale(${z});transform-origin:${o.origin || '50% 30%'}">${hl}</div>`;
  },
  list(t, o){                                // rows with a coloured dot, a label and a value; a counter can follow
    let s = ''; (o.items || []).forEach((it, i) => { const k = t - it.t; if (k < 0) return; const e = eo(k / .22);
      s += `<div style="display:flex;align-items:center;gap:22px;padding:16px 34px;opacity:${e};transform:translateX(${(1 - e) * -30}px);font:600 36px '${UI()}';color:#fff">
        <i style="width:34px;height:34px;border-radius:50%;background:${it.color || ['#ff9f0a', '#64d2ff', '#bf5af2', '#30d158', '#ff375f', '#5e5ce6'][i % 6]}"></i><span style="flex:1">${esc(it.text)}</span><span style="color:rgba(255,255,255,.5)">${esc(it.value || '')}</span></div>`; });
    return `<div style="padding-top:10px">${s}</div>`;
  }
};
window.OVER.app_window = (t, o) => { if (fade(t, o) <= 0) return null; o.__t = t; const f = BODY[o.body || 'terminal'];
  return chrome(o, f ? f(t, o) : '', (o.h ?? .62) * TOP - 58); };

/* ---------- flow: chips joined by a dotted line with diamond nodes ---------- */
window.OVER.flow = (t, o) => {
  const f = fade(t, o); if (f <= 0) return null; const items = o.items || [], gap = o.gap ?? 150, y0 = (o.y ?? .1) * TOP, w = o.w ?? 860;
  let s = '';
  items.forEach((it, i) => { const k = t - it.t; if (k < 0) return; const e = bk(k / .3), y = y0 + i * gap;
    if (i) { const p = eo(k / .25), ya = y0 + (i - 1) * gap + 100, yb = ya + (gap - 100) * p;
      s += `<svg class="abs" style="left:530px;top:${ya}px" width="20" height="${gap}"><line x1="10" y1="0" x2="10" y2="${yb - ya}" stroke="#fff" stroke-width="3" stroke-dasharray="3 9" stroke-linecap="round"/>
        ${[.25, .5, .75].map(q => q * (gap - 100) < yb - ya ? `<rect x="5" y="${q * (gap - 100) - 5}" width="10" height="10" fill="#fff" transform="rotate(45 10 ${q * (gap - 100)})"/>` : '').join('')}</svg>`; }
    s += `<div class="abs" style="left:${540 - w / 2}px;top:${y}px;width:${w}px;height:100px;border-radius:24px;display:flex;align-items:center;gap:24px;padding:0 26px;
      background:${it.hot ? (it.color || '#1f6f3a') : '#1a1a1d'};border:1.5px solid rgba(255,255,255,${it.hot ? .25 : .1});transform:scale(${(.9 + .1 * e).toFixed(3)});opacity:${cl(e * 1.5)}">
      <span style="width:64px;height:64px;border-radius:50%;display:grid;place-items:center;background:${it.icon_bg || 'rgba(255,255,255,.12)'};font:800 28px '${UI()}';color:#fff">${esc(it.icon || '')}</span>
      <span style="display:flex;flex-direction:column"><b style="font:700 38px '${UI()}';color:#fff">${esc(it.title)}</b>${it.sub ? `<span style="font:500 26px '${UI()}';color:rgba(255,255,255,.55)">${esc(it.sub)}</span>` : ''}</span>
      ${it.left || it.right ? `<span style="margin-left:auto;display:flex;gap:14px;font:600 26px '${UI()}';color:rgba(255,255,255,.6)">${it.left ? `<span style="padding:8px 16px;border-radius:99px;background:rgba(255,255,255,.08)">${esc(it.left)}</span>` : ''}${it.right ? `<span style="padding:8px 16px;border-radius:99px;background:rgba(255,255,255,.08)">${esc(it.right)}</span>` : ''}</span>` : ''}</div>`; });
  return mk(`<div class="abs" style="inset:0;opacity:${f}">${s}</div>`);
};

/* ---------- counter: big number counting to a value ---------- */
window.OVER.counter = (t, o) => {
  const f = fade(t, o); if (f <= 0) return null; const k = eo((t - (o.count_at ?? o.t0)) / (o.count_s ?? 1.1)), v = (o.from ?? 0) + ((o.to ?? 100) - (o.from ?? 0)) * k;
  const num = (o.decimals ? v.toFixed(o.decimals) : Math.round(v).toLocaleString('en-US'));
  return mk(`<div class="abs" style="left:0;width:1080px;top:${(o.y ?? .3) * TOP}px;text-align:center;opacity:${f}">
    <div style="font:800 ${o.size ?? 220}px/1 '${UI()}';letter-spacing:-.04em;color:${o.color || '#fff'};font-variant-numeric:tabular-nums">${esc(o.prefix || '')}${num}${esc(o.suffix || '')}</div>
    ${o.label ? `<div style="margin-top:18px;font:500 40px '${UI()}';color:rgba(255,255,255,.6)">${esc(o.label)}</div>` : ''}</div>`);
};

/* ---------- headline: big text in the top half, words land one by one, a keyword gets a sweeping box ---------- */
window.OVER.headline = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const ws = o.words || [], hot = (o.hot || '').toLowerCase();
  const txt = ws.map(w => w.w).join(' '), fs = Math.min(o.size ?? 150, 2700 / Math.max(8, txt.length));
  const words = ws.map(w => { const k = t - w.t; if (k < -.02) return `<span style="visibility:hidden">${esc(w.w)}</span>`; const e = bk(k / .22);
    const h = String(w.w).toLowerCase().replace(/[^a-z0-9]/g, '') === hot.replace(/[^a-z0-9]/g, ''), p = eo((k - .15) / .3);
    return `<span style="position:relative;display:inline-block;transform:translateY(${(1 - e) * 40}px);opacity:${cl(e * 2)};${h && p > .85 ? `color:${o.hot_ink || '#000'}` : ''}">
      ${h ? `<i style="position:absolute;left:-.08em;right:-.08em;top:.08em;bottom:.02em;background:${o.hot_bg || '#fff'};transform:scaleX(${p});transform-origin:0 50%;z-index:-1"></i>` : ''}${esc(w.w)}</span>`; }).join(' ');
  return mk(`<div class="abs" style="left:70px;width:940px;top:${(o.y ?? .5) * TOP}px;transform:translateY(-50%);text-align:${o.align || 'center'};opacity:${f};isolation:isolate;
    font:800 ${fs}px/1.02 '${V('headFont', 'Inter Tight')}';letter-spacing:-.035em;color:${o.color || '#fff'}">${words}</div>`);
};
})();
