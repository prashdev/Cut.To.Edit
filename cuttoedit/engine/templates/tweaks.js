/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Global caption tweaks (set by quick_change): plan.text_scale (1 = as designed) and plan.text_shift_y (px, + = lower).
   Works for every caption style: the finished caption is measured, then scaled around its own centre. */
(function () {
  const base = window.caption;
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
    const e = base(t, c), P = window.PLAN || {};
    if (e) e.dataset.cteCaption = '1';
    if (e && P.learned_font && ['Inter','Bebas','Anton','Marker','Caslon Cond'].includes(P.learned_font)) {
      for (const n of [e, ...e.querySelectorAll('*')]) n.style.fontFamily = P.learned_font;
    }
    if (e && P.caption_rows?.length && !c.accent) arrange(e,P.caption_rows);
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
