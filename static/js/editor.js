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
  const submitButton = editor.querySelector('[type="submit"]');
  const submitLabel = submitButton.textContent;
  let pendingLabel = editor.dataset.existing === 'true' ? '正在保存…' : '正在发布…';
  let submitting = false;
  let draftTimer;
  let offerPending = false;
  let suppressDraft = false;
  let lastDraftRecord = null;
  const drafts = window.BlogDrafts;
  const draftKey = drafts?.key(editor.dataset.userId, editor.dataset.postId);
  const draftStatus = editor.querySelector('[data-draft-status]');
  const draftOffer = editor.querySelector('[data-draft-offer]');
  const deleteDraftButton = editor.querySelector('[data-delete-draft]');
  const unavailableDraft = '浏览器未允许保存本机草稿，输入仍保留在当前页面。';

  function saveDraftNow() {
    clearTimeout(draftTimer);
    if (!draftKey || !drafts || suppressDraft) return;
    if (offerPending) {
      draftStatus.textContent = '先恢复或删除已有草稿，再启用自动保存。';
      return;
    }
    if (!dirty() || (!title.value.trim() && !body.value.trim())) {
      const current = drafts.read(draftKey).record;
      if (current && (!lastDraftRecord || current.savedAt !== lastDraftRecord.savedAt
          || !drafts.same(current, lastDraftRecord.title, lastDraftRecord.text))) {
        draftStatus.textContent = '本机另有草稿，已保留。';
        return;
      }
      if (drafts.remove(draftKey)) {
        draftStatus.textContent = '尚无本机草稿。';
        deleteDraftButton.hidden = true;
      } else draftStatus.textContent = unavailableDraft;
      return;
    }
    const record = { v: 1, title: title.value, text: body.value, savedAt: Date.now(),
      baseTitle: baseline.title, baseText: baseline.body };
    if (drafts.write(draftKey, record)) {
      lastDraftRecord = record;
      draftStatus.textContent = `本机草稿已保存 ${new Date(record.savedAt).toLocaleTimeString('zh-CN', {hour: '2-digit', minute: '2-digit'})}，只保存在此浏览器。`;
      deleteDraftButton.hidden = false;
    } else draftStatus.textContent = unavailableDraft;
  }
  function queueDraft() {
    if (!draftKey || !drafts) { draftStatus.textContent = unavailableDraft; return; }
    suppressDraft = false;
    clearTimeout(draftTimer);
    draftStatus.textContent = offerPending ? '先恢复或删除已有草稿，再启用自动保存。' : '正在保存本机草稿…';
    draftTimer = setTimeout(saveDraftNow, 600);
  }
  function discardDraft() {
    clearTimeout(draftTimer);
    if (!draftKey || !drafts?.remove(draftKey)) { draftStatus.textContent = unavailableDraft; return; }
    offerPending = false;
    suppressDraft = true;
    draftOffer.hidden = true;
    deleteDraftButton.hidden = true;
    draftStatus.textContent = '本机草稿已删除，当前输入未改变。';
  }
  function initDraft() {
    if (!draftKey || !drafts) { draftStatus.textContent = unavailableDraft; return; }
    const state = drafts.read(draftKey);
    if (!state.available) { draftStatus.textContent = unavailableDraft; return; }
    const record = state.record;
    if (!record) return;
    if (drafts.same(record, title.value, body.value)) {
      if (!hasErrors) drafts.remove(draftKey);
      else { draftStatus.textContent = '本机草稿仍保留，修改表单错误后可再次提交。'; deleteDraftButton.hidden = false; }
      return;
    }
    offerPending = true;
    draftOffer.hidden = false;
    draftOffer.querySelector('[data-draft-date]').textContent = `保存于 ${new Date(record.savedAt).toLocaleString('zh-CN')}。恢复会替换当前输入。`;
    draftOffer.querySelector('[data-draft-conflict]').hidden = editor.dataset.existing !== 'true'
      || (record.baseTitle === baseline.title && record.baseText === baseline.body);
    draftStatus.textContent = '先恢复或删除已有草稿，再启用自动保存。';
    draftOffer.querySelector('[data-restore-draft]').addEventListener('click', () => {
      title.value = record.title;
      body.value = record.text;
      offerPending = false;
      draftOffer.hidden = true;
      suppressDraft = false;
      update();
      saveDraftNow();
      title.focus();
    });
  }

  function setSubmitting(value) {
    submitting = value;
    submitButton.disabled = value;
    submitButton.textContent = value ? pendingLabel : submitLabel;
    form.setAttribute('aria-busy', String(value));
    title.readOnly = value;
    body.readOnly = value;
    controls.querySelectorAll('button').forEach(button => { button.disabled = value; });
    status.classList.toggle('is-submitting', value);
    if (value) {
      status.classList.remove('is-dirty');
      status.textContent = pendingLabel;
    } else update();
  }
  let frame;
  const dirty = () => hasErrors || title.value !== baseline.title || body.value !== baseline.body;

  function resizeBody() {
    // 跟随内容高度，用页面的滚动条阅读长文，不在正文框内再嵌套滚动。
    body.style.height = 'auto';
    body.style.height = `${Math.max(320, body.scrollHeight)}px`;
  }
  function update() {
    count.textContent = `正文 ${Array.from(body.value).length.toLocaleString()} / 20,000 字符`;
    if (submitting) return;
    status.textContent = dirty() ? (editor.dataset.existing === 'true' ? '改动尚未发布' : '尚未发布') :
      (editor.dataset.existing === 'true' ? '与已发布版本一致' : '尚未发布');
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
  form.addEventListener('input', () => { update(); queueDraft(); });
  editor.querySelector('[data-discard-draft]').addEventListener('click', discardDraft);
  deleteDraftButton.addEventListener('click', discardDraft);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden' && !submitting) saveDraftNow();
  });
  // 预览中点击保存，先展示可定位的输入框，再执行浏览器原生校验。
  submitButton.addEventListener('click', () => showMode('write'));
  form.addEventListener('submit', event => {
    // 原生必填/长度校验通过后才进入提交状态；按钮和快捷键共用这道检查。
    if (event.defaultPrevented) return;
    if (submitting) {
      event.preventDefault();
      return;
    }
    saveDraftNow();
    if (event.submitter?.name === "save_account_draft") pendingLabel = "正在保存账号草稿…";
    else if (event.submitter?.name === "discard_account_draft") pendingLabel = "正在丢弃草稿…";
    else pendingLabel = editor.dataset.existing === "true" ? "正在保存…" : "正在发布…";
    setSubmitting(true);
  });
  // 浏览器后退恢复表单时，解除上一次导航留下的提交状态。
  window.addEventListener('pageshow', () => setSubmitting(false));
  window.addEventListener('beforeunload', event => {
    if (dirty() && !submitting) {
      saveDraftNow();
      event.preventDefault();
      event.returnValue = '';
    }
  });
  document.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      if (submitting) return;
      showMode('write');
      form.requestSubmit();
    }
  });
  window.addEventListener('resize', () => {
    if (!form.hidden) resizeBody();
  });
  update();
  initDraft();
})();
