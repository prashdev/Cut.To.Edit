/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Cut To Edit "Premium Launch" module: clean product-promo graphics for founders and creators.
   Glassy UI windows, checklists, calendars, logo reveal, a chat-app walkthrough, an editor timeline (for the
   zoom-out reveal) and a comment call-to-action. Every function is a pure function of time t. */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const A1 = () => V('accent', '#c6ff3d'), A2 = () => V('accent2', '#8b5cf6'), BAD = () => V('bad', '#ff4d5e');
const UI = () => V('uiFont', 'Inter Tight'), HEAD = () => V('headFont', 'Poppins');
const cl = x => Math.max(0, Math.min(1, x));
const pop = (t, t0, d = .32) => back(cl((t - t0) / d));
const fade = (t, t0, t1, a = .18, b = .14) => cl((t - t0) / a) * cl((t1 - t) / b);
const glass = (op = .78) => `background:linear-gradient(160deg,rgba(28,28,38,${op}),rgba(12,12,18,${op + .08}));border:1.5px solid rgba(255,255,255,.14);
  box-shadow:0 30px 60px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.12);backdrop-filter:blur(18px);`;
const ICONS = {
  check: c => `<svg width="100%" height="100%" viewBox="0 0 24 24"><path d="M4 12.5l5 5L20 6.5" fill="none" stroke="${c}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  scissors: c => `<svg width="100%" height="100%" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linecap="round"><circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4L8.1 15.9M14.5 14.5L20 20M8.1 8.1L12 12"/></svg>`,
  captions: c => `<svg width="100%" height="100%" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linecap="round"><rect x="2.5" y="5" width="19" height="14" rx="3"/><path d="M7 13h4M13 13h4M7 16h8"/></svg>`,
  music: c => `<svg width="100%" height="100%" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linecap="round"><path d="M9 18V5l11-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/></svg>`,
  sfx: c => `<svg width="100%" height="100%" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linecap="round"><path d="M11 5L6 9H2v6h4l5 4V5z"/><path d="M15.5 8.5a5 5 0 010 7M19 5a10 10 0 010 14"/></svg>`,
  clock: c => `<svg width="100%" height="100%" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="9.5"/><path d="M12 7v5l3 2"/></svg>`,
  file: c => `<svg width="100%" height="100%" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2" stroke-linejoin="round"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><path d="M14 2v6h6"/><path d="M10 11.5v6l5-3z" fill="${c}"/></svg>`,
  play: c => `<svg width="100%" height="100%" viewBox="0 0 24 24"><path d="M8 5.5v13l11-6.5z" fill="${c}"/></svg>`,
  heart: c => `<svg width="100%" height="100%" viewBox="0 0 24 24"><path d="M12 21s-7.5-4.6-9.6-9.3C.9 8.2 3.2 4.5 6.9 4.5c2.2 0 3.7 1.3 5.1 3 1.4-1.7 2.9-3 5.1-3 3.7 0 6 3.7 4.5 7.2C19.5 16.4 12 21 12 21z" fill="${c}"/></svg>`,
  send: c => `<svg width="100%" height="100%" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2.2" stroke-linejoin="round"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4z"/></svg>`,
  x: c => `<svg width="100%" height="100%" viewBox="0 0 24 24"><path d="M5 5l14 14M19 5L5 19" stroke="${c}" stroke-width="3.6" stroke-linecap="round"/></svg>`,
};
window.PROMO_ICONS = ICONS;
// brand mark: a play button sliced by a cut line (no third-party logos)
const MARK = (s, a1, a2) => `<svg width="${s}" height="${s}" viewBox="0 0 100 100"><defs><linearGradient id="mk" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a2}"/><stop offset="1" stop-color="#3b82f6"/></linearGradient></defs>
  <rect x="4" y="4" width="92" height="92" rx="26" fill="url(#mk)"/><path d="M38 28v44l36-22z" fill="#fff"/><path d="M22 76L78 22" stroke="${a1}" stroke-width="7" stroke-linecap="round"/></svg>`;
const WORDMARK = (name, fs) => {
  const m = String(name).match(/^(.*?)(Edit|edit|EDIT)?$/); const a = m[1], b = m[2] || '';
  return `<span style="font:800 ${fs}px/1 '${HEAD()}';letter-spacing:-.03em;color:#fff">${a}<span style="color:${A1()}">${b}</span></span>`;
};
window.PROMO_MARK = MARK;

const OV = window.OVER;
function place(t, o, inner, w){
  if (t < o.t0 || t > o.t1) return null;
  const k = t - o.t0, sIn = .55 + .45 * pop(t, o.t0, .38), out = cl((o.t1 - t) / .16);
  const y = (o.y ?? .2) * 1920 + (1 - cl(k / .3)) * 40 + (1 - out) * -30;
  return el(`<div class="abs" style="left:${(o.x ?? .5) * 1080}px;top:${y}px;width:${w}px;transform:translate(-50%,-50%) scale(${(sIn * (o.scale ?? 1)).toFixed(3)}) rotate(${o.rot ?? 0}deg);opacity:${Math.min(cl(k / .12), out)}">${inner}</div>`);
}

