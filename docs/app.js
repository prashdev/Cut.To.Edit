/* Cut To Edit site: caption-style reveals, scroll-as-timeline, pinned chat demo, springy media. */
(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];

  /* ---------- download button follows the visitor's OS ---------- */
  const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
  if (mac) $$('[data-download-primary]').forEach(a => {
    a.href = 'https://github.com/prashdev/cut-to-edit/releases/latest/download/CutToEdit-Installer.zip';
    a.textContent = 'Download for Claude (Mac)';
  });
  $$('[data-download]').forEach(a => a.addEventListener('click', () => selectTab('desktop')));

  /* ---------- hero: the headline builds like a caption, then the playhead makes the cut ---------- */
  const words = $$('.caption-build .cb-line > span'), ph = $('.playhead'), h1 = $('.caption-build');
  if (reduce) words.forEach(w => w.classList.add('on'));
  else {
    let i = 0;
    const box = h1.getBoundingClientRect();
    const step = () => {
      if (i >= words.length) {
        ph.style.opacity = 0;
        setTimeout(() => $('.cut-word').classList.add('cut'), 250);
        return;
      }
      const w = words[i], r = w.getBoundingClientRect();
      ph.style.opacity = 1; ph.style.transition = 'left .22s cubic-bezier(.6,0,.3,1), top .22s, height .22s';
      ph.style.left = (r.right - box.left + 4) + 'px'; ph.style.top = (r.top - box.top) + 'px'; ph.style.height = r.height + 'px';
      w.classList.add('on'); i++;
      setTimeout(step, w.closest('.cb-b, .cb-i') ? 300 : 150);
    };
    setTimeout(step, 350);
  }

  /* ---------- section headings reveal word by word (the product's caption style) ---------- */
  $$('.reveal-words').forEach(h => {
    const txt = h.textContent.trim(); h.setAttribute('aria-label', txt); h.textContent = '';
    txt.split(/\s+/).forEach((t, k) => {
      const s = document.createElement('span'); s.textContent = t; s.setAttribute('aria-hidden', 'true');
      s.style.cssText = 'display:inline-block;white-space:pre';
      if (!reduce) { s.style.opacity = 0; s.style.filter = 'blur(10px)'; s.style.transform = 'translateY(.2em)';
        s.style.transition = `opacity .35s ${k * 70}ms, filter .4s ${k * 70}ms, transform .55s cubic-bezier(.34,1.56,.64,1) ${k * 70}ms`; }
      h.appendChild(s); h.appendChild(document.createTextNode(' '));
    });
  });
  const io = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    const t = e.target;
    if (t.classList.contains('reveal-words')) $$('span', t).forEach(s => { s.style.opacity = 1; s.style.filter = 'none'; s.style.transform = 'none'; });
    if (t.classList.contains('cost-list')) revealCosts(t);
    if (t.tagName === 'VIDEO' && !reduce) t.play().catch(() => {});
    io.unobserve(t);
  }), { threshold: .35 });
  $$('.reveal-words, .cost-list, .closing video, .phone-pain video').forEach(el => io.observe(el));

  /* ---------- the cost list adds up ---------- */
  function revealCosts(list) {
    const items = $$('li', list);
    items.forEach((li, k) => setTimeout(() => li.classList.add('in'), reduce ? 0 : k * 260));
    const n = $('[data-count-to]', list), to = +n.dataset.countTo;
    const t0 = performance.now() + (reduce ? 0 : items.length * 260 - 200);
    const tick = now => { const q = Math.min(1, Math.max(0, (now - t0) / 700)); n.textContent = Math.round(to * (1 - Math.pow(1 - q, 3))); if (q < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }

  /* ---------- the page is a 30-second timeline: scroll = playhead + timecode ---------- */
  const tc = $('.tc'), php = $('.ph'), track = $('.track');
  const fmtTC = s => { const f = Math.floor((s % 1) * 30), x = Math.floor(s); return `00:00:${String(x).padStart(2, '0')}:${String(f).padStart(2, '0')}`; };

  /* ---------- pinned chat: scroll position decides which question we're on ---------- */
  const how = $('.how'), steps = $$('.steps li'), msgs = $$('.msg[data-at]'), doneVid = $('.msg.done video');
  const pinned = () => getComputedStyle($('.how-sticky')).position === 'sticky';
  if (!pinned()) msgs.forEach(m => m.classList.add('show'));
  function updateHow() {
    if (!pinned()) return;
    const r = how.getBoundingClientRect(), span = how.offsetHeight - innerHeight;
    const p = Math.min(1, Math.max(0, -r.top / Math.max(1, span))), at = p * 6.6;
    steps.forEach((li, k) => li.classList.toggle('on', at >= +li.dataset.step && at < +li.dataset.step + 1 || (k === steps.length - 1 && at >= 6)));
    msgs.forEach(m => { const show = at >= +m.dataset.at; if (show !== m.classList.contains('show')) m.classList.toggle('show', show); });
    if (doneVid) { if (at >= 6) doneVid.play().catch(() => {}); else doneVid.pause(); }
  }

  /* ---------- springy media: elements lag behind fast scrolling and bounce back ---------- */
  const springs = $$('[data-bounce]').map(el => ({ el, k: +el.dataset.bounce || 1, y: 0, v: 0, base: getComputedStyle(el).transform }));
  let lastY = scrollY, vel = 0;
  function frame() {
    const y = scrollY, d = y - lastY; lastY = y;
    vel = vel * .8 + d * .2;
    if (!reduce) springs.forEach(s => {
      const target = Math.max(-40, Math.min(40, -vel * 1.6 * s.k));
      s.v += (target - s.y) * .12; s.v *= .72; s.y += s.v;
      const rect = s.el.getBoundingClientRect();
      if (rect.bottom < -200 || rect.top > innerHeight + 200) return;
      s.el.style.translate = `0 ${s.y.toFixed(2)}px`;
      s.el.style.rotate = `${(s.y * .04).toFixed(3)}deg`;
    });
    const max = document.documentElement.scrollHeight - innerHeight, p = max > 0 ? y / max : 0;
    tc.textContent = fmtTC(p * 30);
    php.style.left = (p * track.clientWidth) + 'px';
    updateHow();
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  /* ---------- hero sound toggle ---------- */
  const hv = $('.phone-hero video'), sb = $('.sound');
  sb.addEventListener('click', () => { hv.muted = !hv.muted; if (!hv.muted) { hv.currentTime = 0; hv.play(); } sb.setAttribute('aria-pressed', String(!hv.muted)); sb.textContent = hv.muted ? 'Sound on' : 'Sound off'; });
  if (reduce) hv.pause();

  /* ---------- before / after ---------- */
  const ba = $('.ba-frame'), range = $('.ba-range');
  range.addEventListener('input', () => ba.style.setProperty('--p', range.value + '%'));
  // a single nudge when it comes into view, so people see it's draggable
  new IntersectionObserver((es, o) => es.forEach(e => {
    if (!e.isIntersecting || reduce) return; o.disconnect();
    let t0 = null; const anim = now => { t0 ??= now; const q = Math.min(1, (now - t0) / 1400), v = 50 + Math.sin(q * Math.PI * 2) * 22 * (1 - q);
      ba.style.setProperty('--p', v + '%'); range.value = v; if (q < 1) requestAnimationFrame(anim); };
    requestAnimationFrame(anim);
  }), { threshold: .6 }).observe(ba);

  /* ---------- styles reel: drag to scroll with a little throw ---------- */
  const reel = $('.reel'); let down = false, sx = 0, sl = 0, lastX = 0, v = 0, moved = false;
  reel.addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse') return; down = true; moved = false; sx = lastX = e.clientX; sl = reel.scrollLeft; reel.classList.add('dragging'); reel.setPointerCapture(e.pointerId); });
  reel.addEventListener('pointermove', e => { if (!down) return; v = e.clientX - lastX; lastX = e.clientX; if (Math.abs(e.clientX - sx) > 4) moved = true; reel.scrollLeft = sl - (e.clientX - sx); });
  const end = () => { if (!down) return; down = false; reel.classList.remove('dragging');
    if (!reduce) { let vv = -v * 1.4; const glide = () => { reel.scrollLeft += vv; vv *= .92; if (Math.abs(vv) > .5) requestAnimationFrame(glide); }; requestAnimationFrame(glide); } };
  reel.addEventListener('pointerup', end); reel.addEventListener('pointercancel', end);
  reel.addEventListener('click', e => { if (moved) e.preventDefault(); }, true);

  /* ---------- install tabs (arrow keys move between them) ---------- */
  const tabs = $$('[role=tab]');
  function selectTab(name) {
    tabs.forEach(t => { const on = t.dataset.tab === name; t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1; $('#' + t.getAttribute('aria-controls')).hidden = !on; });
  }
  tabs.forEach((t, k) => {
    t.addEventListener('click', () => selectTab(t.dataset.tab));
    t.addEventListener('keydown', e => { if (!['ArrowRight', 'ArrowLeft'].includes(e.key)) return;
      const n = tabs[(k + (e.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length]; selectTab(n.dataset.tab); n.focus(); });
  });
  $$('[data-tab-link]').forEach(a => a.addEventListener('click', () => selectTab(a.dataset.tabLink)));

  /* ---------- copy buttons ---------- */
  $$('.copy').forEach(b => b.addEventListener('click', async () => {
    try { await navigator.clipboard.writeText(b.previousElementSibling.textContent); b.textContent = 'Copied'; b.classList.add('ok'); }
    catch { b.textContent = 'Select and copy'; }
    setTimeout(() => { b.textContent = 'Copy'; b.classList.remove('ok'); }, 1800);
  }));
})();
