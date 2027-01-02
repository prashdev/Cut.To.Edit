'use strict';
(() => {
  const $ = id => document.getElementById(id), make = (tag, text, more) => Object.assign(document.createElement(tag), { textContent: text || '' }, more);
  const files = []; let song = null, kind = null, style = null, id = null, timer = 0, busy = 0, asked = false, shown = 'compose', songPick = false, lastVersion = 0;

  const CLOSED = 'Cut To Edit is not running any more. Start it again, and use the new page that opens.';
  const closed = () => fetch('api/here').then(r => !r.ok, () => true);
  async function api(path, body) {
    const r = await fetch('api/' + path, body === undefined ? {} : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).catch(() => { throw new Error(CLOSED); });
    const data = await r.json().catch(() => ({})); if (!r.ok) throw new Error(data.error || 'Something went wrong. Try again.'); return data;
  }
  const tell = text => { $('ask').textContent = text || ''; };
  function show(name, focus) {
    if (shown === name) return; shown = name;
    for (const s of ['compose', 'working', 'check', 'done', 'failed']) $(s).hidden = s !== name;
    if (focus) $(focus).focus(); scrollTo(0, 0);
  }

  /* ---------- files ---------- */
  function list() {
    $('files').replaceChildren(...files.map(f => {
      const li = make('li', '', { className: f.kind || '' }), name = make('span', f.name, { title: f.name }), state = make('small', f.error ? "can't use" : f.id ? (f.kind === 'song' ? 'song' : Math.round(f.seconds) + ' s') : Math.round(f.part * 100) + '%');
      const x = make('button', '×', { type: 'button', ariaLabel: 'Remove ' + f.name }); x.onclick = () => { f.gone = true; if (f.request) f.request.abort(); files.splice(files.indexOf(f), 1); if (song === f.id) song = null; list(); };
      li.append(name, state, x); return li;
    }));
  }
  function upload(file) {
    return new Promise(done => {
      const f = { name: file.name, part: 0 }; files.push(f); busy++; const x = f.request = new XMLHttpRequest();
      x.open('POST', 'api/upload?name=' + encodeURIComponent(file.name)); x.upload.onprogress = e => { f.part = e.loaded / (e.total || 1); list(); };
      x.onloadend = async () => {
        busy--; let data = {}; try { data = JSON.parse(x.responseText); } catch { /* stopped */ }
        if (x.status === 200 && !f.gone) { Object.assign(f, data); if (f.kind === 'song') { if (!$('song-step').hidden) setTimeout(question); for (const old of files.filter(o => o.kind === 'song' && o !== f)) files.splice(files.indexOf(old), 1); song = f.id; } }
        else if (!f.gone) { files.splice(files.indexOf(f), 1); tell(data.error || (await closed() ? CLOSED : `${f.name} could not be added. Try it once more.`)); }
        list(); done();
      };
      x.send(file); list();
    });
  }
  async function add(chosen) { tell(''); const wanted = songPick; songPick = false; for (const f of chosen) { await upload(f); if ($('ask').textContent === CLOSED) return; } if (wanted && song) question(); }
  $('add').onclick = () => { songPick = false; $('pick').accept = 'video/*,audio/*,.mkv,.m4a'; $('pick').click(); };
  $('song-own').onclick = () => { songPick = true; $('pick').accept = 'audio/*,.m4a'; $('pick').click(); };
  $('pick').onchange = e => { add([...e.target.files]); e.target.value = ''; };
  let depth = 0; const carries = e => [...(e.dataTransfer?.types || [])].includes('Files');
  addEventListener('dragenter', e => { if (carries(e)) { depth++; $('drop').hidden = shown !== 'compose'; } });
  addEventListener('dragleave', e => { if (carries(e) && --depth <= 0) { depth = 0; $('drop').hidden = true; } });
  addEventListener('dragover', e => { if (carries(e)) e.preventDefault(); });
  addEventListener('drop', e => { if (!carries(e)) return; e.preventDefault(); depth = 0; $('drop').hidden = true; if (shown === 'compose') add([...e.dataTransfer.files]); });

  /* ---------- the sentence ---------- */
  for (const [name, text, k] of [['Travel video', 'Make a travel video', 'travel'], ['Explainer', 'Make an explainer video', 'explainer']]) {
    const b = make('button', name, { type: 'button', className: 'soft' }); b.onclick = () => { $('sentence').value = text; kind = k; tell(''); $('sentence').focus(); }; $('examples').append(b);
  }
  $('sentence').oninput = () => { kind = null; asked = false; tell(''); };
  $('sentence').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('box').requestSubmit(); } };
  $('box').onsubmit = e => { e.preventDefault(); submit(); };
  for (const b of document.querySelectorAll('[data-song]')) b.onclick = () => { song = b.dataset.song; asked = true; submit(); };
  $('go').onclick = () => { asked = true; submit(); };
  $('place').onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); if (song) $('go').click(); else $('song-own').focus(); } };
  function question() {
    const have = !!song; $('song-step').hidden = false; $('place-row').hidden = kind !== 'travel'; $('go').hidden = !have; $('song-step').querySelector('.chips').hidden = have; $('song-h').hidden = have; $('song-note').hidden = have;
    (kind === 'travel' ? $('place') : have ? $('go') : $('song-own')).focus();
  }

  async function submit() {
    tell('');
    try {
      if (!$('sentence').value.trim()) { $('sentence').focus(); return tell('Say what you want to make, for example: Make a travel video.'); }
      if (busy) return tell('Your files are still being added. One moment.');
      const clips = files.filter(f => f.kind === 'clip').map(f => f.id);
      if (!clips.length) return tell('Drop your clips anywhere on this page, or press Add clips.');
      const read = await api('understand', { sentence: $('sentence').value }); kind = kind || read.kind;
      if (!kind) return tell('What kind of video is it? Press Travel video or Explainer below.');
      if (!asked && read.title) $('place').value = read.title;
      if (!song || (kind === 'travel' && !asked && !read.title)) return question();
      const w = await api('start', { sentence: $('sentence').value, kind, clips, song, style, graphics: $('graphics').value, title: kind === 'travel' ? $('place').value : '' });
      id = w.id; lastVersion = 0; $('song-step').hidden = true; follow(w);
    } catch (e) { tell(e.message); }
  }

  /* ---------- progress, storyboard, video ---------- */
  function follow(w) {
    clearTimeout(timer);
    if (w.state === 'working') {
      show('working', 'stage'); if ($('stage').textContent !== w.stage) $('stage').textContent = w.stage;
      const known = typeof w.percent === 'number' && w.stage === 'Making your video'; $('track').classList.toggle('known', known); $('track').firstElementChild.style.width = known ? w.percent + '%' : '';
      $('patience').textContent = known ? `${w.percent}%. This takes a few minutes. You can use your computer meanwhile.` : 'Everything happens on this computer. Keep this page open.';
      timer = setTimeout(async () => { try { follow(await api('job?id=' + id)); } catch (e) { fail(e.message); } }, 900); return;
    }
    if (w.state === 'failed') return fail(w.error);
    if (w.state === 'storyboard') {
      $('facts').textContent = `${Math.round(w.seconds)} seconds${w.title ? `, titled “${w.title}”` : ''}. Nothing is made until you say so.`;
      $('notes').replaceChildren(...w.notes.map(n => make('li', n)));
      if (w.version !== lastVersion) { lastVersion = w.version; $('board').replaceChildren(...Array.from({ length: w.frames }, (_, n) => { const li = make('li'); li.append(make('img', '', { src: `api/frame?id=${id}&n=${n}&v=${w.version}`, alt: `Moment ${n + 1} of ${w.frames}` })); return li; })); }
      $('choices').hidden = w.kind !== 'travel'; $('design').value = w.design || 'diary';
      $('openings').replaceChildren(...w.openings.map((label, n) => { const b = make('button', '', { type: 'button' }); b.append(make('img', '', { src: `api/opening?id=${id}&n=${n}`, alt: '' }), make('span', label)); b.setAttribute('aria-pressed', String(n === w.opening)); b.onclick = () => { if (n !== w.opening) ask('change', { change: 'opening', n }); }; return b; }));
      $('another').hidden = w.kind !== 'travel'; $('retitle').hidden = $('regraph').hidden = w.kind !== 'travel'; $('regraph').textContent = w.graphics === 'none' ? 'Add graphics' : 'Remove the graphics'; $('new-title').value = w.title || ''; $('retitle-form').hidden = true; show('check', 'check-h');
    }
    if (w.state === 'done') { $('video').src = `api/video?id=${id}&v=${w.version}`; $('download').href = `api/download?id=${id}`; $('saved').textContent = `Saved in your videos folder: ${w.saved}`; show('done', 'done-h'); }
  }
  function fail(text) { $('why').textContent = text || 'Something went wrong.'; show('failed', 'failed-h'); }
  const ask = (path, body) => api(`${path}?id=${id}`, body).then(follow).catch(e => fail(e.message));
  $('approve').onclick = () => ask('render', {});
  $('another').onclick = () => ask('change', { change: 'another' });
  $('design').onchange = () => ask('change', { change: 'design', design: $('design').value });
  $('regraph').onclick = () => ask('change', { change: 'graphics' });
  $('retry').onclick = () => ask('change', { change: 'again' });
  $('retitle').onclick = () => { $('retitle-form').hidden = false; $('new-title').focus(); };
  $('retitle-form').onsubmit = e => { e.preventDefault(); ask('change', { change: 'title', title: $('new-title').value }); };
  for (const b of document.querySelectorAll('.again')) b.onclick = () => { $('video').pause(); $('video').removeAttribute('src'); id = null; asked = false; song = files.find(f => f.kind === 'song')?.id || null; show('compose', 'sentence'); };

  /* ---------- a sentence from the website: filled in, never started ---------- */
  const said = new URLSearchParams(location.search);
  if (said.get('say')) { $('sentence').value = said.get('say').slice(0, 300); history.replaceState(null, '', '/'); tell('Now drop your clips anywhere on this page, or press Add clips.'); }

  /* ---------- what this computer can do ---------- */
  function engines(all) {
    const hf = all.hyperframes, say = $('engine-now'); if (hf.ready) { say.textContent = 'Drawn with HyperFrames on this computer.'; return; }
    say.textContent = 'Drawn by Cut To Edit itself. ' + (hf.node ? 'You can also use HyperFrames (free, about 115 MB). ' : '');
    if (!hf.node) return; const b = make('button', 'Add HyperFrames', { type: 'button', className: 'soft' }); say.append(b);
    b.onclick = async () => { $('engine-say').textContent = 'Adding it. This can take a minute.'; try { engines(await api('engine', { engine: 'hyperframes' })); $('engine-say').textContent = ''; } catch (e) { $('engine-say').textContent = e.message; } };
  }
  setInterval(async () => { if (shown === 'compose' && await closed()) tell(CLOSED); else if ($('ask').textContent === CLOSED) tell(''); }, 5000);
  api('about').then(a => {
    engines(a.engines); $('design').replaceChildren(...a.designs.map(d => make('option', d.label, { value: d.id })));
    for (const s of [{ id: null, label: 'Auto' }, ...a.styles]) {
      const b = make('button', s.label, { type: 'button', className: 'soft' }); b.setAttribute('aria-pressed', String(s.id === null));
      b.onclick = () => { style = s.id; for (const c of $('styles').children) c.setAttribute('aria-pressed', String(c === b)); $('style-help').textContent = s.id === 'reaction' ? 'Reaction & Gaming needs an AI to find the funny moments. Use it inside your AI app below; here the video is made with Auto.' : s.id ? 'Styles change the captions and graphics when somebody is talking. Travel videos keep your pictures clean.' : ''; }; $('styles').append(b); if (s.id && s.id === said.get('style')) b.click();
    }
    if (!a.ready) tell('Cut To Edit is not set up on this computer yet. Run: cuttoedit setup');
  }).catch(e => tell(e.message));
})();