/* a stuck export window -> fixed in one click */
OV.window_progress = (t, o) => {
  const k = t - o.t0, fixK = o.fix_at != null ? cl((t - o.fix_at) / .45) : 0, fixed = fixK > 0;
  const crawl = (o.from ?? .01) + ((o.to ?? .03) - (o.from ?? .01)) * cl(k / Math.max(.1, (o.fix_at ?? o.t1) - o.t0));
  const pr = fixed ? crawl + (1 - crawl) * (1 - Math.pow(1 - fixK, 3)) : crawl;
  const done = fixK >= 1, col = done ? A1() : (o.bar || '#ff9f1c');
  const etaHot = o.hot_at != null && t >= o.hot_at && !fixed, hotK = etaHot ? pop(t, o.hot_at, .3) : 0;
  const spin = (k * 360) % 360;
  const body = `<div style="${glass()}border-radius:30px;overflow:hidden;font-family:'${UI()}'">
    <div style="display:flex;align-items:center;gap:12px;padding:20px 26px;border-bottom:1px solid rgba(255,255,255,.08)">
      ${['#ff5f57', '#febc2e', '#28c840'].map(c => `<i style="width:18px;height:18px;border-radius:50%;background:${c};display:block"></i>`).join('')}
      <span style="margin-left:14px;color:rgba(255,255,255,.72);font:600 30px '${UI()}'">${o.title || 'Exporting final_v7.mp4'}</span></div>
    <div style="padding:30px 34px 34px">
      <div style="display:flex;justify-content:space-between;align-items:center;color:#fff">
        <span style="font:800 64px/1 '${HEAD()}'">${done ? (o.done_text || 'Done') : Math.max(1, Math.round(pr * 100)) + '%'}</span>
        <span style="width:54px;height:54px;display:block">${done ? ICONS.check(A1()) : `<svg width="54" height="54" viewBox="0 0 50 50" style="transform:rotate(${spin}deg)"><circle cx="25" cy="25" r="20" fill="none" stroke="rgba(255,255,255,.15)" stroke-width="5"/><path d="M25 5a20 20 0 0120 20" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round"/></svg>`}</span></div>
      <div style="margin-top:22px;height:22px;border-radius:12px;background:rgba(255,255,255,.1);overflow:hidden"><div style="height:100%;width:${(pr * 100).toFixed(1)}%;border-radius:12px;background:${col};
        box-shadow:0 0 24px ${col}"></div></div>
      <div style="margin-top:20px;display:flex;align-items:center;gap:14px;font:${etaHot ? 800 : 600} ${30 + 30 * hotK}px/1.1 '${etaHot ? HEAD() : UI()}';color:${done ? A1() : (etaHot ? BAD() : 'rgba(255,255,255,.65)')};
        transform-origin:0 50%;transform:translateX(${etaHot ? Math.sin((t - o.hot_at) * 40) * 6 * Math.exp(-(t - o.hot_at) * 5) : 0}px)">
        <span style="width:${32 + 26 * hotK}px;height:${32 + 26 * hotK}px;display:block;flex:none">${ICONS.clock(done ? A1() : (etaHot ? BAD() : 'rgba(255,255,255,.65)'))}</span>
        ${done ? (o.done_eta || 'Finished in 2 min') : (etaHot && o.eta_hot ? o.eta_hot : (o.eta || 'Time left: 2 days'))}</div>
      ${o.note && !fixed && o.note_at != null && t >= o.note_at ? `<div style="margin-top:16px;display:inline-block;padding:10px 20px;border-radius:14px;background:${BAD()};font:800 ${36}px '${UI()}';color:#fff;transform:scale(${pop(t, o.note_at, .3).toFixed(3)});transform-origin:0 50%">${o.note}</div>` : ''}</div></div>`;
  return place(t, o, body, o.w ?? 760);
};

/* tasks piling up, each with the time it costs */
OV.checklist = (t, o) => {
  const items = o.items || []; let rows = '';
  items.forEach((it, i) => {
    if (t < it.t - .05) return;
    const p = pop(t, it.t - .05, .3), tp = it.cost ? pop(t, it.t + .25, .3) : 0;
    rows += `<div style="display:flex;align-items:center;gap:20px;padding:18px 22px;margin-top:${i ? 14 : 0}px;border-radius:22px;background:rgba(255,255,255,.07);
      transform:translateX(${(1 - p) * -60}px) scale(${.9 + .1 * p});opacity:${cl(p * 1.4)}">
      <span style="width:58px;height:58px;padding:12px;box-sizing:border-box;border-radius:16px;background:${A2()}33;display:block">${(ICONS[it.icon] || ICONS.check)('#fff')}</span>
      <span style="flex:1;font:700 40px '${UI()}';color:#fff">${it.text}</span>
      ${it.cost ? `<span style="padding:8px 16px;border-radius:14px;background:${BAD()}22;color:${BAD()};font:800 32px '${UI()}';transform:scale(${tp.toFixed(3)});display:inline-block">${it.cost}</span>` : ''}</div>`;
  });
  let total = '';
  if (o.total_at != null && t >= o.total_at) {
    const tp = pop(t, o.total_at, .35), cnt = Math.round((o.total_from ?? 0) + ((o.total ?? 8) - (o.total_from ?? 0)) * cl((t - o.total_at) / .5));
    total = `<div style="margin-top:18px;display:flex;justify-content:space-between;align-items:center;padding:18px 24px;border-radius:22px;background:${BAD()};transform:scale(${tp.toFixed(3)})">
      <span style="font:800 40px '${UI()}';color:#fff">${o.total_label || 'Total'}</span><span style="font:800 52px '${HEAD()}';color:#fff">${o.total_prefix || ''}${cnt}${o.total_suffix || ' hrs'}</span></div>`;
  }
  return place(t, o, `<div style="${glass()}border-radius:34px;padding:24px">${o.heading ? `<div style="font:700 30px '${UI()}';color:rgba(255,255,255,.6);margin:4px 6px 18px;letter-spacing:.06em;text-transform:uppercase">${o.heading}</div>` : ''}${rows}${total}</div>`, o.w ?? 800);
};

/* pill badge with icon */
OV.badge = (t, o) => place(t, o, `<div style="display:inline-flex;align-items:center;gap:16px;padding:16px 30px 16px 18px;border-radius:999px;${o.bg ? `background:${o.bg};` : glass()}">
  <span style="width:52px;height:52px;padding:9px;box-sizing:border-box;border-radius:50%;background:${o.icon_bg || A1()};display:block">${(ICONS[o.icon || 'check'])(o.icon_color || '#111')}</span>
  <span style="font:800 ${o.size ?? 44}px '${UI()}';color:${o.color || '#fff'};white-space:nowrap">${o.text || ''}</span></div>`, o.w ?? 900);

/* "PLOT TWIST" style headline that slams in with a light streak */
OV.slam_text = (t, o) => {
  if (t < o.t0 || t > o.t1) return null;
  const k = t - o.t0, s = 1 + 1.6 * Math.pow(1 - cl(k / .14), 2), out = cl((o.t1 - t) / .12), sh = 1 - cl(k / .4);
  return el(`<div class="abs" style="left:0;width:1080px;top:${(o.y ?? .3) * 1920}px;text-align:center;transform:translateY(-50%) scale(${s.toFixed(3)}) rotate(${o.rot ?? -3}deg);opacity:${Math.min(cl(k / .06), out)}">
    <span style="display:inline-block;font:900 ${o.size ?? 150}px/0.95 '${HEAD()}';letter-spacing:-.04em;text-transform:uppercase;color:${o.color || '#fff'};
      text-shadow:0 0 ${40 * sh}px ${A1()},0 14px 40px rgba(0,0,0,.55);-webkit-text-stroke:${o.stroke ?? 0}px #000">${o.text}</span></div>`);
};

