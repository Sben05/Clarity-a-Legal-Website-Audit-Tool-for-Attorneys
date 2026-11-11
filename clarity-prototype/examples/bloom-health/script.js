// Demo controls only. No cookies, external requests, or form submissions.
document.querySelectorAll('[data-cookie-choice]').forEach(button => {
  button.addEventListener('click', () => {
    document.querySelector('.cookie').hidden = true;
  });
});
document.querySelector('form')?.addEventListener('submit', event => {
  event.preventDefault();
  document.querySelector('#form-status').textContent = 'Demo complete. Nothing was sent or saved.';
  event.target.reset();
});
