/* Cut To Edit site: one rAF loop drives every scroll scene. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const ease = t => 1 - Math.pow(1 - t, 3);
  const progress = el => { const r = el.getBoundingClientRect(), span = el.offsetHeight - innerHeight; return clamp(-r.top / Math.max(1, span)); };

  requestAnimationFrame(() => requestAnimationFrame(() => document.documentElement.classList.add('loaded')));

  /* ---------- download button follows the visitor's OS ---------- */
  const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
  if (mac) $$('[data-download-primary]').forEach(a => { a.href = 'download/CutToEdit-Installer.zip'; a.textContent = 'Download free for Mac'; });
  $$('[data-download]').forEach(a => a.addEventListener('click', () => selectTab('desktop')));

  /* ---------- hero: copy lifts away, phone rises to centre, feature tags clip on ---------- */
  const stk = $('.stickers'), stickers = $$('.stickers img');
  const hero = $('.hero'), copy = $('.hero-copy'), phone = $('.hero-phone'), tags = $$('.hero-phone .tag'), end = $('.hero-end');
  let startY = 0;
  const measure = () => {
    if (reduce) return;
    phone.style.setProperty('--y', '0px');
    const pr = phone.getBoundingClientRect(), cb = copy.getBoundingClientRect().bottom;
    startY = Math.max(0, cb + 36 - pr.top);
  };
  measure(); addEventListener('resize', () => { measure(); sizeHow(); });
  if (reduce) { tags.forEach(t => t.classList.add('on')); end.classList.add('on'); }

  function heroFrame() {
    const p = progress(hero), e = ease(clamp(p / .42));
    copy.style.opacity = 1 - clamp(p / .22);
    copy.style.transform = `translateY(${-p * 260}px) scale(${1 - clamp(p / .22) * .06})`;
    stk.style.opacity = 1 - clamp(p / .3);
    stickers.forEach(im => im.style.setProperty('--py', `${-p * 600 * (+im.style.getPropertyValue('--k') || 1)}px`));
    phone.style.setProperty('--y', `${(1 - e) * startY}px`);
    phone.style.setProperty('--s', (.94 + e * .06).toFixed(4));
    tags.forEach((t, k) => t.classList.toggle('on', p > .4 + k * .08));
    end.classList.toggle('on', p > .86);
  }

  /* ---------- statement: each word lights up as you scroll ---------- */
  const scrub = $('.scrub'), st = $('.scrub-text');
  [...st.childNodes].forEach(n => {
    if (n.nodeType === 3) { const f = document.createDocumentFragment();
      n.textContent.split(/(\s+)/).forEach(t => { if (!t) return; if (/^\s+$/.test(t)) f.append(t); else { const sp = document.createElement('span'); sp.className = 'w'; sp.textContent = t; f.append(sp); } });
      n.replaceWith(f); }
    else { const sp = document.createElement('span'); sp.className = 'w'; n.replaceWith(sp); sp.append(n); }
  });
  const sw = $$('.w', st);
  function scrubFrame() { const p = progress(scrub); const n = Math.round(clamp((p - .08) / .75) * sw.length); sw.forEach((s, k) => s.classList.toggle('lit', k < n)); }

  /* ---------- how: cards slide sideways while the section is pinned ---------- */
  const how = $('.how'), track = $('.how-track');
  function sizeHow() { if (reduce) return; how.style.height = (Math.max(0, track.scrollWidth - innerWidth) + innerHeight * 1.4) + 'px'; }
  sizeHow();
  function howFrame() { const p = progress(how); track.style.transform = `translateX(${-clamp((p - .1) / .8) * Math.max(0, track.scrollWidth - innerWidth)}px)`; }


  /* ---------- editor timeline: the sequence edits itself as you scroll ---------- */
  const nle = $('.nle'), lanes = Object.fromEntries($$('.trk').map(t => [t.dataset.t, $('.lane', t)]));
  const wave = (n, seed) => { let x = seed, b = ''; for (let i = 0; i < n; i++) { x = (x * 9301 + 49297) % 233280; const h = 18 + (x / 233280) * 64 * (0.55 + 0.45 * Math.sin(i / 3)); b += `<rect x="${i * 4 + 1}" y="${50 - h / 2}" width="2" height="${h}" rx="1"/>`; }
    return `<svg viewBox="0 0 ${n * 4} 100" preserveAspectRatio="none" fill="#fff">${b}</svg>`; };
  const mk = (lane, l, w, cls, html, c) => { const d = document.createElement('div'); d.className = 'clip ' + (cls || ''); d.style.left = l + '%'; d.style.width = w + '%'; if (c) d.style.setProperty('--c', c); d.innerHTML = html || ''; lanes[lane].append(d); return d; };
  // raw take: speech with pauses between
  const raw = [[0, 13], [17, 31], [36, 50], [55, 68], [73, 86], [91, 100]];
  let acc = 0; const packed = raw.map(([a, b]) => { const l = acc; acc += b - a; return l; });
  const v1 = raw.map(([a, b], k) => mk('v1', a, b - a, 'thumb', '', '#3b3f73'));
  const a1 = raw.map(([a, b], k) => mk('a1', a, b - a, '', wave(30, k + 3), '#2f7d6f'));
  v1.forEach((c, k) => c.style.setProperty('--img', `url(media/${['before', 'sb0', 'sb1', 'sb3', 'sb4', 'sb5'][k]}.jpg)`));
  const gaps = raw.slice(0, -1).map(([a, b], k) => mk('v1', b, raw[k + 1][0] - b, 'gap', '<span>pause</span>'));
  const razors = raw.slice(1).map(([a]) => { const r = document.createElement('i'); r.className = 'razor'; lanes.v1.append(r); return r; });
  const caps = [[1, 8, 'SAY NO'], [10, 9, 'TO SLOP'], [21, 10, '2 DAYS?'], [33, 11, 'NOT ANYMORE'], [46, 9, '30 MIN'], [57, 16, 'CUT TO EDIT']].map(([l, w, t]) => mk('v2', l, w, '', `<span>${t}</span>`, 'var(--amber)'));
  const gfx = [[2, 20, 'Export window'], [27, 19, 'Checklist'], [50, 23, 'Logo reveal']].map(([l, w, t]) => { const c = mk('v3', l, w, '', `<span>${t}</span>`, 'var(--violet)');
    [8, 92].forEach(x => { const k = document.createElement('i'); k.className = 'kf'; k.style.left = x + '%'; c.append(k); }); return c; });
  const mus = [mk('a2', 0, 74, '', wave(90, 11) + '<span>Hype beat</span>', 'var(--teal)')];
  const sfx = [[1, 'whoosh'], [21, 'boom'], [27, 'pop'], [46, 'ding'], [50, 'swish']].map(([l, t]) => mk('a3', l, 5.5, '', `<span>${t}</span>`, 'var(--red)'));
  const status = $('.nle-status'), ntc = $('.nle-tc'), nph = $('.nle-ph'), ntr = $('.nle-tracks');
  const phase = (p, a, b) => clamp((p - a) / (b - a));
  function nleFrame() {
    const p = reduce ? 1 : progress(nle);
    v1.concat(a1).forEach(c => c.classList.add('on'));
    const showRaz = p > .08, cut = phase(p, .14, .3), e = ease(cut);
    razors.forEach(r => r.classList.toggle('on', showRaz && cut < 1));
    razors.forEach((r, k) => r.style.left = raw[k + 1][0] + '%');
    gaps.forEach(g => { g.classList.toggle('cut', p > .12); g.classList.toggle('on', p <= .12); });
    raw.forEach(([a], k) => { const l = a + (packed[k] - a) * e; v1[k].style.left = l + '%'; a1[k].style.left = l + '%'; });
    caps.forEach((c, k) => c.classList.toggle('on', p > .34 + k * .025));
    gfx.forEach((c, k) => c.classList.toggle('on', p > .5 + k * .035));
    mus.forEach(c => c.classList.toggle('on', p > .63));
    sfx.forEach((c, k) => c.classList.toggle('on', p > .7 + k * .02));
    const sweep = phase(p, .8, .97), labels = ['Ready', 'scissors|Cutting pauses', 'speech|Adding captions', 'sparkles|Motion graphics', 'music|Music + sound FX', 'clapper|Rendering', 'check|Done'];
    const st = p < .1 ? 0 : p < .32 ? 1 : p < .48 ? 2 : p < .62 ? 3 : p < .8 ? 4 : sweep < 1 ? 5 : 6;
    if (status.dataset.s != st) { status.dataset.s = st; const [ic, tx] = labels[st].includes('|') ? labels[st].split('|') : ['', labels[st]]; status.innerHTML = (ic ? `<img class="emo" src="emoji/${ic}.webp" alt=""> ` : '') + tx; status.classList.toggle('done', st === 6); }
    const lw = $('.lbl').offsetWidth, w = ntr.clientWidth - lw;
    nph.style.setProperty('--px', `${sweep * .74 * w}px`);
    const secs = sweep * 30; ntc.textContent = `00;00;${String(Math.floor(secs)).padStart(2, '0')};${String(Math.floor((secs % 1) * 30)).padStart(2, '0')}`;
  }
  nleFrame();

  /* ---------- nav goes dark over dark sections ---------- */
  const nav = $('.nav'), darks = $$('.scrub, .nle, .filmstrip, .race, .closing');
  function navFrame() { const on = darks.some(d => { const r = d.getBoundingClientRect(); return r.top <= 26 && r.bottom >= 26; }); nav.classList.toggle('dark', on); }

  /* ---------- bottom timeline: scroll = playhead + timecode ---------- */
  const tc = $('.tc'), php = $('.ph'), tl = $('.track');
  const fmtTC = s => `00:00:${String(Math.floor(s)).padStart(2, '0')}:${String(Math.floor((s % 1) * 30)).padStart(2, '0')}`;

  let last = -1;
  function frame() {
    const y = scrollY;
    if (y !== last) {
      last = y;
      if (!reduce) { heroFrame(); scrubFrame(); howFrame(); nleFrame(); }
      navFrame();
      const max = document.documentElement.scrollHeight - innerHeight, p = max > 0 ? y / max : 0;
      tc.textContent = fmtTC(p * 30); php.style.left = (p * tl.clientWidth) + 'px';
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  /* ---------- one-time reveals ---------- */
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { threshold: .3 });
  $$('.fade, .lanes, .phones').forEach(el => io.observe(el));

  /* ---------- videos play only while on screen ---------- */
  const vio = new IntersectionObserver(es => es.forEach(e => { const v = e.target; if (e.isIntersecting && !(reduce && v !== hv)) v.play().catch(() => {}); else v.pause(); }), { threshold: .2 });
  const hv = $('.hero-phone video');
  $$('video').forEach(v => vio.observe(v));

  /* ---------- hero sound toggle ---------- */
  const sb = $('.sound');
  sb.addEventListener('click', () => {
    hv.muted = !hv.muted; if (!hv.muted) { hv.currentTime = 0; hv.play(); }
    sb.setAttribute('aria-pressed', String(!hv.muted));
    sb.innerHTML = hv.muted ? '<img class="emo" src="emoji/mute.webp" alt=""> Tap for sound' : '<img class="emo" src="emoji/speaker.webp" alt=""> Sound on';
  });

  /* ---------- before / after ---------- */
  const ba = $('.ba-frame'), range = $('.ba-range');
  range.addEventListener('input', () => ba.style.setProperty('--p', range.value + '%'));
  new IntersectionObserver((es, o) => es.forEach(e => {
    if (!e.isIntersecting || reduce) return; o.disconnect();
    let t0 = null; const anim = now => { t0 ??= now; const q = Math.min(1, (now - t0) / 1600), v = 50 + Math.sin(q * Math.PI * 2) * 26 * (1 - q);
      ba.style.setProperty('--p', v + '%'); range.value = v; if (q < 1) requestAnimationFrame(anim); };
    requestAnimationFrame(anim);
  }), { threshold: .6 }).observe(ba);

  /* ---------- styles reel: drag with a little throw ---------- */
  const reel = $('.reel'); let down = false, sx = 0, sl = 0, lastX = 0, v = 0, moved = false;
  reel.addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse') return; down = true; moved = false; sx = lastX = e.clientX; sl = reel.scrollLeft; reel.classList.add('dragging'); reel.setPointerCapture(e.pointerId); });
  reel.addEventListener('pointermove', e => { if (!down) return; v = e.clientX - lastX; lastX = e.clientX; if (Math.abs(e.clientX - sx) > 4) moved = true; reel.scrollLeft = sl - (e.clientX - sx); });
  const stop = () => { if (!down) return; down = false;
    if (reduce) { reel.classList.remove('dragging'); return; }
    let vv = -v * 1.4; const glide = () => { reel.scrollLeft += vv; vv *= .92; if (Math.abs(vv) > .5) requestAnimationFrame(glide); else reel.classList.remove('dragging'); }; requestAnimationFrame(glide); };
  reel.addEventListener('pointerup', stop); reel.addEventListener('pointercancel', stop);
  reel.addEventListener('click', e => { if (moved) e.preventDefault(); }, true);

  /* ---------- install tabs (arrow keys move between them) ---------- */
  const tabs = $$('[role=tab]');
  function selectTab(name) { tabs.forEach(t => { const on = t.dataset.tab === name; t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1; $('#' + t.getAttribute('aria-controls')).hidden = !on; }); }
  tabs.forEach((t, k) => {
    t.addEventListener('click', () => selectTab(t.dataset.tab));
    t.addEventListener('keydown', e => { if (!['ArrowRight', 'ArrowLeft'].includes(e.key)) return;
      const n = tabs[(k + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length]; selectTab(n.dataset.tab); n.focus(); });
  });
  if (mac) selectTab('desktop');

  /* ---------- copy buttons ---------- */
  $$('.copy').forEach(b => b.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(b.previousElementSibling.textContent); b.textContent = 'Copied ✓'; b.classList.add('ok'); }
    catch { b.textContent = 'Select and copy'; }
    setTimeout(() => { b.textContent = 'Copy'; b.classList.remove('ok'); }, 1800);
  }));
})();