/* the comment call-to-action: a comment box types the keyword, sends, hearts fly */
OV.comment_cta = (t, o) => {
  const typeAt = o.type_at ?? o.t0 + .4, word = o.word || 'EDIT', n = Math.max(0, Math.min(word.length, Math.floor((t - typeAt) / .08) + 1));
  const sent = o.send_at != null && t >= o.send_at, sk = sent ? cl((t - o.send_at) / .35) : 0;
  let hearts = '';
  if (sent) for (let i = 0; i < 6; i++) { const q = cl((t - o.send_at - i * .07) / .9); if (q <= 0) continue;
    hearts += `<span style="position:absolute;right:${60 + (i % 3) * 30}px;top:${-q * 220 - i * 6}px;width:${46 - i * 3}px;height:${46 - i * 3}px;opacity:${1 - q};transform:rotate(${(i % 2 ? 1 : -1) * 18 * q}deg);display:block">${ICONS.heart(i % 2 ? BAD() : '#ff7aa8')}</span>`; }
  const typed = t >= typeAt ? word.slice(0, n) : '';
  const caret = !sent && Math.floor(t * 2.4) % 2 === 0 ? `<i style="display:inline-block;width:4px;height:46px;background:${A1()};margin-left:4px;vertical-align:middle"></i>` : '';
  const bubble = sent ? `<div style="display:flex;gap:18px;align-items:center;margin-bottom:20px;transform:translateY(${(1 - sk) * 30}px);opacity:${sk}">
      <span style="width:70px;height:70px;border-radius:50%;background:linear-gradient(135deg,${A2()},#3b82f6);display:block"></span>
      <div><div style="font:600 28px '${UI()}';color:rgba(255,255,255,.6)">${o.user || 'you'} · now</div><div style="font:800 46px '${UI()}';color:#fff">${word}</div></div></div>` : '';
  const html = `<div style="position:relative">${hearts}<div style="${glass(.82)}border-radius:34px;padding:26px 28px">
    ${o.heading ? `<div style="font:700 30px '${UI()}';color:rgba(255,255,255,.6);margin-bottom:18px;letter-spacing:.05em;text-transform:uppercase">${o.heading}</div>` : ''}${bubble}
    <div style="display:flex;align-items:center;gap:18px;padding:16px 18px 16px 30px;border-radius:999px;background:rgba(255,255,255,.08);border:1.5px solid rgba(255,255,255,.12)">
      <span style="flex:1;font:800 46px '${UI()}';color:${typed && !sent ? '#fff' : 'rgba(255,255,255,.4)'}">${sent ? 'Add a comment…' : (typed || 'Add a comment…')}${typed && !sent ? caret : ''}</span>
      <span style="width:76px;height:76px;padding:18px;box-sizing:border-box;border-radius:50%;background:${typed.length === word.length || sent ? A1() : 'rgba(255,255,255,.15)'};display:block;transform:scale(${sent ? 1 + .25 * (1 - sk) : 1})">${ICONS.send('#111')}</span></div></div></div>`;
  return place(t, o, html, o.w ?? 820);
};

