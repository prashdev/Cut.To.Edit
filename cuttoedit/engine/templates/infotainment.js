/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit "Infotainment" module - explainer reels: real footage + a presenter cut-out + editorial titles.
   Type: heavy Inter Display (cream) paired with an Instrument Serif italic line (yellow or coral), tight tracking.
   - CAP.info         clean sentence-case subtitle (Inter Tight 650, cream), 1-2 lines, fixed baseline.
   - info_title       "THIS / well?", "35 / feet deep", "your city?" (inline) - big word + italic line.
   - giant_word       one huge word across the middle of the footage ("groundwater").
   - big_number       counts up to a figure with an italic unit ("1,00,000 / litres per hour").
   - info_board       deep-teal backdrop (layer back) with a title and up to two photos (rounded) or a figure.
   - compare_glasses  two equal glasses with different particle density + labels (water quality, A vs B).
   - torn_header      a band of footage/colour with a torn bottom edge and a title over it.
   - logo_badge       a round white badge with a logo/photo that pops in on its spoken name.
   - comment_bubble   a white pill with a coral chat icon ("Comment your city") near the chest.
   - pointer          a hand-drawn coral arrow that draws itself towards a real feature.
   - qmarks           question marks popping beside the head on a question beat. */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const bk = x => { x = cl(x); const s = 1.7; return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
const mk = h => { const d = document.createElement('div'); d.innerHTML = h.trim(); return d.firstChild; };
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
const fade = (t, o, a = .22, b = .2) => cl(Math.min((t - o.t0) / a, (o.t1 - t) / b));
const CREAM = () => V('infoCream', '#FFF8E7'), YELLOW = () => V('infoYellow', '#FFE55B'), CORAL = () => V('infoCoral', '#FF5440');
const TEAL = () => V('infoTeal', '#1E484C'), WATER = () => V('infoWater', '#56C9D0'), CLAY = () => V('infoClay', '#B87755');
const DISPLAY = () => V('infoDisplay', 'Inter Display'), SERIF = () => V('infoSerif', 'Serif'), SANS = () => V('infoSans', 'Inter Tight');
const SH = '0 4px 18px rgba(0,0,0,.45),0 2px 4px rgba(0,0,0,.35)';
const src = s => { s = String(s || ''); return /^(media:|file:|data:image\/)/.test(s) || /^[a-z0-9_./-]+\.(png|jpe?g|webp|svg)$/i.test(s) ? s : ''; };
const accentOf = o => o.italic_color === 'coral' ? CORAL() : o.italic_color === 'yellow' ? YELLOW() : (o.italic_color || YELLOW());

/* big word + italic line; returns inner HTML so boards can reuse it */
function titleHTML(t, o, k){
  const big = esc(o.big ?? o.text ?? ''), it = esc(o.italic ?? ''), fs = o.size ?? 170, ifs = Math.round(fs * (o.italic_scale ?? .78));
  const e1 = eo(k / .22), e2 = eo((k - (o.italic_delay ?? .12)) / .3);
  const bigSpan = `<span style="display:inline-block;font:850 ${fs}px/.9 '${DISPLAY()}';letter-spacing:-.045em;color:${o.color || CREAM()};
      transform:translateY(${(1 - e1) * 18}px);opacity:${e1.toFixed(3)};text-shadow:${SH}">${big}</span>`;
  const itSpan = it ? `<span style="display:inline-block;font:italic 400 ${ifs}px/1 '${SERIF()}';letter-spacing:-.01em;color:${accentOf(o)};
      clip-path:inset(-20% ${((1 - e2) * 100).toFixed(1)}% -30% -5%);text-shadow:${SH}">${it}</span>` : '';
  if ((o.layout || 'stack') === 'inline') return `<div style="white-space:nowrap">${bigSpan} ${itSpan}</div>`;
  const indent = o.align === 'center' ? 0 : (o.indent ?? Math.round(fs * .55));
  return `<div>${bigSpan}</div>${it ? `<div style="margin-top:${-Math.round(fs * .06)}px;padding-left:${indent}px;white-space:nowrap">${itSpan}</div>` : ''}`;
}

window.OVER.info_title = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const k = t - o.t0, al = o.align || 'left';
  const x = (o.x ?? (al === 'center' ? .5 : .065)) * 1080, y = (o.y ?? .05) * 1920;
  return mk(`<div class="abs" style="left:${al === 'center' ? 0 : x}px;${al === 'center' ? 'width:1080px;text-align:center;' : ''}top:${y}px;opacity:${f}">${titleHTML(t, o, k)}</div>`);
};

