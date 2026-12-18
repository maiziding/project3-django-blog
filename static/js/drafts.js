/* 草稿只存当前浏览器；按账号与文章分开，成功保存后只清理内容相同的草稿。 */
(() => {
  const normalize = value => String(value).replace(/\r\n/g, '\n').trim();
  const same = (draft, title, text) => normalize(draft.title) === normalize(title) && normalize(draft.text) === normalize(text);
  function key(userId, postId) {
    return /^\d+$/.test(String(userId)) && /^(new|\d+)$/.test(String(postId))
      ? `blog:draft:v1:${userId}:${postId}` : null;
  }
  function read(storageKey) {
    let raw;
    try { raw = localStorage.getItem(storageKey); }
    catch (error) { return { available: false, record: null }; }
    try {
      const value = JSON.parse(raw);
      const valid = value && value.v === 1 && typeof value.title === 'string' && typeof value.text === 'string'
        && value.title.length <= 1000 && value.text.length <= 100000 && Number.isFinite(value.savedAt);
      return { available: true, record: valid ? value : null };
    } catch (error) { return { available: true, record: null }; }
  }
  function write(storageKey, record) {
    try { localStorage.setItem(storageKey, JSON.stringify(record)); return true; }
    catch (error) { return false; }
  }
  function remove(storageKey) {
    try { localStorage.removeItem(storageKey); return true; }
    catch (error) { return false; }
  }
  window.BlogDrafts = { key, read, write, remove, same };
  const snapshotNode = document.querySelector('#draft-saved-info');
  if (!snapshotNode) return;
  try {
    const saved = JSON.parse(snapshotNode.textContent);
    document.querySelectorAll('[data-saved-draft]').forEach(message => {
      const match = /^draft-saved-(new|\d+)$/.exec(message.dataset.savedDraft);
      if (!match || (match[1] !== 'new' && Number(match[1]) !== saved.postId)) return;
      const storageKey = key(saved.userId, match[1]);
      if (!storageKey) return;
      const draft = read(storageKey).record;
      if (draft && same(draft, saved.title, saved.text)) remove(storageKey);
    });
  } catch (error) { /* 无法读取草稿时保留服务器保存结果，不阻塞文章阅读。 */ }
})();
