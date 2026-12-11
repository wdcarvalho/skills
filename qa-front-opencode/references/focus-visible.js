(() => {
  const mask = (t) => t.replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, '[REDACTED]').replace(/\+?\d[\d\s().-]{8,}\d/g, '[REDACTED]');
  const a = document.activeElement;
  if (!a || a === document.body) return { focused: null };
  const props = ['outlineStyle', 'outlineWidth', 'outlineColor', 'boxShadow', 'backgroundColor', 'borderColor', 'color', 'textDecorationLine'];
  const pick = (el) => { const s = getComputedStyle(el); return Object.fromEntries(props.map((p) => [p, s[p]])); };
  const focusedStyle = pick(a);
  const focusVisible = a.matches(':focus-visible');
  a.blur();
  const blurredStyle = pick(a);
  a.focus({ focusVisible: true });
  const changed = props.filter((p) => focusedStyle[p] !== blurredStyle[p]);
  const outlineShown = focusedStyle.outlineStyle !== 'none' && parseFloat(focusedStyle.outlineWidth) > 0;
  return {
    focused: `${a.getAttribute('role') || a.tagName.toLowerCase()}:"${mask((a.getAttribute('aria-label') || a.textContent || '').trim().slice(0, 40))}"`,
    focusVisible,
    indicatorVisible: outlineShown || changed.length > 0,
    changedOnFocus: changed,
  };
})()
