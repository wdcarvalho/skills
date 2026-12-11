(() => {
  const mask = (t) => t.replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, '[REDACTED]').replace(/\+?\d[\d\s().-]{8,}\d/g, '[REDACTED]');
  const ctx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = (c) => { ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = '#000'; ctx.fillStyle = c; ctx.fillRect(0, 0, 1, 1); return [...ctx.getImageData(0, 0, 1, 1).data]; };
  const lum = (r) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r[0]) + 0.7152 * f(r[1]) + 0.0722 * f(r[2]); };
  const visible = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0; };
  const bgOf = (e) => { for (let a = e; a; a = a.parentElement) { const c = getComputedStyle(a).backgroundColor; if (rgba(c)[3] === 255) return c; if (getComputedStyle(a).backgroundImage !== 'none') return null; } return getComputedStyle(document.body).backgroundColor; };
  const label = (e) => mask((e.getAttribute('aria-label') || e.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40));
  const sel = (e) => { const r = e.getAttribute('role') || e.tagName.toLowerCase(); const n = label(e); return n ? `${r}:"${n}"` : r; };

  const contrast = [];
  const seenContrast = new Set();
  for (const e of document.querySelectorAll('body *')) {
    if (['SCRIPT', 'STYLE', 'SVG', 'PATH'].includes(e.tagName.toUpperCase())) continue;
    const own = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!own || !visible(e)) continue;
    const s = getComputedStyle(e);
    const bg = bgOf(e);
    if (!bg) continue;
    const fg = rgba(s.color);
    if (fg[3] < 255) continue;
    const l1 = lum(fg), l2 = lum(rgba(bg));
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    const px = parseFloat(s.fontSize), bold = +s.fontWeight >= 700;
    const large = px >= 24 || (bold && px >= 18.66);
    const min = large ? 3 : 4.5;
    const key = `${s.color}|${bg}|${px}`;
    if (ratio < min && !seenContrast.has(key)) {
      seenContrast.add(key);
      contrast.push({ text: label(e), fontSize: px, ratio: +ratio.toFixed(2), min, color: s.color, background: bg, count: 0 });
    }
    if (ratio < min) contrast.find((c) => `${c.color}|${c.background}|${c.fontSize}` === key).count++;
  }

  const clipped = [];
  for (const t of document.querySelectorAll('svg text')) {
    const svg = t.ownerSVGElement;
    if (!svg || !visible(svg) || !t.textContent.trim()) continue;
    if (getComputedStyle(svg).overflow !== 'hidden' && getComputedStyle(svg).overflow !== 'clip') continue;
    const vb = svg.viewBox.baseVal;
    if (!vb || !vb.width) continue;
    const b = t.getBBox();
    if (b.x < vb.x - 0.5 || b.y < vb.y - 0.5 || b.x + b.width > vb.x + vb.width + 0.5 || b.y + b.height > vb.y + vb.height + 0.5)
      clipped.push({ kind: 'svg-text', text: mask(t.textContent.trim()), bbox: [Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)], viewBox: [vb.x, vb.y, vb.width, vb.height] });
  }
  for (const e of document.querySelectorAll('body *')) {
    if (!visible(e) || e.children.length > 0 || !e.textContent.trim()) continue;
    const s = getComputedStyle(e);
    if (!['hidden', 'clip'].includes(s.overflowX) && !['hidden', 'clip'].includes(s.overflow)) continue;
    if (e.scrollWidth > e.clientWidth + 1)
      clipped.push({ kind: s.textOverflow === 'ellipsis' ? 'ellipsis' : 'cut', text: mask(e.textContent.trim().slice(0, 60)), scrollWidth: e.scrollWidth, clientWidth: e.clientWidth, title: e.getAttribute('title') || null });
  }

  const unnamed = [];
  for (const e of document.querySelectorAll('button, a[href], input:not([type=hidden]), select, textarea, [role=button], [role=link], [role=tab], [role=checkbox], [role=switch], [role=combobox]')) {
    if (!visible(e)) continue;
    const id = e.id && document.querySelector(`label[for="${CSS.escape(e.id)}"]`);
    const name = (e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') && document.getElementById(e.getAttribute('aria-labelledby'))?.textContent || e.textContent || e.getAttribute('title') || e.getAttribute('placeholder') || (id && id.textContent) || e.closest('label')?.textContent || e.querySelector('img[alt]')?.alt || '').trim();
    if (!name) unnamed.push(mask(e.outerHTML.slice(0, 120)));
  }

  const ariaState = [];
  for (const e of document.querySelectorAll('[aria-controls]')) {
    if (!visible(e)) continue;
    const ids = e.getAttribute('aria-controls').split(/\s+/).filter(Boolean);
    if (e.getAttribute('aria-expanded') === 'true' && ids.length && ids.every((id) => !document.getElementById(id))) ariaState.push({ kind: 'expanded-target-missing', control: sel(e), expanded: e.getAttribute('aria-expanded') });
  }
  const stateAttrs = ['aria-pressed', 'aria-selected', 'aria-current', 'aria-checked', 'aria-expanded'];
  const groups = new Map();
  for (const e of document.querySelectorAll('button, [role=button], a[href]')) {
    if (!visible(e) || !e.parentElement) continue;
    const key = e.parentElement;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(e);
  }
  for (const [, items] of groups) {
    if (items.length < 2 || items.length > 8) continue;
    if (items.some((e) => stateAttrs.some((a) => e.hasAttribute(a)) || ['tab', 'radio', 'menuitemradio', 'option'].includes(e.getAttribute('role')))) continue;
    const tokens = items.map((e) => new Set(e.classList));
    const similar = tokens.every((t) => { const inter = [...t].filter((c) => tokens[0].has(c)).length; return inter / Math.max(t.size, tokens[0].size, 1) >= 0.7; });
    if (!similar || items.some((e) => e.tagName !== items[0].tagName)) continue;
    const looks = items.map((e) => { const st = getComputedStyle(e); return `${st.backgroundColor}|${st.color}|${st.fontWeight}|${st.borderBottomColor}`; });
    const counts = looks.reduce((m, l) => m.set(l, (m.get(l) || 0) + 1), new Map());
    const odd = looks.findIndex((l) => counts.get(l) === 1);
    if (counts.size === 2 && odd >= 0 && items.length - 1 === counts.get(looks[(odd + 1) % items.length]))
      ariaState.push({ kind: 'selected-look-without-state', group: items.map(sel), highlighted: sel(items[odd]) });
  }

  const imgsNoAlt = [...document.querySelectorAll('img')].filter((i) => visible(i) && !i.hasAttribute('alt')).map((i) => i.src.split('?')[0].slice(-60));
  const live = [...document.querySelectorAll('[role=alert], [role=status], [aria-live]:not([aria-live=off]), [data-sonner-toast], .toast, [class*=toast]')].filter((e) => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && getComputedStyle(e).display !== 'none'; }).map((e) => mask(e.innerText.trim())).filter(Boolean);

  return {
    url: location.href,
    viewport: [innerWidth, innerHeight],
    horizontalScroll: document.documentElement.scrollWidth > innerWidth,
    contrast,
    clipped,
    unnamedControls: unnamed.slice(0, 20),
    ariaState: ariaState.slice(0, 20),
    imagesWithoutAlt: imgsNoAlt.slice(0, 20),
    liveMessages: live,
  };
})()