/* back-layer editor UI for the zoom-out reveal (pair with plan.shrink) */
OV.editor_ui = (t, o) => {
  if (t < o.t0 || t > o.t1) return null;
  const k = t - o.t0, inK = cl(k / .5), out = cl((o.t1 - t) / .3), e = 1 - Math.pow(1 - inK, 3);
  const segs = o.clips || ['HOOK', 'PROBLEM', 'SOLUTION', 'HOW', 'TWIST'], cols = [A2(), '#3b82f6', A1(), '#ff9f1c', BAD()];
  const ph = cl(((t - o.t0) / Math.max(.1, o.t1 - o.t0)) * .5 + .45);
  const track = (y, h, kind) => `<div style="position:absolute;left:40px;right:40px;top:${y}px;height:${h}px;display:flex;gap:6px">${segs.map((s, i) =>
    `<div style="flex:${[1.1, 1.6, 1.3, 1.6, 1.4][i % 5]};border-radius:12px;background:${kind === 'v' ? cols[i % 5] + 'cc' : (kind === 'a' ? 'rgba(255,255,255,.14)' : cols[i % 5] + '55')};
      display:flex;align-items:center;padding-left:14px;font:800 22px '${UI()}';color:${kind === 'v' ? '#111' : 'rgba(255,255,255,.7)'};overflow:hidden">
      ${kind === 'v' ? s : kind === 'a' ? `<svg width="100%" height="${h - 10}"><path d="${Array.from({ length: 40 }, (_, j) => `M${j * 9} ${(h - 10) / 2 - (6 + ((j * 37 + i * 11) % 17))} v${2 * (6 + ((j * 37 + i * 11) % 17))}`).join(' ')}" stroke="rgba(255,255,255,.55)" stroke-width="4" stroke-linecap="round"/></svg>` : ''}</div>`).join('')}</div>`;
  const base = 1920 - 560 * e;
  return el(`<div class="abs" style="left:0;top:${base}px;width:1080px;height:560px;opacity:${out};${glass(.9)}border-radius:40px 40px 0 0">
    <div style="position:absolute;left:40px;top:26px;font:700 28px '${UI()}';color:rgba(255,255,255,.6);display:flex;gap:16px;align-items:center">${MARK(44, A1(), A2())}<span>${o.title || 'Cut To Edit · auto-edit'}</span></div>
    <div style="position:absolute;right:40px;top:26px;font:700 28px '${UI()}';color:${A1()}">${o.status || '● rendered'}</div>
    ${track(100, 84, 'v')}${track(198, 56, 't')}${track(268, 70, 'a')}${track(352, 56, 'm')}
    <div style="position:absolute;left:${40 + 1000 * ph}px;top:86px;width:4px;height:340px;background:#fff;box-shadow:0 0 14px #fff"><i style="position:absolute;left:-12px;top:-14px;width:28px;height:20px;border-radius:6px;background:#fff;display:block"></i></div>
    <div style="position:absolute;left:40px;bottom:40px;font:600 26px '${UI()}';color:rgba(255,255,255,.5)">${o.footer || 'cuts · captions · graphics · music · sfx'}</div></div>`);
};

/* the user's logo as a small corner watermark (whole video: t0 0, t1 999) */
OV.watermark = (t, o) => {
  if (t < (o.t0 ?? 0) || t > (o.t1 ?? 1e9)) return null;
  const pos = { tl: 'left:40px;top:60px', tr: 'right:40px;top:60px', bl: 'left:40px;bottom:80px', br: 'right:40px;bottom:80px' }[o.corner || 'tr'];
  return el(`<img class="abs" src="${(window.fileURL || (x => x))(o.src || '')}" style="${pos};width:${o.w ?? 150}px;opacity:${o.opacity ?? .85};filter:drop-shadow(0 4px 12px rgba(0,0,0,.35))">`);
};

