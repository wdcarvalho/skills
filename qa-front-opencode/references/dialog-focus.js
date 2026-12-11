(() => {
  const mask = (t) => t.replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, '[REDACTED]').replace(/\+?\d[\d\s().-]{8,}\d/g, '[REDACTED]');
  const a = document.activeElement;
  const dialog = document.querySelector('[role=dialog], [role=alertdialog], dialog[open]');
  return {
    dialogOpen: !!dialog,
    focusInsideDialog: !!(dialog && a && dialog.contains(a)),
    focusOnBody: a === document.body || a === null,
    focused: a && a !== document.body ? `${a.getAttribute('role') || a.tagName.toLowerCase()}:"${mask((a.getAttribute('aria-label') || a.textContent || '').trim().slice(0, 40))}"` : null,
  };
})()
