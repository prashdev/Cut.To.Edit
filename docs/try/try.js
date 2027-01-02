/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
'use strict';
(() => {
  const APP = 'http://127.0.0.1:8771/', FROM = 'uvx --python 3.12 --from git+https://github.com/prashdev/Cut.To.Edit@prompt-box-prototype cuttoedit ';
  const $ = id => document.getElementById(id), all = s => [...document.querySelectorAll(s)]; let style = '';
  const press = (list, on) => list.forEach(b => b.setAttribute('aria-pressed', String(b === on)));

  function link() { const q = new URLSearchParams({ say: $('sentence').value.trim() }); if (style) q.set('style', style); $('open').href = APP + '?' + q; }
  function os(name) {
    press(all('[data-os]'), all('[data-os]').find(b => b.dataset.os === name)); const win = name === 'windows';
    $('where').textContent = `Open ${win ? 'PowerShell' : 'Terminal'} and paste these two lines, one after the other. The download is about 800 MB.`;
    $('c-uv').textContent = win ? 'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"; $env:Path = "$env:USERPROFILE\\.local\\bin;$env:Path"' : 'curl -LsSf https://astral.sh/uv/install.sh | sh; export PATH="$HOME/.local/bin:$PATH"';
    $('c-setup').textContent = FROM + 'setup'; $('c-app').textContent = FROM + 'app';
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