/* ---------------- cards ---------------- */
const darkBG = (k, a2) => `<div class="abs" style="inset:0;background:radial-gradient(120% 80% at 50% 0%,${a2}55,transparent 60%),radial-gradient(90% 60% at 100% 100%,#3b82f633,transparent 60%),#07070c"></div>
  <div class="abs" style="inset:0;background-image:linear-gradient(rgba(255,255,255,.045) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.045) 1px,transparent 1px);background-size:72px 72px;transform:translateY(${(k * 24) % 72}px)"></div>`;

Object.assign(CARDS, {
 week_fail(t, c){                    // "posting daily feels impossible": a week of missed posts
  const k = t - c.t0, days = c.days || ['M', 'T', 'W', 'T', 'F', 'S', 'S'], x0 = c.x_from ?? c.t0 + .25, x1 = c.x_to ?? c.t1 - .6;
  let tiles = '';
  days.forEach((d, i) => {
    const ap = pop(t, c.t0 + .05 + i * .04, .3), xt = x0 + (x1 - x0) * i / Math.max(1, days.length - 1), xp = t >= xt ? pop(t, xt, .22) : 0;
    const posted = (c.posted || [0]).includes(i);
    tiles += `<div style="position:relative;width:128px;height:168px;border-radius:24px;${glass(.7)}transform:scale(${(.6 + .4 * ap).toFixed(3)});opacity:${cl(ap * 1.5)};display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px">
      <span style="font:700 34px '${UI()}';color:rgba(255,255,255,.65)">${d}</span>
      <span style="width:64px;height:64px;display:block;transform:scale(${xp.toFixed(3)})">${posted ? ICONS.check(A1()) : ICONS.x(BAD())}</span></div>`;
  });
  const st = c.stamp && t >= (c.stamp_at ?? c.t1 - .5) ? cl((t - (c.stamp_at ?? c.t1 - .5)) / .16) : -1;
  return darkBG(k, BAD()) + `<div class="abs" style="left:0;width:1080px;top:${c.head_y ?? 470}px;text-align:center;opacity:${cl(k / .2)};transform:translateY(${(1 - cl(k / .3)) * 30}px)">
      <div style="font:700 40px '${UI()}';color:rgba(255,255,255,.6);letter-spacing:.08em;text-transform:uppercase">${c.kicker || ''}</div>
      <div style="font:800 104px/1.05 '${HEAD()}';color:#fff;letter-spacing:-.03em;margin-top:14px">${c.headline || ''}</div></div>
    <div class="abs" style="left:0;width:1080px;top:${c.row_y ?? 820}px;display:flex;justify-content:center;gap:14px">${tiles}</div>
    ${st >= 0 ? `<div class="abs" style="left:0;width:1080px;top:${c.stamp_y ?? 1130}px;text-align:center;transform:rotate(-6deg) scale(${(1 + 1.2 * (1 - st)).toFixed(3)});opacity:${st}">
      <span style="display:inline-block;padding:16px 44px 20px;border:8px solid ${BAD()};border-radius:24px;font:900 112px/1 '${HEAD()}';color:${BAD()};letter-spacing:-.02em;text-transform:uppercase;background:rgba(7,7,12,.6)">${c.stamp}</span></div>` : ''}`;
 },
 logo_reveal(t, c){                  // brand reveal: mark spins in, wordmark wipes, tagline types word by word
  const k = t - c.t0, mk = pop(t, c.t0 + .05, .55), wm = cl((k - .35) / .45), sh = cl((k - .8) / .7);
  const words = c.tagline_words || []; let tag = '';
  if (words.length) tag = words.map(w => `<span style="opacity:${t >= w.t - .03 ? 1 : .14};transition:none">${w.w}</span>`).join(' ');
  else if (c.tagline) tag = c.tagline;
  let parts = '';
  for (let i = 0; i < 14; i++) { const a = i / 14 * 2 * Math.PI + .3, r = 160 + 280 * eo(cl((k - .1) / .8)), q = cl((k - .1) / .9);
    parts += `<div class="abs" style="left:${540 + r * Math.cos(a)}px;top:${(c.mark_y ?? 700) + r * Math.sin(a)}px;width:${10 + (i % 3) * 6}px;height:${10 + (i % 3) * 6}px;border-radius:50%;background:${i % 2 ? A1() : A2()};opacity:${(1 - q) * .9}"></div>`; }
  return darkBG(k, A2()) + parts + `<div class="abs" style="left:540px;top:${c.mark_y ?? 700}px;transform:translate(-50%,-50%) scale(${mk.toFixed(3)}) rotate(${(1 - cl(k / .55)) * -90}deg);filter:drop-shadow(0 20px 50px ${A2()}aa)">${MARK(c.mark_size ?? 260, A1(), A2())}</div>
    <div class="abs" style="left:0;width:1080px;top:${c.word_y ?? 920}px;text-align:center;clip-path:inset(0 ${(1 - eo(wm)) * 50}% 0 ${(1 - eo(wm)) * 50}%)">
      <span style="position:relative;display:inline-block">${WORDMARK(c.name || 'Cut To Edit', c.size ?? 150)}
        <i style="position:absolute;top:-10%;bottom:-10%;width:120px;left:${-20 + 120 * sh}%;background:linear-gradient(100deg,transparent,rgba(255,255,255,.55),transparent);transform:skewX(-18deg);display:${sh > 0 && sh < 1 ? 'block' : 'none'}"></i></span></div>
    <div class="abs" style="left:90px;width:900px;top:${c.tag_y ?? 1110}px;text-align:center;font:600 54px/1.3 '${UI()}';color:rgba(255,255,255,.88);opacity:${cl((k - .5) / .3)}">${tag}</div>
    ${c.chip ? `<div class="abs" style="left:540px;top:${c.chip_y ?? 1330}px;transform:translate(-50%,0) scale(${t >= (c.chip_at ?? c.t0 + 1) ? pop(t, c.chip_at ?? c.t0 + 1, .3).toFixed(3) : 0})">
      <span style="display:inline-flex;align-items:center;gap:14px;padding:14px 30px;border-radius:999px;background:${A1()};font:800 38px '${UI()}';color:#111"><span style="width:38px;height:38px;display:block">${ICONS.check('#111')}</span>${c.chip}</span></div>` : ''}`;
 },
 logo_end(t, c){                     // short end slate
  const k = t - c.t0;
  return darkBG(k, A2()) + `<div class="abs" style="left:540px;top:${c.mark_y ?? 760}px;transform:translate(-50%,-50%) scale(${pop(t, c.t0, .4).toFixed(3)})">${MARK(200, A1(), A2())}</div>
    <div class="abs" style="left:0;width:1080px;top:${c.word_y ?? 920}px;text-align:center;opacity:${cl(k / .25)}">${WORDMARK(c.name || 'Cut To Edit', 120)}</div>
    <div class="abs" style="left:0;width:1080px;top:${c.sub_y ?? 1080}px;text-align:center;font:700 48px '${UI()}';color:rgba(255,255,255,.75);opacity:${cl((k - .15) / .25)}">${c.sub || ''}</div>`;
 },
});