window.OVER.giant_word = (t, o) => {
  const f = fade(t, o, .01, .15); if (f <= 0) return null; const e = eo((t - o.t0) / .25), w = String(o.text || '');
  const fs = Math.min(o.size ?? 190, 1000 / (.56 * Math.max(4, w.length)));
  return mk(`<div class="abs" style="left:0;width:1080px;top:${(o.y ?? .5) * 1920}px;transform:translateY(-50%) scale(${(1.06 - .06 * e).toFixed(3)});
    text-align:center;opacity:${(f * e).toFixed(3)};font:850 ${fs}px/1 '${DISPLAY()}';letter-spacing:-.05em;color:${o.color || CREAM()};
    text-shadow:0 6px 28px rgba(0,0,0,.55)">${esc(w)}</div>`);
};

window.OVER.big_number = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const k = t - o.t0, p = eo(k / (o.count ?? .9));
  const target = Number(String(o.value).replace(/[^0-9.]/g, '')) || 0, dec = (String(o.value).split('.')[1] || '').length;
  const cur = target * p, loc = o.indian ? 'en-IN' : 'en-US';
  const txt = (o.prefix || '') + cur.toLocaleString(loc, { minimumFractionDigits: dec, maximumFractionDigits: dec }) + (o.suffix || '');
  const fs = Math.min(o.size ?? 170, 960 / (.58 * Math.max(4, txt.length)));
  return mk(`<div class="abs" style="left:0;width:1080px;top:${(o.y ?? .1) * 1920}px;text-align:center;opacity:${f}">
    <div style="font:850 ${fs}px/.95 '${DISPLAY()}';letter-spacing:-.045em;color:${o.color || CREAM()};text-shadow:${SH};font-variant-numeric:tabular-nums">${esc(txt)}</div>
    ${o.unit ? `<div style="margin-top:-${Math.round(fs * .1)}px;padding-left:${Math.round(fs * .9)}px;font:italic 400 ${Math.round(fs * .5)}px/1 '${SERIF()}';color:${accentOf({ italic_color: o.unit_color || 'coral' })};
      clip-path:inset(-20% ${((1 - eo((k - .5) / .4)) * 100).toFixed(1)}% -30% -5%);text-shadow:${SH}">${esc(o.unit)}</div>` : ''}</div>`);
};

/* deep-teal board behind the presenter: put it on layer 'back' (or use it with plan.shrink cutout) */
window.OVER.info_board = (t, o) => {
  const f = fade(t, o, .15, .15); if (f <= 0) return null; const k = t - o.t0;
  const imgs = (o.images || []).map(src).filter(Boolean).slice(0, 2);
  const photos = imgs.map((s, i) => { const e = bk((k - .15 - i * .18) / .35);
    return `<div style="width:${imgs.length > 1 ? 450 : 800}px;height:${imgs.length > 1 ? 380 : 520}px;border-radius:22px;overflow:hidden;
      box-shadow:0 18px 40px rgba(0,0,0,.35);transform:translateY(${(1 - e) * 40}px) scale(${(.92 + .08 * e).toFixed(3)});opacity:${cl(e * 2)}">
      <img src="${esc(s)}" style="width:100%;height:100%;object-fit:cover"></div>`; }).join('');
  const fig = o.figure ? `<div style="margin-top:46px;font:850 ${o.figure_size ?? 120}px/1 '${DISPLAY()}';letter-spacing:-.04em;color:${WATER()}">${esc(o.figure)}</div>` : '';
  const note = o.note ? `<div style="margin-top:26px;font:650 44px/1.2 '${SANS()}';color:${CREAM()};opacity:.92">${esc(o.note)}</div>` : '';
  return mk(`<div class="abs" style="inset:0;opacity:${f};background:radial-gradient(120% 80% at 50% 30%,${V('infoTealLight', '#24585D')} 0%,${TEAL()} 55%,#14302F 100%)">
    ${o.big || o.text ? `<div class="abs" style="left:${o.align === 'center' ? 0 : 70}px;${o.align === 'center' ? 'width:1080px;text-align:center;' : ''}top:${(o.title_y ?? .06) * 1920}px">${titleHTML(t, { size: 160, italic_color: 'coral', ...o }, k)}</div>` : ''}
    <div class="abs" style="left:0;width:1080px;top:${(o.content_y ?? .27) * 1920}px;display:flex;flex-direction:column;align-items:center">
      <div style="display:flex;gap:26px;justify-content:center">${photos}</div>${fig}${note}</div></div>`);
};

