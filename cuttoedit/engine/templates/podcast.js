/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit "Creative Podcast" module (the edit itself - beat cuts, whip/zoom transitions, split panels, freeze
   frames - is done by the compositor). Here:
   - name_tag: thin rounded outline pill with the guest's name and role (bottom left).
   - broll_title: chunky condensed headline over b-roll, extruded shadow, words land on the beat.
   - CARDS.type_slam: full-screen type card, words hitting one per beat (black, paper or cutting-mat background,
     optional red last word, RGB split on each hit). */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const eo = x => 1 - Math.pow(1 - cl(x), 3);
const bk = x => { x = cl(x); const s = 1.6; return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
const mk = h => { const d = document.createElement('div'); d.innerHTML = h.trim(); return d.firstChild; };
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;');
const fade = (t, o, a = .3, b = .3) => cl(Math.min((t - o.t0) / a, (o.t1 - t) / b));
const COND = () => V('slamFont', 'Anton');
const extrude = (col = '#000', n = 9) => Array.from({ length: n }, (_, i) => `${i + 1}px ${i + 1}px 0 ${col}`).join(',') + ',0 18px 30px rgba(0,0,0,.45)';

window.OVER.name_tag = (t, o) => {
  const f = fade(t, o, .35, .3); if (f <= 0) return null; const p = eo((t - o.t0) / .5);
  return mk(`<div class="abs" style="left:${(o.x ?? .055) * 1080}px;top:${(o.y ?? .64) * 1920}px;opacity:${f};transform:translateX(${(1 - p) * -40}px)">
    <div style="display:inline-flex;flex-direction:column;padding:18px 40px 20px;border:2.5px solid rgba(255,255,255,.85);border-radius:999px;backdrop-filter:blur(4px);background:rgba(0,0,0,.12)">
      <span style="font:500 ${o.size ?? 58}px/1.1 '${V('podFont', 'Inter Tight')}';color:#fff;letter-spacing:-.01em;white-space:nowrap">${esc(o.name)}</span>
      ${o.role ? `<span style="font:300 ${Math.round((o.size ?? 58) * .68)}px/1.2 '${V('podFont', 'Inter Tight')}';color:rgba(255,255,255,.85);white-space:nowrap">${esc(o.role)}</span>` : ''}</div></div>`);
};

window.OVER.broll_title = (t, o) => {             // over b-roll: "$120,000", "PRE-SALES IN THREE DAYS"
  const f = fade(t, o, .01, .2); if (f <= 0) return null; const ws = o.words || [{ w: o.text, t: o.t0 }];
  const lines = []; let cur = []; ws.forEach(w => { if (w.br && cur.length) { lines.push(cur); cur = []; } cur.push(w); }); if (cur.length) lines.push(cur);
  const longest = Math.max(...lines.map(l => l.map(w => w.w).join(' ').length)), fs = Math.min(o.size ?? 190, 960 / (.5 * Math.max(4, longest)));
  const html = lines.map(l => `<div>${l.map(w => { const k = t - w.t; if (k < -.01) return `<span style="visibility:hidden">${esc(w.w)}</span>`; const e = bk(k / .18);
    return `<span style="display:inline-block;transform:scale(${(1.35 - .35 * e).toFixed(3)});opacity:${cl(e * 2)};color:${w.color || o.color || '#fff'}">${esc(w.w)}</span>`; }).join(' ')}</div>`).join('');
  return mk(`<div class="abs" style="left:0;width:1080px;top:${(o.y ?? .42) * 1920}px;transform:translateY(-50%);text-align:center;opacity:${f};
    font:400 ${fs}px/.95 '${COND()}';text-transform:uppercase;letter-spacing:.01em;text-shadow:${extrude(o.shadow || '#1a1208', 10)}">${html}</div>`);
};

/* full-screen type card */
const BG = {
  black: () => `<div class="abs" style="inset:0;background:#050505"></div>`,
  paper: () => `<div class="abs" style="inset:0;background:radial-gradient(ellipse at 50% 45%,#f4f1ea,#d9d4c8 80%)"></div>`,
  mat: () => `<div class="abs" style="inset:0;background:#1d6b4a;background-image:linear-gradient(rgba(255,255,255,.22) 2px,transparent 2px),linear-gradient(90deg,rgba(255,255,255,.22) 2px,transparent 2px),linear-gradient(rgba(255,255,255,.1) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.1) 1px,transparent 1px);background-size:240px 240px,240px 240px,48px 48px,48px 48px"></div>
    <div class="abs" style="left:110px;top:330px;width:860px;height:1180px;background:#f3f1ec;box-shadow:0 20px 50px rgba(0,0,0,.35);transform:rotate(-1.2deg)"></div>`
};
Object.assign(CARDS, {
  type_slam(t, c){
    const ws = (c.words || []).map((w, i) => i === 0 ? { ...w, t: Math.min(w.t, c.t0 + .02) } : w), bg = c.bg || 'black', dark = bg === 'black', k0 = t - c.t0;   // first word hits on the cut
    const lines = []; let cur = []; ws.forEach(w => { if (w.br && cur.length) { lines.push(cur); cur = []; } cur.push(w); }); if (cur.length) lines.push(cur);
    const longest = Math.max(...lines.map(l => l.map(w => w.w).join(' ').length)), fs = Math.min(c.size ?? 230, 900 / (.46 * Math.max(4, longest)));
    let hit = 0; ws.forEach(w => { const q = t - w.t; if (q >= 0 && q < .12) hit = Math.max(hit, 1 - q / .12); });
    const ink = dark ? '#fff' : '#fff', stroke = dark ? 'none' : `${Array.from({ length: 16 }, (_, i) => { const a = i / 16 * 6.283; return `${(7 * Math.cos(a)).toFixed(1)}px ${(7 * Math.sin(a)).toFixed(1)}px 0 #111`; }).join(',')},6px 12px 0 #111`;
    const html = lines.map(l => `<div>${l.map(w => { const q = t - w.t; if (q < -.01) return `<span style="visibility:hidden">${esc(w.w)}</span>`; const e = bk(q / .14);
      const col = w.red ? (c.red || '#e8202a') : ink;
      return `<span style="display:inline-block;transform:scale(${(1.5 - .5 * e).toFixed(3)});opacity:${cl(e * 3)};color:${col}">${esc(w.w)}</span>`; }).join(' ')}</div>`).join('');
    const rgb = hit > 0 ? `filter:drop-shadow(${(10 * hit).toFixed(1)}px 0 0 rgba(255,0,60,.8)) drop-shadow(${(-10 * hit).toFixed(1)}px 0 0 rgba(0,220,255,.8));` : '';
    return `${BG[bg] ? BG[bg]() : BG.black()}
      <div class="abs" style="left:0;width:1080px;top:${c.y ?? 960}px;transform:translateY(-50%) translateX(${(hit * (Math.sin(k0 * 90) * 10)).toFixed(1)}px);text-align:center;
        font:400 ${fs}px/.92 '${COND()}';text-transform:uppercase;letter-spacing:.005em;text-shadow:${stroke};${rgb}">${html}</div>`;
  }
});
})();