/* chat-app walkthrough drawn in the top part of the screen (back layer), speaker shrunk below via plan.shrink */
OV.chat_flow = (t, o) => {
  if (t < o.t0 || t > o.t1) return null;
  const k = t - o.t0, inK = eo(cl(k / .45)), out = cl((o.t1 - t) / .25), steps = o.steps || [];
  let cur = 0; steps.forEach((s, i) => { if (t >= s.t) cur = i; });
  const stepper = steps.map((s, i) => { const on = t >= s.t, act = i === cur && t >= s.t;
    return `<div style="display:flex;align-items:center;gap:10px;opacity:${on ? 1 : .4}"><span style="width:44px;height:44px;border-radius:50%;display:grid;place-items:center;font:800 24px '${UI()}';
      background:${on ? (act ? A1() : A2()) : 'rgba(255,255,255,.12)'};color:${on && act ? '#111' : '#fff'};transform:scale(${act ? 1 + .15 * (1 - cl((t - s.t) / .3)) : 1})">${on && !act ? '✓' : i + 1}</span>
      <span style="font:700 28px '${UI()}';color:#fff">${s.label}</span></div>`; }).join(`<i style="flex:1;height:3px;background:rgba(255,255,255,.15);display:block;margin:0 6px"></i>`);
  const s = steps[cur] || {}, sk = t >= (s.t ?? 0) ? cl((t - s.t) / .35) : 0, e = eo(sk);
  let body = '';
  if (s.kind === 'drop') {
    const fly = eo(cl((t - s.t) / .55)), landed = fly >= 1;
    body = `<div style="position:relative;height:430px">
      <div style="position:absolute;left:${560 - 470 * fly}px;top:${-40 + 230 * fly}px;transform:rotate(${(1 - fly) * 12}deg) scale(${1.1 - .1 * fly});display:flex;align-items:center;gap:18px;padding:20px 26px;border-radius:24px;background:#fff;box-shadow:0 20px 40px rgba(0,0,0,.4)">
        <span style="width:62px;height:62px;display:block">${ICONS.file(A2())}</span><div><div style="font:800 34px '${UI()}';color:#111">${o.file || 'raw_clip.mp4'}</div><div style="font:600 24px '${UI()}';color:#666">${o.file_meta || '42 sec · 1080p'}</div></div></div>
      <div style="position:absolute;left:0;right:0;bottom:0;padding:22px 30px;border-radius:999px;background:rgba(255,255,255,.08);border:2px ${landed ? 'solid ' + A1() : 'dashed rgba(255,255,255,.3)'};font:600 32px '${UI()}';color:rgba(255,255,255,.55)">${landed ? (o.prompt || 'Edit this with Cut To Edit') : 'Drop your clip here'}</div></div>`;
  } else if (s.kind === 'style') {
    const pick = s.pick ?? 0, pk = t >= (s.pick_at ?? s.t + .45) ? pop(t, s.pick_at ?? s.t + .45, .3) : 0;
    const tiles = (o.styles || ['Gen Z Chaos', 'Velvet', 'Neon Podcast', 'Notebook']).map((n, i) => {
      const g = [`linear-gradient(135deg,#ffe14d,#ff4fa3)`, `linear-gradient(135deg,#7a1426,#2a0610)`, `linear-gradient(135deg,#0b1a3a,#3de0ff)`, `linear-gradient(135deg,#f4ebe3,#d8c6b4)`][i % 4];
      const sel = i === pick && pk > 0, ap = pop(t, s.t + i * .06, .3);
      return `<div style="position:relative;height:190px;border-radius:24px;background:${g};transform:scale(${(ap * (sel ? 1 + .06 * pk : 1)).toFixed(3)});outline:${sel ? `6px solid ${A1()}` : 'none'};outline-offset:4px;
        display:flex;align-items:flex-end;padding:16px 18px;box-sizing:border-box;font:800 30px '${UI()}';color:${i === 3 ? '#222' : '#fff'}">${n}
        ${sel ? `<span style="position:absolute;right:14px;top:14px;width:46px;height:46px;border-radius:50%;background:${A1()};padding:9px;box-sizing:border-box;display:block">${ICONS.check('#111')}</span>` : ''}</div>`; }).join('');
    body = `<div style="font:700 32px '${UI()}';color:rgba(255,255,255,.7);margin-bottom:18px">Pick a style</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:20px">${tiles}</div>`;
  } else if (s.kind === 'preview') {
    const fr = (o.frames || ['HOOK', 'PROBLEM', 'SOLUTION', 'CTA']).map((n, i) => { const ap = pop(t, s.t + i * .09, .3);
      return `<div style="flex:1;height:300px;border-radius:20px;background:linear-gradient(180deg,${[A2(), '#3b82f6', '#ff9f1c', BAD()][i % 4]}88,#111);transform:translateY(${(1 - ap) * 40}px) scale(${ap.toFixed(3)});
        display:flex;flex-direction:column;justify-content:space-between;padding:14px;box-sizing:border-box"><span style="font:800 22px '${UI()}';color:#fff">#${i + 1}</span><span style="font:800 24px '${UI()}';color:#fff">${n}</span></div>`; }).join('');
    body = `<div style="font:700 32px '${UI()}';color:rgba(255,255,255,.7);margin-bottom:18px">Storyboard preview</div><div style="display:flex;gap:14px">${fr}</div>`;
  } else if (s.kind === 'done') {
    const ap = pop(t, s.t, .4); let conf = '';
    for (let i = 0; i < 18; i++) { const q = cl((t - s.t) / 1.1), a = i / 18 * 2 * Math.PI, r = 80 + 360 * eo(q);
      conf += `<i style="position:absolute;left:${470 + r * Math.cos(a)}px;top:${200 + r * Math.sin(a) + 120 * q * q}px;width:18px;height:10px;background:${[A1(), A2(), '#3b82f6', '#ff9f1c'][i % 4]};transform:rotate(${i * 40 + q * 300}deg);opacity:${1 - q};display:block"></i>`; }
    body = `<div style="position:relative;height:430px;display:grid;place-items:center">${conf}
      <div style="transform:scale(${ap.toFixed(3)});display:flex;flex-direction:column;align-items:center;gap:22px">
        <div style="position:relative;width:300px;height:300px;border-radius:40px;background:linear-gradient(135deg,${A2()},#3b82f6);display:grid;place-items:center;box-shadow:0 0 70px ${A2()}aa">
          <span style="width:120px;height:120px;display:block">${ICONS.play('#fff')}</span></div>
        <span style="display:inline-flex;align-items:center;gap:12px;padding:12px 28px;border-radius:999px;background:${A1()};font:800 40px '${UI()}';color:#111"><span style="width:38px;height:38px;display:block">${ICONS.check('#111')}</span>${o.done_text || 'Video ready'}</span></div></div>`;
  }
  return el(`<div class="abs" style="left:50px;width:980px;top:${(o.y ?? 120) + (1 - inK) * -60}px;opacity:${Math.min(inK, out)};${glass(.86)}border-radius:40px;padding:30px 34px 36px;box-sizing:border-box;font-family:'${UI()}'">
    <div style="display:flex;align-items:center;gap:14px;margin-bottom:26px"><span style="width:20px;height:20px;border-radius:50%;background:${A1()};display:block;box-shadow:0 0 14px ${A1()}"></span>
      <span style="font:700 30px '${UI()}';color:rgba(255,255,255,.75)">${o.app || 'Claude / ChatGPT'}</span></div>
    <div style="display:flex;align-items:center;margin-bottom:34px">${stepper}</div>
    <div style="opacity:${e};transform:translateY(${(1 - e) * 30}px)">${body}</div></div>`);
};

