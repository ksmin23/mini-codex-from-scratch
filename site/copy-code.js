// MyST renders the copy button before React attaches its handlers.
(() => {
  const resets = new WeakMap();

  function showResult(button, copied) {
    clearTimeout(resets.get(button));
    button.title = copied ? 'Copied!' : 'Copy failed';
    button.setAttribute('aria-pressed', String(copied));
    resets.set(button, setTimeout(() => {
      button.title = 'Copy to Clipboard';
      button.setAttribute('aria-pressed', 'false');
      resets.delete(button);
    }, 2000));
  }

  window.addEventListener('click', (event) => {
    const button = event.target instanceof Element && event.target.closest('button.myst-code-copy-icon');
    const code = button && button.parentElement?.querySelector('pre code');
    if (!code || !navigator.clipboard?.writeText) return;

    // Write during the trusted click and let only one handler own the copy.
    event.preventDefault();
    event.stopImmediatePropagation();
    navigator.clipboard.writeText(code.textContent).then(
      () => showResult(button, true),
      () => showResult(button, false),
    );
  }, { capture: true });
})();