window.OVER.compare_glasses = (t, o) => {
  const f = fade(t, o, .2, .2); if (f <= 0) return null; const k = t - o.t0;
  const glass = (side, i) => { const e = bk((k - .2 - i * .2) / .4), n = Math.round(side.dots ?? (i ? 8 : 26)); let dots = '';
    for (let j = 0; j < n; j++) { const a = Math.sin(j * 12.9898 + i * 78.233) * 43758.5453, r1 = a - Math.floor(a), b = Math.sin(j * 4.1414 + i * 1.7) * 9631.7, r2 = b - Math.floor(b);
      const bob = Math.sin(t * 1.6 + j) * 6; dots += `<div class="abs" style="left:${30 + r1 * 230}px;top:${110 + r2 * 250 + bob}px;width:12px;height:12px;border-radius:50%;background:${side.dot || '#F4D88A'};opacity:${cl((k - .5 - j * .02) / .2)}"></div>`; }
    return `<div style="display:flex;flex-direction:column;align-items:center;transform:translateY(${(1 - e) * 50}px);opacity:${cl(e * 2)}">
      <div style="position:relative;width:290px;height:400px;border:6px solid rgba(255,255,255,.75);border-top:none;border-radius:0 0 46px 46px;overflow:hidden;background:rgba(255,255,255,.06)">
        <div class="abs" style="left:0;right:0;bottom:0;height:${(side.level ?? .78) * 100}%;background:linear-gradient(${WATER()}cc,${WATER()}88)"></div>${dots}</div>
      <div style="margin-top:30px;font:700 44px/1.1 '${SANS()}';color:${side.color || (i ? V('infoMint', '#BCE7D1') : CREAM())}">${esc(side.label || '')}</div></div>`; };
  const L = o.left || { label: 'More per litre' }, R = o.right || { label: 'Fewer per litre', dots: 8 };
  return mk(`<div class="abs" style="left:0;width:1080px;top:${(o.y ?? .34) * 1920}px;display:flex;justify-content:center;gap:90px;opacity:${f}">${glass(L, 0)}${glass(R, 1)}</div>`);
};

function tornPath(seed, n = 34, amp = 22){
  let pts = ['0% 0%', '100% 0%']; let s = seed * 9301 + 49297;
  for (let i = n; i >= 0; i--) { s = (s * 9301 + 49297) % 233280; const r = s / 233280; pts.push(`${(i / n * 100).toFixed(2)}% calc(100% - ${(r * amp).toFixed(1)}px)`); }
  return `polygon(${pts.join(',')})`;
}
window.OVER.torn_header = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const k = t - o.t0, e = eo(k / .3), h = (o.height ?? .62) * 1920;
  const img = src(o.image);
  return mk(`<div class="abs" style="inset:0;opacity:${f}">
    ${o.backdrop !== false ? `<div class="abs" style="inset:0;background:${o.backdrop || TEAL()}"></div>` : ''}
    <div class="abs" style="left:-20px;top:${(o.band_top ?? .12) * 1920}px;width:1120px;height:${h}px;transform:rotate(${o.tilt ?? -2.2}deg) translateY(${(1 - e) * -30}px);
      clip-path:${tornPath(Math.round((o.t0 || 0) * 10) + 3)};filter:drop-shadow(0 18px 24px rgba(0,0,0,.4));
      background:${img ? `url('${esc(img)}') center/cover` : (o.band || '#2b2b2b')}"></div>
    ${o.big || o.text ? `<div class="abs" style="left:${o.align === 'center' ? 0 : 66}px;${o.align === 'center' ? 'width:1080px;text-align:center;' : ''}top:${(o.title_y ?? .045) * 1920}px">${titleHTML(t, { size: 160, italic_color: 'coral', ...o }, k)}</div>` : ''}</div>`);
};

window.OVER.logo_badge = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const e = bk((t - o.t0) / .35), d = o.size ?? 230, img = src(o.image);
  return mk(`<div class="abs" style="left:${(o.x ?? .2) * 1080 - d / 2}px;top:${(o.y ?? .4) * 1920 - d / 2}px;width:${d}px;height:${d}px;border-radius:50%;
    background:#fff;box-shadow:0 14px 34px rgba(0,0,0,.4),0 0 0 6px rgba(255,255,255,.35);opacity:${f};transform:scale(${e.toFixed(3)});overflow:hidden;
    display:flex;align-items:center;justify-content:center">
    ${img ? `<img src="${esc(img)}" style="width:86%;height:86%;object-fit:contain;border-radius:50%">` : `<span style="font:850 ${d * .32}px/1 '${DISPLAY()}';color:${TEAL()}">${esc(o.initials || '')}</span>`}</div>`);
};