/* premium caption variant for CAP.pop: no thick outline, soft shadow, gentler bounce */
const _pop = window.CAP.pop;
window.CAP.pop = (t, c) => {
  const plan = window.PLAN || {};
  if ((c.variant || plan.caption_variant) !== 'clean') return _pop(t, c);
  const e = _pop(t, Object.assign({}, c));
  if (!e) return e;
  const n = e.firstElementChild ? e : e;
  n.style.textShadow = '0 6px 26px rgba(0,0,0,.55),0 2px 6px rgba(0,0,0,.6)';
  n.style.fontFamily = `'${V('capsFont', 'Poppins')}'`; n.style.fontWeight = '800'; n.style.letterSpacing = '-0.02em';
  n.style.transform = n.style.transform.replace(/rotate\([^)]*\)/, 'rotate(0deg)');
  n.querySelectorAll('span').forEach(s => { s.style.transform = s.style.transform.replace(/rotate\([^)]*\)/, 'rotate(0deg)'); });
  return n;
};
})();

/* ---------------- 'stack' captions: editorial word-by-word build (small lowercase lines + one big bold or
   italic-serif line, words blur in, a key word slowly turns accent colour, optional accent tag box) ----------------
   word fields: k: "s" small (default) | "b" big bold | "i" big italic serif;  br: true = new line;
   hl: true = turns accent colour after landing;  tag: true = small accent box.  Caption fields: y (top of block),
   hl_delay (s), dot (accent full stop on big lines), x (block centre 0-1). */
