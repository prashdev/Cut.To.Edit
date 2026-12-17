/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit "Talking Head + Motion" module.
   - CAP.th: heavy rounded captions with a size hierarchy (small white lines + one huge accent keyword), a red
     hand-drawn strike, and AUTO depth: each caption is drawn behind the speaker when the person would hide no more
     than max_hidden (default 1/3) of its letters; otherwise it tries nearby heights, then falls back to in front.
     The compositor sends a 54x96 person mask every frame as window.MASK (1 = person).
   - Overlays: ring (glow ring around the head, behind the speaker), bubble (chat bubble with typing dots),
     warn (glass warning pill, red glow), viewfinder (corner brackets + REC), glass_pill (italic word in a glass pill).
   Pure functions of time t, plus a per-caption depth decision cached on first sight (frames render in order). */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const bk = x => { x = cl(x); const s = 1.7; return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
const mk = h => { const d = document.createElement('div'); d.innerHTML = h.trim(); return d.firstChild; };
const ACC = () => (window.PLAN || {}).caption_accent || V('accent', '#d7ff3a');
const FONT = () => V('thFont', 'Montserrat');

/* ---------- person mask helpers ---------- */
const GW = 54, GH = 96;
function maskAt(x, y){ const M = window.MASK; if (!M) return 0;
  const gx = Math.floor(x / 1080 * GW), gy = Math.floor(y / 1920 * GH);
  if (gx < 0 || gy < 0 || gx >= GW || gy >= GH) return 0; return M[gy][gx] > .3 ? 1 : 0; }   // soft edges (hair) count as hidden
function hiddenFraction(rects){            // share of the text boxes the person would cover (sampled every ~10 px)
  let tot = 0, hid = 0;
  rects.forEach(r => { for (let y = r.top + 4; y < r.bottom - 4; y += 10) for (let x = r.left + 4; x < r.right - 4; x += 10) { tot++; hid += maskAt(x, y); } });
  return tot ? hid / tot : 0;
}
window.headBox = function(){                // head centre and width from the mask (null when no person)
  const M = window.MASK; if (!M) return null;
  let top = -1; for (let y = 0; y < GH && top < 0; y++) { let n = 0; for (let x = 0; x < GW; x++) n += M[y][x] > .5; if (n >= 2) top = y; }
  if (top < 0) return null;
  const rows = []; for (let y = top; y < Math.min(GH, top + 14); y++) { let a = -1, b = -1; for (let x = 0; x < GW; x++) if (M[y][x] > .5) { if (a < 0) a = x; b = x; } if (a >= 0) rows.push([a, b]); }
  if (!rows.length) return null;
  const ws = rows.slice(2, 9).map(r => r[1] - r[0] + 1).sort((p, q) => p - q), w = (ws[Math.floor(ws.length / 2)] || 6) * 1080 / GW;
  const cx = rows.slice(2, 9).reduce((s, r) => s + (r[0] + r[1] + 1) / 2, 0) / Math.max(1, rows.slice(2, 9).length) * 1080 / GW;
  const hb = { cx, top: top * 1920 / GH, w }; hb.cy = hb.top + w * .62;
  const P = window.__HEAD; window.__HEAD = P ? { cx: P.cx + (hb.cx - P.cx) * .25, cy: P.cy + (hb.cy - P.cy) * .25, w: P.w + (hb.w - P.w) * .25, top: hb.top } : hb;
  return window.__HEAD;
};

/* ---------- CAP.th ---------- */
function lines(c){ const out = []; let cur = null;
  (c.words || []).forEach(w => { const k = w.k || 's'; if (!cur || w.br || cur.k !== k) { cur = { k, words: [] }; out.push(cur); } cur.words.push(w); });
  return out; }
function build(t, c, dy, final, scale = 1){
  const pod = c.look === 'pod', acc = c.accent || ACC(), ink = V('ink', '#ffffff'), F = pod ? V('podFont', 'Inter Tight') : FONT();
  const sz = { s: (c.small ?? (pod ? 74 : 62)) * scale, b: (c.big ?? (pod ? 140 : 168)) * scale, i: (c.serif ?? 120) * scale };
  const out = final ? 1 : cl((c.t1 + .05 - t) / .16);
  let html = '';
  lines(c).forEach(ln => {
    const txt = ln.words.map(w => w.w).join(' '), est = txt.length * (ln.k === 'b' ? .66 : ln.k === 'i' ? .42 : .6) + .4;
    const fs = Math.min(sz[ln.k], (c.max_w ?? 980) * scale / est);
    const font = ln.k === 'b' ? `${pod ? 700 : 800} ${fs}px/0.95 '${F}'` : ln.k === 'i' ? `italic 400 ${fs}px/1 '${V('thSerif', 'DM Serif')}'` : `${pod ? 500 : 700} ${fs}px/1.1 '${F}'`;
    let inner = '';
    ln.words.forEach(w => {
      const k = final ? 1 : cl((t - w.t + .02) / .2), on = final || t >= w.t - .02;
      const col = w.color || (pod ? (ln.k === 'b' ? (c.accent || V('podAccent', ink)) : (c.ink || ink)) : (ln.k === 'b' ? acc : ink));
      const glow = pod ? 'text-shadow:0 2px 3px rgba(0,0,0,.45),0 4px 26px rgba(0,0,0,.55);' : ln.k === 'b' ? `text-shadow:0 0 34px ${col}66,0 4px 22px rgba(0,0,0,.45);` : 'text-shadow:0 3px 16px rgba(0,0,0,.55);';
      const sc = final ? 1 : pod ? .92 + .08 * eo(k) : (ln.k === 'b' ? .55 + .45 * bk(k) : .8 + .2 * eo(k));
      let strike = '';
      if (w.strike) { const ts = typeof w.strike === 'number' ? w.strike : w.t + .35, p = final ? 1 : eo((t - ts) / .28);
        strike = `<svg style="position:absolute;left:-6%;top:28%;width:112%;height:46%;overflow:visible" viewBox="0 0 100 20" preserveAspectRatio="none">
          <path d="M2 14 C 30 8, 60 16, 98 5 M6 17 C 40 10, 70 13, 96 9" fill="none" stroke="${V('bad', '#ff3b30')}" stroke-width="3.4" stroke-linecap="round"
          vector-effect="non-scaling-stroke" pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - p}"/></svg>`; }
      const toks = String(w.w).split(' ');           // each word measured on its own (a keyword can be several words)
      toks.forEach((tk, ti) => {
        inner += `<span data-w="${ln.k}" style="position:relative;display:inline-block;margin:0 .1em;visibility:${on ? 'visible' : 'hidden'};opacity:${(final ? 1 : eo(k * 1.6)).toFixed(3)};
        transform:translateY(${final ? 0 : ((1 - eo(k)) * 18).toFixed(1)}px) scale(${sc.toFixed(3)});filter:blur(${final ? 0 : ((1 - eo(k)) * 8).toFixed(1)}px);color:${col};${glow}">${tk}${strike}</span>`;
      });
    });
    html += `<div style="font:${font};letter-spacing:${ln.k === 'b' ? (pod ? '-0.03em' : '-0.035em') : (pod ? '0.01em' : '-0.01em')};white-space:nowrap">${inner}</div>`;
  });
  const dx = c.__dx || 0;
  return mk(`<div class="abs" data-cap="th" style="left:${dx}px;width:1080px;top:${(c.y ?? 1180) + dy}px;text-align:center;opacity:${out}">${html}</div>`);
}
function rectsOf(node){                      // layout boxes of each word (transforms ignored)
  const st = document.getElementById('stage'); st.appendChild(node);
  const r = [...node.querySelectorAll('[data-w]')].map(s => { s.style.transform = 'none'; const b = s.getBoundingClientRect(); return { left: b.left, right: b.right, top: b.top, bottom: b.bottom, k: s.dataset.w }; });
  node.remove(); return r;
}
window.__DEPTH = window.__DEPTH || {};
function faceBand(){                         // face span: from the face detector when there is one, else hair top to the neck
  const F = window.FACE;
  if (F) return { top: F[1] - F[3] * .12, bottom: F[1] + F[3] * 1.06, left: F[0] - F[2] * .12, right: F[0] + F[2] * 1.12 };   // eyebrows to chin
  const hb = window.headBox(), M = window.MASK; if (!hb || !M) return null;
  const g0 = Math.round(hb.top / 1920 * GH), gw = hb.w / 1080 * GW;
  let best = null, bw = 1e9;
  for (let y = g0 + Math.round(hb.w * .9 / 1920 * GH); y < Math.min(GH, g0 + Math.round(hb.w * 2.6 / 1920 * GH)); y++) {
    let a = -1, b = -1; for (let x = 0; x < GW; x++) if (M[y][x] > .5) { if (a < 0) a = x; b = x; }
    if (a < 0) continue; const w = b - a + 1; if (w < bw) { bw = w; best = y; } }
  const chin = best !== null && bw < gw * .9 ? best * 1920 / GH - 10 : hb.top + hb.w * 1.95;
  return { top: hb.top - 10, bottom: chin, left: hb.cx - hb.w * .6, right: hb.cx + hb.w * .6 };
}
function uiBoxes(t, c){                      // pop-ups on screen during this caption (measured fully open)
  const P = window.PLAN || {}, st = document.getElementById('stage'), out = [];
  (P.overlays || []).forEach(o => { if (o.layer === 'back' || o.t1 < c.t0 || o.t0 > c.t1 || ['viewfinder', 'ring', 'watermark'].includes(o.type)) return;
    const f = window.OVER[o.type]; if (!f) return; const tm = Math.max(o.t0 + .7, o.t1 - .3); const e = f(tm, o); if (!e) return;      // fullest state (lists grow)
    st.appendChild(e); [e, ...e.querySelectorAll('*')].forEach(n => { const b = n.getBoundingClientRect(); if (b.width > 30 && b.height > 30 && b.width < 1080 && b.height < 1500) out.push({ left: b.left - 16, right: b.right + 16, top: b.top - 16, bottom: b.bottom + 16 }); }); e.remove(); });
  return out;
}
function box(rs){ return rs.reduce((b, r) => ({ top: Math.min(b.top, r.top), bottom: Math.max(b.bottom, r.bottom), left: Math.min(b.left, r.left), right: Math.max(b.right, r.right) }),
  { top: 1e9, bottom: -1e9, left: 1e9, right: -1e9 }); }
function faceHit(rs, boxes){                 // how much of the text sits on the face or on a pop-up (0 = clear)
  let a = 0, n = 0;
  rs.forEach(r => { n += (r.right - r.left) * (r.bottom - r.top);
    boxes.forEach(fb => { const ox = Math.max(0, Math.min(r.right, fb.right) - Math.max(r.left, fb.left)), oy = Math.max(0, Math.min(r.bottom, fb.bottom) - Math.max(r.top, fb.top)); a += ox * oy; }); });
  return n ? a / n : 0;
}
function depth(t, c){
  if (c.__rowSample) return { behind:false, dy:0, scale:1 };
  const key = c.__i + ':' + c.t0;
  if (window.__DEPTH[key]) return window.__DEPTH[key];
  const mode = c.behind ?? (window.PLAN || {}).caption_behind ?? 'auto';
  let d = { behind: false, dy: 0 };
  if (mode === true || mode === 'always') d = { behind: true, dy: 0 };
  else if (window.MASK) {
    const maxH = c.max_hidden ?? .3, fb = faceBand(), avoid = (fb ? [fb] : []).concat(uiBoxes(t, c));
    const place = scale => {
      const r0 = rectsOf(build(t, c, 0, true, scale)), b0 = box(r0);
      const cands = [0, -170, 170, -340, 320];
      if (fb) cands.push(fb.bottom + 24 - b0.top, fb.top - 20 - b0.bottom);
      const ok = dy => b0.top + dy >= 95 && b0.bottom + dy <= 1740;
      const test = dy => { const rs = r0.map(r => ({ left: r.left, right: r.right, top: r.top + dy, bottom: r.bottom + dy, k: r.k }));
        const per = rs.map(r => ({ k: r.k, h: hiddenFraction([r]) }));
        return { h: hiddenFraction(rs), word: Math.max(0, ...per.map(p => p.h)), big: Math.max(0, ...per.filter(p => p.k !== 's').map(p => p.h)), f: faceHit(rs, avoid) }; };
      const qs = cands.filter(ok).map(dy => ({ dy, q: test(dy) }));
      if (mode === 'auto') for (const { dy, q } of qs)                  // behind: readable and clear of pop-ups
        if (q.h <= maxH && q.h > .04 && q.big <= .28 && q.word <= .45 && faceHit(r0.map(r => ({ ...r, top: r.top + dy, bottom: r.bottom + dy })), avoid.slice(fb ? 1 : 0)) < .02)
          return { behind: true, dy, scale, hidden: +q.h.toFixed(2) };
      const clear = qs.filter(x => x.q.f <= .02).sort((a, b) => Math.abs(a.dy) - Math.abs(b.dy));
      if (clear.length) return { behind: false, dy: clear[0].dy, scale };   // in front, never on the face or a pop-up
      return null;
    };
    let found = null;
    if (c.beside) {                          // wide shot: words in the empty space beside the speaker
      const hb = window.headBox(), side = c.beside === 'left' ? -1 : c.beside === 'right' ? 1 : (hb && hb.cx > 540 ? -1 : 1);
      const mw = c.max_w; c.__dx = side * (c.beside_dx ?? 270); c.max_w = mw ?? 470;
      found = place(1) || place(.85); if (!found) { c.__dx = 0; c.max_w = mw; }
      if (found) found.dx = c.__dx;
    }
    found = found || place(1) || place(.8) || place(.65);
    if (!found) {                            // nothing clears: smallest size, least overlap
      const r0 = rectsOf(build(t, c, 0, true, .65)), b0 = box(r0);
      let best = { behind: false, dy: 0, scale: .65 }, bf = 1e9;
      for (let dy = 95 - b0.top; b0.bottom + dy <= 1740; dy += 40) { const f = faceHit(r0.map(r => ({ ...r, top: r.top + dy, bottom: r.bottom + dy })), avoid); if (f < bf) { bf = f; best = { behind: false, dy, scale: .65 }; } }
      found = best;
    }
    d = found;
  }
  if (window.MASK || mode !== 'auto') window.__DEPTH[key] = d;   // lock once decided (frames render in order)
  return d;
}
window.CAP.th = (t, c) => {
  if (t < c.t0 - .05 || t > c.t1 + .05) return null;
  const d = depth(t, c), want = window.__LAYER === 'back';
  if (d.behind !== want) return null;
  c.__dx = d.dx || 0;
  return build(t, c, d.dy, false, d.scale || 1);
};
window.CAP.pod = (t, c) => { c.look = 'pod'; return window.CAP.th(t, c); };

/* ---------- overlays ---------- */
const OV = window.OVER;
const fade = (t, o, a = .25, b = .25) => cl(Math.min((t - o.t0) / a, (o.t1 - t) / b));
OV.ring = (t, o) => {                        // glowing ring around the head; put it on layer 'back'
  const hb = window.headBox() || { cx: (o.x ?? .5) * 1080, cy: (o.y ?? .3) * 1920, w: 300 };
  const r = (o.r ?? hb.w * .8), p = eo((t - o.t0) / .55), f = fade(t, o, .2, .3), col = o.color || '#ffffff';
  return mk(`<svg class="abs" width="1080" height="1920" style="left:0;top:0;opacity:${f}">
    <circle cx="${hb.cx}" cy="${hb.cy}" r="${r * (.92 + .08 * p)}" fill="none" stroke="${col}" stroke-width="${o.width ?? 5}" stroke-linecap="round"
      pathLength="1" stroke-dasharray="1" stroke-dashoffset="${1 - p}" transform="rotate(${-90 + (t - o.t0) * 20} ${hb.cx} ${hb.cy})"
      style="filter:drop-shadow(0 0 10px ${col}) drop-shadow(0 0 28px ${col})"/></svg>`);
};
OV.bubble = (t, o) => {                      // chat bubble: typing dots, then the message
  const k = t - o.t0, f = fade(t, o, .01, .2); if (f <= 0) return null;
  const typing = k < (o.typing ?? .45), s = bk(k / .3), side = o.side || 'right';
  const dots = [0, 1, 2].map(i => `<i style="display:inline-block;width:14px;height:14px;margin:0 4px;border-radius:50%;background:#fff;opacity:${.35 + .65 * Math.abs(Math.sin(k * 7 - i * .8))}"></i>`).join('');
  return mk(`<div class="abs" style="left:${(o.x ?? .62) * 1080}px;top:${(o.y ?? .3) * 1920}px;transform:translate(-50%,-50%) scale(${(s * f).toFixed(3)});transform-origin:${side === 'right' ? '0% 100%' : '100% 100%'};
    padding:${typing ? '22px 26px' : '20px 30px'};border-radius:34px ${side === 'right' ? '34px 34px 8px' : '34px 8px 34px'};max-width:620px;
    background:${o.bg || 'rgba(58,32,36,.72)'};border:1.5px solid rgba(255,255,255,.28);backdrop-filter:blur(14px);box-shadow:0 14px 34px rgba(0,0,0,.4);
    font:600 ${o.size ?? 46}px/1.2 '${V('uiFont', 'Inter Tight')}';color:#fff;white-space:nowrap">${typing ? dots : o.text}</div>`);
};
OV.warn = (t, o) => {                        // glass warning pill with a red glow
  const k = t - o.t0, f = fade(t, o, .01, .2); if (f <= 0) return null; const s = bk(k / .32), red = o.color || '#ff3b4a';
  const txt = (o.em ? o.text.replace(o.em, `<i style="font-family:'${V('thSerif', 'DM Serif')}';font-weight:400;color:${red}">${o.em}</i>`) : o.text);
  return mk(`<div class="abs" style="left:${(o.x ?? .5) * 1080}px;top:${(o.y ?? .62) * 1920}px;transform:translate(-50%,-50%) scale(${(s * f).toFixed(3)});
    display:flex;align-items:center;gap:22px;padding:22px 44px 22px 30px;border-radius:26px;background:linear-gradient(180deg,rgba(40,10,14,.78),rgba(20,6,8,.78));
    border:2px solid ${red}aa;box-shadow:0 0 40px ${red}88,0 0 90px ${red}44,inset 0 1px 0 rgba(255,255,255,.2);backdrop-filter:blur(10px);
    font:600 ${o.size ?? 54}px '${V('uiFont', 'Inter Tight')}';color:#fff;white-space:nowrap">
    <svg width="52" height="52" viewBox="0 0 24 24"><path d="M12 3 22 20H2z" fill="${red}"/><path d="M12 9v5" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/><circle cx="12" cy="17" r="1.2" fill="#fff"/></svg>${txt}</div>`);
};
OV.viewfinder = (t, o) => {                  // camera viewfinder: corner brackets, blinking REC, timecode
  const f = fade(t, o, .15, .15); if (f <= 0) return null; const k = t - o.t0, m = o.margin ?? 46, L = 90, c = '#fff';
  const cs = [[m, m, 1, 1], [1080 - m, m, -1, 1], [m, 1920 - m - 140, 1, -1], [1080 - m, 1920 - m - 140, -1, -1]].map(([x, y, sx, sy]) =>
    `<path d="M${x} ${y + sy * L} V${y} H${x + sx * L}" fill="none" stroke="${c}" stroke-width="5" stroke-linecap="round"/>`).join('');
  const s = Math.floor(k), fr = Math.floor((k % 1) * 30);
  return mk(`<div class="abs" style="inset:0;opacity:${f}"><svg class="abs" width="1080" height="1920" style="left:0;top:0;filter:drop-shadow(0 2px 6px rgba(0,0,0,.5))">${cs}
    <circle cx="${m + 34}" cy="${m + 58}" r="13" fill="#ff2d2d" opacity="${(k * 2 % 1) < .6 ? 1 : .2}"/></svg>
    <div class="abs" style="left:${m + 58}px;top:${m + 36}px;font:700 38px '${V('uiFont', 'Inter Tight')}';color:#fff;text-shadow:0 2px 8px rgba(0,0,0,.6)">REC</div>
    <div class="abs" style="right:${m + 10}px;top:${m + 36}px;font:600 34px '${V('uiFont', 'Inter Tight')}';color:#fff;font-variant-numeric:tabular-nums;text-shadow:0 2px 8px rgba(0,0,0,.6)">00:00:${String(s).padStart(2, '0')}:${String(fr).padStart(2, '0')}</div></div>`);
};
OV.glass_pill = (t, o) => {                  // a soft word in a glassy pill (italic serif), e.g. "value..."
  const k = t - o.t0, f = fade(t, o, .01, .25); if (f <= 0) return null; const p = eo(k / .45), col = o.color || ACC();
  return mk(`<div class="abs" style="left:${(o.x ?? .5) * 1080}px;top:${(o.y ?? .62) * 1920}px;transform:translate(-50%,-50%);opacity:${f};
    width:${Math.round((o.w ?? 760) * (.3 + .7 * p))}px;height:${o.h ?? 130}px;border-radius:999px;overflow:hidden;display:flex;align-items:center;justify-content:center;
    background:linear-gradient(90deg,rgba(15,22,10,.55),${col}55 70%,rgba(15,22,10,.55));border:1.5px solid ${col}88;box-shadow:0 0 50px ${col}44;backdrop-filter:blur(14px);
    font:italic 400 ${o.size ?? 86}px '${V('thSerif', 'DM Serif')}';color:#fff;white-space:nowrap"><span style="opacity:${eo((k - .2) / .3)}">${o.text}</span></div>`);
};

/* ---------- render wrapper: captions can live on the back layer (behind the speaker) ---------- */
const _render = window.render;
window.render = function(plan, t, layer){
  window.__LAYER = layer;
  (plan.captions || []).forEach((c, i) => { if (c.__i === undefined) c.__i = i; });
  _render(plan, t, layer);
  if (layer === 'back') {
    const inCard = (plan.cards || []).some(c => t >= c.t0 && t <= c.t1); if (inCard) return;
    const st = document.getElementById('stage');
    (plan.captions || []).filter(c => ['th', 'pod'].includes(c.style || plan.caption_style)).forEach(c => { const e = window.caption(t, c); if (e) st.appendChild(e); });
  }
};
})();