window.OVER.comment_bubble = (t, o) => {
  const f = fade(t, o, .01, .25); if (f <= 0) return null; const e = bk((t - o.t0) / .38);
  return mk(`<div class="abs" style="left:${(o.x ?? .5) * 1080}px;top:${(o.y ?? .68) * 1920}px;transform:translate(-50%,-50%) scale(${e.toFixed(3)});opacity:${f}">
    <div style="display:inline-flex;align-items:center;gap:18px;padding:16px 34px 16px 18px;background:#fff;border-radius:999px;box-shadow:0 12px 30px rgba(0,0,0,.35);white-space:nowrap">
      <div style="width:62px;height:62px;border-radius:50%;background:${CORAL()};display:flex;align-items:center;justify-content:center">
        <svg width="36" height="36" viewBox="0 0 24 24"><path d="M4 5h16v10H9l-5 4z" fill="#fff"/><circle cx="9" cy="10" r="1.3" fill="${CORAL()}"/><circle cx="12" cy="10" r="1.3" fill="${CORAL()}"/><circle cx="15" cy="10" r="1.3" fill="${CORAL()}"/></svg></div>
      <span style="font:700 ${o.size ?? 46}px/1 '${SANS()}';color:#1a1a1a;letter-spacing:-.01em">${esc(o.text || 'Comment below')}</span></div></div>`);
};

window.OVER.pointer = (t, o) => {
  const f = fade(t, o, .01, .25); if (f <= 0) return null; const p = eo((t - o.t0) / .5);
  const x0 = (o.from_x ?? .1) * 1080, y0 = (o.from_y ?? .22) * 1920, x1 = (o.x ?? .3) * 1080, y1 = (o.y ?? .3) * 1920;
  const cx = x0 + (x1 - x0) * .15, cy = y1 + (y1 - y0) * .2, ang = Math.atan2(y1 - cy, x1 - cx);
  const head = [[-34, -16], [-34, 16]].map(([a, b]) => `${x1 + a * Math.cos(ang) - b * Math.sin(ang)},${y1 + a * Math.sin(ang) + b * Math.cos(ang)}`);
  return mk(`<svg class="abs" style="left:0;top:0;opacity:${f}" width="1080" height="1920" viewBox="0 0 1080 1920">
    <path d="M${x0},${y0} Q${cx},${cy} ${x1},${y1}" fill="none" stroke="${o.color || CORAL()}" stroke-width="7" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${(1 - p).toFixed(3)}"/>
    ${p > .92 ? `<path d="M${head[0]} L${x1},${y1} L${head[1]}" fill="none" stroke="${o.color || CORAL()}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="${x1}" cy="${y1}" r="${10 + 4 * Math.sin(t * 6)}" fill="none" stroke="#fff" stroke-width="3" opacity=".8"/>` : ''}</svg>`);
};

window.OVER.qmarks = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const k = t - o.t0;
  const spots = o.spots || [[.2, .27, -14, 1], [.8, .22, 12, .8], [.86, .36, 18, .6]];
  return mk(`<div class="abs" style="inset:0;opacity:${f}">${spots.map(([x, y, r, s], i) => { const e = bk((k - i * .12) / .3); if (e <= 0) return '';
    return `<div class="abs" style="left:${x * 1080}px;top:${y * 1920}px;transform:translate(-50%,-50%) rotate(${r + Math.sin(t * 3 + i) * 4}deg) scale(${(e * s).toFixed(3)});
      font:850 ${o.size ?? 110}px/1 '${DISPLAY()}';color:${o.color || CREAM()};text-shadow:${SH}">?</div>`; }).join('')}</div>`);
};

/* subtitles: sentence case, cream, fixed baseline, 1-2 lines */
window.CAP.info = (t, c) => {
  const ws = c.words || []; if (!ws.length || t < (c.t0 ?? ws[0].t) - .02) return null;
  const out = cl((c.t1 - t) / .07), inn = cl((t - (c.t0 ?? ws[0].t) + .02) / .07), hl = (c.accent_words || []).map(s => s.toLowerCase());
  const text = ws.map(w => { const y = hl.includes(String(w.w).toLowerCase().replace(/[^a-z0-9']/g, ''));
    return `<span style="color:${y ? (c.accent || YELLOW()) : (c.ink || CREAM())}">${esc(w.w)}</span>`; }).join(' ');
  const len = ws.map(w => w.w).join(' ').length, fs = c.size ?? (len > 34 ? 54 : 60);
  return mk(`<div class="abs" style="left:90px;width:900px;bottom:${1920 - (c.y ?? 1640)}px;text-align:center;opacity:${Math.min(out, inn)};
    font:650 ${fs}px/1.18 '${SANS()}';letter-spacing:-.012em;text-shadow:0 2px 3px rgba(0,0,0,.55),0 3px 16px rgba(0,0,0,.55)">${text}</div>`);
};
})();