(function(){
const V = (k, d) => (window.__THEME && window.__THEME[k]) || d;
const cl = x => Math.max(0, Math.min(1, x));
const hexRgb = h => { h = String(h).replace('#', ''); return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)); };
const mix = (a, b, k) => { const A = hexRgb(a), B = hexRgb(b); return `rgb(${A.map((v, i) => Math.round(v + (B[i] - v) * k)).join(',')})`; };
window.CAP.stack = (t, c) => {
  if (t < c.t0 - .05 || t > c.t1 + .05) return null;
  const ws = (c.words || []).slice(); const out = cl((c.t1 + .05 - t) / .18);
  const lines = []; let cur = null;
  ws.forEach(w => { const k = w.k || 's'; if (!cur || w.br || cur.k !== k) { cur = { k, words: [] }; lines.push(cur); } cur.words.push(w); });
  const acc = c.accent || (window.PLAN || {}).caption_accent || V('accent', '#e8511f'), ink = V('ink', '#ffffff');
  const SANS = V('stackSans', 'Inter Tight'), SERIF = V('stackSerif', 'Playfair');
  const sz = { s: c.small ?? 46, b: c.big ?? 132, i: c.serif ?? 150 };
  let bigSeen = false, html = '';
  lines.forEach((ln, li) => {
    const txt = ln.words.map(w => w.w).join(' '), est = txt.length * (ln.k === 'b' ? .53 : ln.k === 'i' ? .43 : .5);
    const fs = Math.min(sz[ln.k], (c.max_w ?? 960) / Math.max(1, est));
    const align = ln.words[0].align || (ln.k !== 's' ? 'left' : (bigSeen ? (c.after_align || 'center') : 'left'));
    if (ln.k !== 's') bigSeen = true;
    const font = ln.k === 'b' ? `700 ${fs}px/0.98 '${SANS}'` : ln.k === 'i' ? `italic 500 ${fs}px/1.02 '${SERIF}'` : `500 ${fs}px/1.25 '${SANS}'`;
    const ls = ln.k === 'b' ? '-0.035em' : ln.k === 'i' ? '-0.01em' : '-0.005em';
    let inner = '';
    ln.words.forEach((w, wi) => {
      const k = cl((t - w.t + .02) / .16), on = t >= w.t - .02, e = 1 - Math.pow(1 - k, 3);
      let col = ink;
      if (w.hl) { const hk = cl((t - (w.t + (c.hl_delay ?? .9))) / .45); col = mix(ink, acc, hk); }
      let word = w.w;
      if ((c.dot ?? true) && ln.k !== 's' && /\.$/.test(word) && wi === ln.words.length - 1) word = word.slice(0, -1) + `<span style="color:${acc}">.</span>`;
      const style = `display:inline-block;visibility:${on ? 'visible' : 'hidden'};opacity:${e.toFixed(3)};filter:blur(${((1 - e) * (ln.k === 's' ? 6 : 12)).toFixed(1)}px);transform:translateY(${((1 - e) * 8).toFixed(1)}px);color:${col}`;
      inner += w.tag
        ? `<span style="${style};background:${acc};color:#fff;font:600 ${Math.round(fs * .78)}px/1.2 '${SANS}';padding:2px 12px 4px;border-radius:4px;margin:6px .1em 0">${word}</span> `
        : `<span style="${style}">${word}</span> `;
    });
    html += `<div style="text-align:${align};font:${font};letter-spacing:${ls};white-space:nowrap;margin-top:${li && ln.k !== 's' ? -2 : 0}px">${inner}</div>`;
  });
  return el(`<div class="abs" style="left:${(c.x ?? .5) * 1080}px;top:${c.y ?? 1180}px;transform:translateX(-50%);opacity:${out};text-shadow:0 2px 18px rgba(0,0,0,.45)">
    <div style="display:inline-block">${html}</div></div>`);
};
})();
