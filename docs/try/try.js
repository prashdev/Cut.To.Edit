/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
'use strict';
(() => {
  const APP = 'http://127.0.0.1:8771/', FROM = 'https://raw.githubusercontent.com/prashdev/Cut.To.Edit/prompt-box-prototype/install/app.';
  const $ = id => document.getElementById(id), all = s => [...document.querySelectorAll(s)]; let style = '';
  const press = (list, on) => list.forEach(b => b.setAttribute('aria-pressed', String(b === on)));

  function link() { const q = new URLSearchParams({ say: $('sentence').value.trim() }); if (style) q.set('style', style); $('open').href = APP + '?' + q; }
  function os(name) {
    press(all('[data-os]'), all('[data-os]').find(b => b.dataset.os === name)); const win = name === 'windows';
    $('where').textContent = win ? 'Press the Windows key, type PowerShell and open it. Paste this line there and press Enter.' : 'Open Terminal (press Command and Space, then type Terminal). Paste this line there and press Enter.';
    $('c-app').textContent = win ? `irm ${FROM}ps1 | iex` : `curl -fsSL ${FROM}sh | bash`;
  }
  os(/Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent) ? 'mac' : 'windows');
  all('[data-os]').forEach(b => { b.onclick = () => os(b.dataset.os); });
  all('[data-style]').forEach(b => { b.onclick = () => { style = b.dataset.style; press(all('[data-style]'), b); link(); }; });
  all('[data-say]').forEach(b => { b.onclick = () => { $('sentence').value = b.dataset.say; $('ask').textContent = ''; link(); $('sentence').focus(); }; });
  all('.copy').forEach(b => { b.onclick = async () => { try { await navigator.clipboard.writeText(b.previousElementSibling.textContent); b.textContent = 'Copied'; } catch { b.textContent = 'Select and copy'; } setTimeout(() => { b.textContent = 'Copy'; }, 1800); }; });
  $('sentence').oninput = () => { $('ask').textContent = ''; link(); };
  $('sentence').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('box').requestSubmit(); } };
  $('box').onsubmit = e => {
    e.preventDefault(); if (!$('sentence').value.trim()) { $('ask').textContent = 'Say what you want to make, for example: Make a travel video.'; return $('sentence').focus(); }
    link(); $('next').hidden = false; $('next-h').focus(); $('next').scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  };
  addEventListener('dragover', e => e.preventDefault());
  addEventListener('drop', e => { e.preventDefault(); $('ask').textContent = 'Keep your clips ready. You drop them into the app on your computer, in the next step.'; });
  link();
})();
