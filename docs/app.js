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
    phone.style.setProperty('--y', `${(1 - e) * startY}px`);
    phone.style.setProperty('--s', (.94 + e * .06).toFixed(4));
    tags.forEach((t, k) => t.classList.toggle('on', p > .4 + k * .08));
    end.classList.toggle('on', p > .86);
  }

  /* ---------- statement: each word lights up as you scroll ---------- */
  const scrub = $('.scrub'), st = $('.scrub-text');
  st.innerHTML = st.textContent.trim().split(/\s+/).map(w => `<span>${w}</span>`).join(' ');
  const sw = $$('span', st);
  function scrubFrame() { const p = progress(scrub); const n = Math.round(clamp((p - .08) / .75) * sw.length); sw.forEach((s, k) => s.classList.toggle('lit', k < n)); }

  /* ---------- how: cards slide sideways while the section is pinned ---------- */
  const how = $('.how'), track = $('.how-track');
  function sizeHow() { if (reduce) return; how.style.height = (Math.max(0, track.scrollWidth - innerWidth) + innerHeight * 1.4) + 'px'; }
  sizeHow();
  function howFrame() { const p = progress(how); track.style.transform = `translateX(${-clamp((p - .1) / .8) * Math.max(0, track.scrollWidth - innerWidth)}px)`; }

  /* ---------- nav goes dark over dark sections ---------- */
  const nav = $('.nav'), darks = $$('.scrub, .race, .closing');
  function navFrame() { const on = darks.some(d => { const r = d.getBoundingClientRect(); return r.top <= 26 && r.bottom >= 26; }); nav.classList.toggle('dark', on); }

  /* ---------- bottom timeline: scroll = playhead + timecode ---------- */
  const tc = $('.tc'), php = $('.ph'), tl = $('.track');
  const fmtTC = s => `00:00:${String(Math.floor(s)).padStart(2, '0')}:${String(Math.floor((s % 1) * 30)).padStart(2, '0')}`;

  let last = -1;
  function frame() {
    const y = scrollY;
    if (y !== last) {
      last = y;
      if (!reduce) { heroFrame(); scrubFrame(); howFrame(); }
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
    sb.innerHTML = hv.muted ? '<span aria-hidden="true">🔇</span> Tap for sound' : '<span aria-hidden="true">🔊</span> Sound on';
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
