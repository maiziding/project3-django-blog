const panel = document.querySelector('[data-archive-share]');
if (panel && navigator.clipboard?.writeText) {
  const field = panel.querySelector('input');
  const button = panel.querySelector('button');
  const status = panel.querySelector('[role="status"]');
  button.hidden = false;
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(field.value);
      status.textContent = '链接已复制';
    } catch {
      field.focus();
      field.select();
      status.textContent = '请手动复制链接';
    }
  });
}
