/* 本地预览和输入辅助；保存仍由 Django 表单、CSRF 和作者校验处理。 */
(() => {
  const editor = document.querySelector('[data-editor]');
  if (!editor) return;
  const form = editor.querySelector('form');
  const title = form.querySelector('#id_title');
  const body = form.querySelector('#id_text');
  if (!title || !body) return;
  const baseline = { title: title.value, body: body.value };
  const hasErrors = editor.dataset.hasErrors === 'true';
  const status = editor.querySelector('.save-status');
  const count = editor.querySelector('[data-word-count]');
  const preview = editor.querySelector('[data-preview]');
  const controls = editor.querySelector('.editor-switch');
  let submitting = false;
  let frame;
  const dirty = () => hasErrors || title.value !== baseline.title || body.value !== baseline.body;

  function resizeBody() {
    // 跟随内容高度，用页面的滚动条阅读长文，不在正文框内再嵌套滚动。
    body.style.height = 'auto';
    body.style.height = `${Math.max(320, body.scrollHeight)}px`;
  }
  function update() {
    count.textContent = `正文 ${Array.from(body.value).length.toLocaleString()} / 20,000 字符`;
    status.textContent = dirty() ? '有未保存的修改' :
      (editor.dataset.existing === 'true' ? '内容未修改' : '尚未发布');
    status.classList.toggle('is-dirty', dirty());
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(resizeBody);
  }
  function showMode(mode) {
    const reading = mode === 'preview';
    if (reading) {
      // 使用 textContent，不把输入当成 HTML，避免预览引入脚本执行。
      preview.querySelector('[data-preview-title]').textContent = title.value.trim() || '还没有标题';
      preview.querySelector('[data-preview-text]').textContent = body.value || '正文预览会显示在这里。';
    }
    form.hidden = reading;
    preview.hidden = !reading;
    controls.querySelectorAll('button').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
    });
    if (!reading) resizeBody();
  }
  editor.classList.add('has-editor-js');
  controls.hidden = false;
  controls.addEventListener('click', event => {
    const button = event.target.closest('[data-mode]');
    if (button) showMode(button.dataset.mode);
  });
  form.addEventListener('input', update);
  // 预览中点击保存，先展示可定位的输入框，再执行浏览器原生校验。
  editor.querySelector('[type="submit"]').addEventListener('click', () => showMode('write'));
  form.addEventListener('submit', () => { submitting = true; });
  window.addEventListener('beforeunload', event => {
    if (dirty() && !submitting) {
      event.preventDefault();
      event.returnValue = '';
    }
  });
  document.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      showMode('write');
      form.requestSubmit();
    }
  });
  window.addEventListener('resize', () => {
    if (!form.hidden) resizeBody();
  });
  update();
})();
