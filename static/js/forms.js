/* 服务端校验失败后，把键盘焦点移到可跳转的错误摘要。 */
(() => {
  const errors = document.querySelector('[data-form-errors]');
  if (errors) errors.focus();
})();
