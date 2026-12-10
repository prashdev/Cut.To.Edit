/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit "Paper & Gold" module - airy, natural-light talking reels with an editorial, hand-made touch.
   Type: rounded bold Poppins for most words; the meaningful word in a big gold italic serif (Playfair) with a soft shadow.
   - CAP.gold       caption: white rounded words + ONE gold italic serif word on its own line (c.hero, or c.accent_words).
   - ghost_word     a huge soft-grey gradient word BEHIND the head (layer 'back'), e.g. "TOP".
   - serif_number   a light italic serif figure ("100%") with tiny side notes beside it.
   - paper_card     an off-white printed card that slides up like it's held to camera ("Students life").
   - doodle_stars   small hand-drawn stars that wobble around a spot (pair with a sticker cut-out on felt).
   Sticker cut-out on felt = plan.shrink [{shape:'cutout', border:'#ffffff', border_w:16, bg:'#2f6b4f', texture:'felt'}].
   Film-wrap sweep between scenes = plan.transitions [{t, type:'film_wrap', dur:.45}]. */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const bk = x => { x = cl(x); const s = 1.5; return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
const mk = h => { const d = document.createElement('div'); d.innerHTML = h.trim(); return d.firstChild; };
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
const fade = (t, o, a = .25, b = .25) => cl(Math.min((t - o.t0) / a, (o.t1 - t) / b));
const norm = s => String(s || '').toLowerCase().replace(/[^a-z0-9']/g, '');
const ROUND = () => V('goldSans', 'Poppins'), SERIF = () => V('goldSerif', 'Playfair'), LIGHT = () => V('goldLight', 'Serif'), NOTE = () => V('goldNote', 'Inter Tight');
const goldText = (txt, fs, extra = '') => `<span style="display:inline-block;font:italic 500 ${fs}px/1.05 '${SERIF()}';letter-spacing:-.01em;padding:0 .08em .1em;
  color:${V('gold', '#F6CF7E')};text-shadow:0 0 2px rgba(48,28,6,.85),0 2px 0 rgba(150,96,30,.9),0 5px 10px rgba(0,0,0,.45),0 12px 30px rgba(0,0,0,.4);${extra}">${esc(txt)}</span>`;

/* caption: rounded white words, the hero word in gold italic serif on its own line */
window.CAP.gold = (t, c) => {
  const ws = c.words || []; if (!ws.length || t < (c.t0 ?? ws[0].t) - .02) return null;
  const want = [].concat(c.hero || [], c.accent_words || []).map(norm);
  const out = cl((c.t1 - t) / .12), fs = c.size ?? 58, hfs = c.hero_size ?? Math.round(fs * 1.85);
  let line = '', parts = [];
  ws.forEach(w => { const p = cl((t - w.t + .04) / .16); const hero = want.includes(norm(w.w));
    if (hero) { if (line) parts.push(`<div>${line}</div>`); line = '';
      parts.push(`<div style="opacity:${p};transform:translateY(${(1 - eo(p)) * 16}px);margin:-.06em 0 .02em">${p > 0 ? goldText(w.w, hfs) : ''}</div>`); }
    else line += `<span style="display:inline-block;margin:0 .14em;opacity:${p};transform:translateY(${(1 - eo(p)) * 10}px)">${esc(w.w)}</span>`; });
  if (line) parts.push(`<div>${line}</div>`);
  return mk(`<div class="abs" style="left:70px;width:940px;top:${c.y ?? 1400}px;text-align:center;opacity:${out};
    font:600 ${fs}px/1.12 '${ROUND()}';letter-spacing:-.01em;color:${c.ink || '#FFFFFF'};text-shadow:0 2px 4px rgba(0,0,0,.4),0 4px 18px rgba(0,0,0,.35)">${parts.join('')}</div>`);
};

/* huge soft-grey gradient word behind the head */
window.OVER.ghost_word = (t, o) => {
  const f = fade(t, o, .35, .3); if (f <= 0) return null; const e = eo((t - o.t0) / .6), w = String(o.text || '');
  const fs = Math.min(o.size ?? 420, 1060 / (.62 * Math.max(2, w.length)));
  return mk(`<div class="abs" style="left:0;width:1080px;top:${(o.y ?? .2) * 1920}px;text-align:center;opacity:${(f * (o.opacity ?? .92)).toFixed(3)};
    transform:translateY(${(1 - e) * 40}px)"><span style="display:inline-block;font:800 ${fs}px/.9 '${ROUND()}';letter-spacing:-.04em;
    background:${o.gradient || 'linear-gradient(180deg,#FFFFFF 0%,#E6E2DD 45%,#9C9691 100%)'};-webkit-background-clip:text;background-clip:text;color:transparent;
    filter:drop-shadow(0 8px 30px rgba(0,0,0,.18))">${esc(w)}</span></div>`);
};

/* light italic serif figure with tiny side notes */
window.OVER.serif_number = (t, o) => {
  const f = fade(t, o, .2, .25); if (f <= 0) return null; const k = t - o.t0, e = eo(k / .5);
  const notes = (o.notes || []).map((n, i) => `<div style="opacity:${eo((k - .35 - i * .15) / .3)};transform:translateX(${(1 - eo((k - .35 - i * .15) / .3)) * 14}px)">${esc(n)}</div>`).join('');
  const left = o.align === 'right';
  return mk(`<div class="abs" style="${left ? 'right' : 'left'}:${(o.x ?? .07) * 1080}px;top:${(o.y ?? .16) * 1920}px;display:flex;align-items:center;gap:26px;flex-direction:${left ? 'row-reverse' : 'row'};opacity:${f}">
    <div style="font:italic 400 ${o.size ?? 240}px/.9 '${LIGHT()}';letter-spacing:-.02em;color:${o.color || '#FFFFFF'};filter:drop-shadow(0 4px 18px rgba(0,0,0,.35));
      clip-path:inset(-10% ${((1 - e) * 100).toFixed(1)}% -20% -5%)">${esc(o.value || '')}</div>
    <div style="font:600 42px/1.3 '${NOTE()}';color:${o.note_color || 'rgba(255,255,255,.86)'};max-width:380px;text-align:${left ? 'right' : 'left'};text-shadow:0 2px 8px rgba(0,0,0,.4)">${notes}</div></div>`);
};

/* off-white printed card that rises into frame like it's held up */
window.OVER.paper_card = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const k = t - o.t0, e = bk(k / .45), sway = Math.sin(t * 1.7) * 1.2;
  return mk(`<div class="abs" style="left:${(o.x ?? .5) * 1080}px;top:${(o.y ?? .64) * 1920}px;transform:translate(-50%,-50%) translateY(${(1 - e) * 520}px) rotate(${(o.tilt ?? -4) + sway}deg);opacity:${f}">
    <div style="position:relative;padding:44px 62px 50px;background:#F6F1E7;border-radius:6px;box-shadow:0 26px 44px rgba(30,20,10,.38),0 3px 6px rgba(0,0,0,.25);overflow:hidden">
      <svg class="abs" style="inset:0;width:100%;height:100%;opacity:.5;mix-blend-mode:multiply"><filter id="pg${Math.round(o.t0 * 10)}"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="3"/>
        <feColorMatrix values="0 0 0 0 .55  0 0 0 0 .5  0 0 0 0 .44  0 0 0 .35 0"/></filter><rect width="100%" height="100%" filter="url(#pg${Math.round(o.t0 * 10)})"/></svg>
      ${o.kicker ? `<div style="position:relative;font:500 30px/1 '${NOTE()}';letter-spacing:.02em;color:#8C8784;margin-bottom:16px">${esc(o.kicker)}</div>` : ''}
      <div style="position:relative;white-space:nowrap;font:700 ${o.size ?? 84}px/1 '${ROUND()}';letter-spacing:-.025em;color:#2B2622">${esc(o.text || '')}${o.italic ? ` <span style="font:italic 500 ${Math.round((o.size ?? 84) * 1.08)}px/1 '${SERIF()}';color:#B9843C">${esc(o.italic)}</span>` : ''}</div></div></div>`);
};

/* hand-drawn stars around a spot */
window.OVER.doodle_stars = (t, o) => {
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const k = t - o.t0;
  const spots = o.spots || [[.2, .22, 70], [.82, .3, 54], [.74, .14, 38], [.16, .44, 44]], col = o.color || '#FFFFFF';
  const star = (r, seed) => { let d = ''; for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, rr = (i % 2 ? r * .42 : r) * (1 + Math.sin(seed + i * 1.7) * .08);
    d += `${i ? 'L' : 'M'}${(Math.cos(a) * rr).toFixed(1)},${(Math.sin(a) * rr).toFixed(1)} `; } return d + 'Z'; };
  return mk(`<svg class="abs" style="left:0;top:0;opacity:${f}" width="1080" height="1920">${spots.map(([x, y, r], i) => { const e = bk((k - i * .1) / .3); if (e <= 0) return '';
    const wob = Math.sin(t * 5 + i * 2) * 5; return `<g transform="translate(${x * 1080},${y * 1920}) rotate(${wob + i * 11}) scale(${e.toFixed(3)})">
      <path d="${star(r, i * 3 + Math.floor(t * 6))}" fill="${i % 3 === 1 ? (o.accent || '#F39A1E') : 'none'}" stroke="${col}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round"/></g>`; }).join('')}</svg>`);
};
})();
