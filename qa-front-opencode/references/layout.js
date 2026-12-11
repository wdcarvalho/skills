((scope) => {
  const mask = (t) => t.replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, '[REDACTED]').replace(/\+?\d[\d\s().-]{8,}\d/g, '[REDACTED]');
  const root = (scope && document.querySelector(scope)) || document.body;
  const shown = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0; };
  const name = (e) => { const t = mask((e.getAttribute('aria-label') || e.innerText || e.getAttribute('alt') || '').trim().replace(/\s+/g, ' ')).slice(0, 30); return `${e.tagName.toLowerCase()}${t ? `:"${t}"` : ''}`; };
  const rect = (e) => { const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; };
  const clippedByAncestor = (e) => { const r = e.getBoundingClientRect(); for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) { const s = getComputedStyle(a); if (/(hidden|clip|auto|scroll)/.test(s.overflow + s.overflowX + s.overflowY)) { const p = a.getBoundingClientRect(); if (r.right <= p.left || r.left >= p.right || r.bottom <= p.top || r.top >= p.bottom) return true; } } return false; };

  const leaves = [...root.querySelectorAll('*')].filter((e) => {
    if (!shown(e) || clippedByAncestor(e)) return false;
    const interactive = e.matches('button, a[href], input, select, textarea, [role=button], [role=checkbox], [role=switch], img, svg');
    const ownText = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    return interactive || ownText;
  }).filter((e, _, all) => !all.some((o) => o !== e && o.contains(e) && o.matches('button, a[href], [role=button], svg')));

  const overlaps = [];
  for (let i = 0; i < leaves.length && overlaps.length < 20; i++) {
    for (let j = i + 1; j < leaves.length; j++) {
      const a = leaves[i], b = leaves[j];
      if (a.contains(b) || b.contains(a)) continue;
      const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
      const w = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const h = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (w <= 2 || h <= 2) continue;
      const pa = getComputedStyle(a).position, pb = getComputedStyle(b).position;
      const positioned = (el) => { for (let x = el; x && !x.contains(el === a ? b : a); x = x.parentElement) if (getComputedStyle(x).position === 'absolute') return true; return false; };
      const pinned = (el) => { for (let x = el; x && x !== document.body; x = x.parentElement) if (['fixed', 'sticky'].includes(getComputedStyle(x).position)) return true; return false; };
      if ([pa, pb].some((p) => p === 'fixed' || p === 'sticky') || pinned(a) || pinned(b) || positioned(a) || positioned(b)) continue;
      const area = w * h, small = Math.min(ra.width * ra.height, rb.width * rb.height);
      if (area / small < 0.15) continue;
      overlaps.push({ a: name(a), b: name(b), overlapPx: [Math.round(w), Math.round(h)], rectA: rect(a), rectB: rect(b) });
    }
  }

  const overflow = [];
  for (const e of leaves) {
    const r = e.getBoundingClientRect();
    if (r.right > innerWidth + 1 || r.left < -1) { overflow.push({ el: name(e), kind: 'viewport', rect: rect(e) }); continue; }
    const card = e.parentElement && e.parentElement.closest('[class*=card], [class*=Card], [class*=border], li, article, section, [role=dialog]');
    if (!card) continue;
    const c = card.getBoundingClientRect();
    const out = Math.max(c.left - r.left, r.right - c.right, c.top - r.top, r.bottom - c.bottom);
    if (out > 2) overflow.push({ el: name(e), kind: 'container', container: name(card), outPx: Math.round(out), rect: rect(e), containerRect: rect(card) });
    if (overflow.length >= 20) break;
  }

  const misaligned = [];
  const inconsistentGap = [];
  const parents = new Set(leaves.map((e) => e.parentElement).filter(Boolean));
  for (const container of [...root.querySelectorAll('*')].filter(shown)) {
    const kids = [...container.children].filter(shown).filter((k) => getComputedStyle(k).position === 'static' || getComputedStyle(k).position === 'relative');
    if (kids.length < 3) continue;
    const rs = kids.map((k) => k.getBoundingClientRect());
    const vertical = rs.every((r, i) => i === 0 || r.top >= rs[i - 1].bottom - 1);
    const horizontal = rs.every((r, i) => i === 0 || r.left >= rs[i - 1].right - 1);
    if (vertical) {
      const lefts = rs.map((r) => r.left);
      const base = lefts.sort((x, y) => lefts.filter((v) => v === y).length - lefts.filter((v) => v === x).length)[0];
      const off = kids.filter((_, i) => { const d = Math.abs(rs[i].left - base); return d >= 1 && d <= 6; });
      if (off.length && off.length < kids.length / 2) misaligned.push({ container: name(container), axis: 'left', expected: Math.round(base), off: off.map((k) => ({ el: name(k), left: Math.round(k.getBoundingClientRect().left) })) });
      const gaps = rs.slice(1).map((r, i) => Math.round(r.top - rs[i].bottom));
      const mode = gaps.slice().sort((x, y) => gaps.filter((v) => v === y).length - gaps.filter((v) => v === x).length)[0];
      const bad = gaps.map((g, i) => ({ g, i })).filter(({ g }) => Math.abs(g - mode) >= 2 && Math.abs(g - mode) <= 12);
      if (gaps.length >= 3 && bad.length && bad.length < gaps.length / 2) inconsistentGap.push({ container: name(container), axis: 'vertical', usual: mode, odd: bad.map(({ g, i }) => ({ between: [name(kids[i]), name(kids[i + 1])], gap: g })) });
    } else if (horizontal) {
      const tops = rs.map((r) => r.top), mids = rs.map((r) => r.top + r.height / 2);
      const sameHeight = rs.every((r) => Math.abs(r.height - rs[0].height) <= 1);
      const ref = sameHeight ? tops : mids;
      const base = ref.slice().sort((x, y) => ref.filter((v) => Math.abs(v - y) < 0.5).length - ref.filter((v) => Math.abs(v - x) < 0.5).length)[0];
      const off = kids.filter((_, i) => { const d = Math.abs(ref[i] - base); return d >= 1 && d <= 6; });
      if (off.length && off.length < kids.length / 2) misaligned.push({ container: name(container), axis: sameHeight ? 'top' : 'center', off: off.map((k) => name(k)) });
      const gaps = rs.slice(1).map((r, i) => Math.round(r.left - rs[i].right));
      const mode = gaps.slice().sort((x, y) => gaps.filter((v) => v === y).length - gaps.filter((v) => v === x).length)[0];
      const bad = gaps.map((g, i) => ({ g, i })).filter(({ g }) => Math.abs(g - mode) >= 2 && Math.abs(g - mode) <= 12);
      if (gaps.length >= 3 && bad.length && bad.length < gaps.length / 2) inconsistentGap.push({ container: name(container), axis: 'horizontal', usual: mode, odd: bad.map(({ g, i }) => ({ between: [name(kids[i]), name(kids[i + 1])], gap: g })) });
    }
    if (misaligned.length >= 20 && inconsistentGap.length >= 20) break;
  }

  const popoverTriggers = [...root.querySelectorAll('[aria-haspopup], [aria-expanded], [data-state], [title], [data-tooltip], [popovertarget]')]
    .filter((e) => shown(e) && e.matches('button, a[href], [role=button], [tabindex], span, svg, [title]'))
    .map((e) => ({ el: name(e), how: e.hasAttribute('aria-haspopup') || e.hasAttribute('aria-expanded') || e.hasAttribute('popovertarget') ? 'click' : 'hover' }))
    .slice(0, 40);

  return { scope: scope || 'body', viewport: [innerWidth, innerHeight], overlaps, overflow: overflow.slice(0, 20), misaligned: misaligned.slice(0, 20), inconsistentGap: inconsistentGap.slice(0, 20), popoverTriggers };
})(typeof SCOPE === 'undefined' ? null : SCOPE)
