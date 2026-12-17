/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Global caption tweaks (set by quick_change): plan.text_scale (1 = as designed) and plan.text_shift_y (px, + = lower).
   Works for every caption style: the finished caption is measured, then scaled around its own centre. */
(function () {
  const base = window.caption;
  const rowCache = new WeakMap();
  function tokens(c, style) {
    let words = (c.words || []).slice();
    if (style === 'serif_header' && Array.isArray(c.lines)) {
      words = c.lines.flatMap(s => s.trim().split(/\s+/).map(w => ({w,t:c.t0})));
    }
    if (style === 'clock' && (c.time || c.note)) {
      const note = c.note ?? words.map(w => w.w).join(' ').replace(c.time, '');
      words = [c.time, ...note.split(/\s+/)].filter(Boolean).map(w => ({w,t:c.t0}));
    }
    if (c.accent && typeof c.accent === 'object' && c.accent.w)
      words.push({...c.accent,mark:'accent',t:c.accent.t ?? c.t0});
    return words;
  }
  function styledBlock(c, style) {
    const root = el('<div class="abs" style="inset:0"><div class="capsline"></div></div>');
    const line = root.firstElementChild;
    const sampleStage = document.getElementById('stage');
    const words = tokens(c,style);
    const hero = [].concat(c.hero || []).map(s => String(s).toLowerCase());
    const longest = words.reduce((a,b) => String(a.w).length >= String(b.w).length ? a : b,{w:''});
    for (const [i,word] of words.entries()) {
      const sample = {...c,style,t0:0,t1:4,words:[{...word,t:0}],text:String(word.w),
        __rowSample:true,lines:style==='serif_header'?[String(word.w)]:1,
        corners:[],footer:'',time:'',note:String(word.w),spread:0};
      if (typeof sample.accent === 'object') delete sample.accent;
      if (style==='clock' && !i) { sample.time=String(word.w); sample.note=''; }
      if (style==='lime' && !(hero.length ? hero.includes(String(word.w).toLowerCase()) : longest===word)) {
        sample.hero=['HERO']; sample.words.push({w:'HERO',t:0});
      }
      if (style==='lit' && word.mark==='accent') {
        sample.words=[]; sample.accent={...word,t:0};
      }
      const node = base(1,sample);
      if (!node) throw new Error('Cannot measure '+style+' caption');
      sampleStage.appendChild(node);
      const walker = document.createTreeWalker(node,NodeFilter.SHOW_TEXT);
      let text;
      while ((text=walker.nextNode()) && !text.textContent.trim()) {}
      if (!text) { node.remove(); throw new Error('No visible text in '+style+' caption'); }
      const span = document.createElement('span');
      const cs = getComputedStyle(text.parentElement);
      const raw = String(word.w);
      span.textContent = text.textContent.trim()===raw.toUpperCase() ? raw.toUpperCase() : raw;
      for (const key of ['fontFamily','fontStyle','fontWeight','color','textShadow','textTransform',
                         'webkitTextStroke','paintOrder','textDecoration','webkitTextFillColor'])
        span.style[key]=cs[key];
      if (cs.letterSpacing!=='normal') span.style.letterSpacing = parseFloat(cs.letterSpacing)/parseFloat(cs.fontSize)+'em';
      for (let n=text.parentElement;n && n!==sampleStage;n=n.parentElement) {
        const css=getComputedStyle(n);
        if (css.backgroundColor!=='rgba(0, 0, 0, 0)' || css.backgroundImage!=='none') {
          span.style.background=css.background;
          span.style.webkitBackgroundClip=css.webkitBackgroundClip;
          if (css.webkitBackgroundClip!=='text') {
            span.style.padding='.04em .12em';
            span.style.borderRadius=css.borderRadius;
          }
          break;
        }
      }
      span.dataset.at=word.t ?? c.t0;
      line.appendChild(span);
      node.remove();
    }
    return root;
  }
  function multi(t,c,style,rows) {
    if (window.__LAYER==='back' || t<c.t0-.05 || t>c.t1) return null;
    let cached=rowCache.get(c);
    if (!cached || cached.rows!==rows || cached.style!==style) {
      const block=styledBlock(c,style);
      if (window.PLAN.learned_font && ['Inter','Bebas','Anton','Marker','Caslon Cond'].includes(window.PLAN.learned_font))
        block.querySelectorAll('span').forEach(n=>n.style.fontFamily=window.PLAN.learned_font);
      arrange(block,rows);
      cached={rows,style,block};
      rowCache.set(c,cached);
    }
    const block=cached.block.cloneNode(true);
    block.style.opacity=Math.min(1,(c.t1-t)/.12);
    const bounce=['pop','stack','lime','th','pod','seam'].includes(style);
    for (const word of block.querySelectorAll('[data-at]')) {
      const u=Math.max(0,Math.min(1,(t-Number(word.dataset.at)+.025)/.14));
      word.style.opacity=u;
      word.style.transform=bounce?'scale('+(1-.3*(1-u)+.09*Math.sin(Math.PI*u))+')':'translateY('+((1-u)*8)+'px)';
    }
    return block;
  }
  function arrange(root, rows) {
    const line = root.querySelector('.capsline');
    if (!line || !Array.isArray(rows) || rows.length < 2 || rows.length > 3) return;
    const words = Array.from(line.children);
    if (words.length < rows.length) return;
    const stage = document.getElementById('stage');
    stage.appendChild(root);
    const widths = words.map(w => w.offsetWidth + 16);
    const sum = widths.reduce((a,b) => a+b, 0);
    let start = 0, remaining = sum;
    const weights = rows.map(row => 1 / row.size);
    for (let i=0; i<rows.length; i++) {
      const {center, size} = rows[i];
      const budget = remaining * weights[i] / weights.slice(i).reduce((a,b) => a+b, 0);
      let end = start+1, used = widths[start];
      while (end <= words.length - (rows.length-i) &&
             (i === rows.length-1 || used + widths[end]/2 <= budget)) {
        used += widths[end++];
      }
      const row = line.cloneNode(false);
      Object.assign(row.style, {top:center+'px', fontSize:size+'px', width:'max-content',
        whiteSpace:'nowrap', lineHeight:'1', left:'50%', transform:'translate(-50%,-50%)'});
      row.append(...words.slice(start,end));
      root.appendChild(row);
      if (row.offsetWidth > 990) row.style.transform += ' scaleX(' + (990/row.offsetWidth) + ')';
      row.dataset.fit = String(Math.min(1,990/row.offsetWidth));
      remaining -= used;
      start = end;
    }
    line.remove();
    root.remove();
  }
  window.caption = function (t, c) {
    const P = window.PLAN || {}, style=c.style || P.caption_style || 'lit';
    const custom = P.caption_rows?.length && (style!=='lit' || c.accent);
    const e = custom ? multi(t,c,style,P.caption_rows) : base(t,c);
    if (e) e.dataset.cteCaption = '1';
    if (e && P.learned_font && ['Inter','Bebas','Anton','Marker','Caslon Cond'].includes(P.learned_font)) {
      for (const n of [e, ...e.querySelectorAll('*')]) n.style.fontFamily = P.learned_font;
    }
    if (e && P.caption_rows?.length && !custom) arrange(e,P.caption_rows);
    const k = +(P.text_scale || 1), dy = +(P.text_shift_y || 0);
    if (!e || (Math.abs(k - 1) < 1e-3 && !dy)) return e;
    const st = document.getElementById('stage');
    st.appendChild(e);
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const n of [e, ...e.querySelectorAll('*')]) {
      const r = n.getBoundingClientRect();
      if (r.width < 2 || r.height < 2 || r.width > 1070 && r.height > 1900) continue;   // skip full-canvas wrappers
      x0 = Math.min(x0, r.left); y0 = Math.min(y0, r.top); x1 = Math.max(x1, r.right); y1 = Math.max(y1, r.bottom);
    }
    const box = e.getBoundingClientRect();
    st.removeChild(e);
    if (x1 > x0) {
      e.style.transformOrigin = `${(x0 + x1) / 2 - box.left}px ${(y0 + y1) / 2 - box.top}px`;
      if (Math.abs(k - 1) >= 1e-3) e.style.scale = String(k);
    }
    if (dy) e.style.translate = `0px ${dy}px`;
    return e;
  };
})();
