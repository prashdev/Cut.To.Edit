/* Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
   Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
   copy, redistribute, sell or publish modified versions of this code without written permission. */
/* Global caption tweaks (set by quick_change): plan.text_scale (1 = as designed) and plan.text_shift_y (px, + = lower).
   Works for every caption style: the finished caption is measured, then scaled around its own centre. */
(function () {
  const base = window.caption;
  window.caption = function (t, c) {
    const e = base(t, c), P = window.PLAN || {};
    if (e) e.dataset.cteCaption = '1';
    if (e && P.learned_font && ['Inter','Bebas','Anton','Marker','Caslon Cond'].includes(P.learned_font)) {
      for (const n of [e, ...e.querySelectorAll('*')]) n.style.fontFamily = P.learned_font;
    }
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
