/* Build a MIME email draft with real attachments, without uploading local files. */
(function (root) {
  'use strict';
  function base64(bytes) {
    var text = '';
    for (var i = 0; i < bytes.length; i += 16384) text += String.fromCharCode.apply(null, bytes.subarray(i, i + 16384));
    return btoa(text);
  }
  function wrapped(text) { return (text.match(/.{1,76}/g) || ['']).join('\r\n'); }
  function clean(value) { return String(value || '').replace(/[\r\n\x00-\x1f\x7f]/g, ' ').trim(); }
  function filename(value) { return encodeURIComponent(clean(value)).replace(/['()*]/g, function (c) { return '%' + c.charCodeAt(0).toString(16).toUpperCase(); }); }
  function subject(value) {
    var chars = Array.from(clean(value)), words = [];
    for (var i = 0; i < chars.length; i += 9) words.push('=?UTF-8?B?' + base64(new TextEncoder().encode(chars.slice(i, i + 9).join(''))) + '?=');
    return words.join('\r\n ');
  }
  function buildDraft(message) {
    var boundary = 'clarity_' + (root.crypto && root.crypto.randomUUID ? root.crypto.randomUUID() : Date.now() + '_' + Math.random().toString(16).slice(2));
    var lines = ['X-Unsent: 1', 'To: ' + clean(message.to), 'Subject: ' + subject(message.subject),
      'Date: ' + new Date().toUTCString(), 'MIME-Version: 1.0', 'Content-Type: multipart/mixed; boundary="' + boundary + '"', '',
      '--' + boundary, 'Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: base64', '',
      wrapped(base64(new TextEncoder().encode(String(message.body || '').replace(/\r?\n/g, '\r\n'))))];
    (message.attachments || []).forEach(function (file) {
      var name = clean(file.name) || 'document';
      var type = /^[a-z0-9!#$&^_.+-]+\/[a-z0-9!#$&^_.+-]+$/i.test(file.type || '') ? file.type : 'application/octet-stream';
      lines.push('--' + boundary, 'Content-Type: ' + type, 'Content-Transfer-Encoding: base64',
        'Content-Disposition: attachment; filename*=UTF-8\'\'' + filename(name), '',
        wrapped(base64(file.bytes instanceof Uint8Array ? file.bytes : new Uint8Array(file.bytes))));
    });
    lines.push('--' + boundary + '--', '');
    return lines.join('\r\n');
  }
  root.ClarityEmail = {buildDraft: buildDraft};
  if (typeof module !== 'undefined' && module.exports) module.exports = root.ClarityEmail;
  if (typeof document === 'undefined' || !document.getElementById('mail')) return;

  var state = {files: [], rid: null, list: '', busy: false};
  var picker = document.getElementById('mail-files'), memo = document.getElementById('mail-memo');
  var note = document.getElementById('mail-note'), open = document.getElementById('mail-open');
  function val(id) { return document.getElementById(id).value; }
  function render() {
    var list = document.getElementById('mail-attachments'); list.replaceChildren();
    state.files.forEach(function (file, index) {
      var li = document.createElement('li'), label = document.createElement('span'), remove = document.createElement('button');
      label.textContent = file.name + ' (' + Math.max(1, Math.round(file.size / 1024)) + ' KB)';
      remove.type = 'button'; remove.textContent = 'Remove'; remove.setAttribute('aria-label', 'Remove ' + file.name);
      remove.addEventListener('click', function () { state.files.splice(index, 1); render(); });
      li.append(label, remove); list.appendChild(li);
    });
    var attached = state.files.length > 0 || memo.checked;
    open.textContent = attached ? 'Download email draft' : 'Open in mail app';
    document.getElementById('mail-attachment-help').hidden = !attached;
  }
  picker.addEventListener('change', function () {
    var added = Array.from(picker.files), files = state.files.concat(added);
    picker.value = '';
    if (files.reduce(function (n, file) { return n + file.size; }, 0) > 20 * 1024 * 1024) {
      note.textContent = 'Choose documents totaling 20 MB or less.'; return;
    }
    state.files = files; note.textContent = ''; render();
  });
  memo.addEventListener('change', render);
  root.openMail = async function (rid, list) {
    if (state.busy) return;
    var dlg = document.getElementById('mail');
    try {
      var response = await fetch('/r/' + rid + '/email?n=' + encodeURIComponent(list));
      if (!response.ok || !(response.headers.get('Content-Type') || '').includes('application/json')) throw Error('Sign in again and reopen the email.');
      var message = await response.json();
      state.rid = rid; state.list = String(list || ''); state.files = []; picker.value = ''; memo.checked = false;
      document.getElementById('mail-subject').value = message.subject;
      document.getElementById('mail-body').value = message.body;
      note.textContent = ''; render();
      if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', '');
    } catch (error) { root.alert(error.message || 'Could not open the email draft.'); }
  };
  open.addEventListener('click', async function () {
    if (state.busy) return;
    var recipient = document.getElementById('mail-to');
    if (!recipient.reportValidity()) return;
    if (!state.files.length && !memo.checked) {
      root.location.href = 'mailto:' + encodeURIComponent(val('mail-to').trim()) + '?subject=' + encodeURIComponent(val('mail-subject')) + '&body=' + encodeURIComponent(val('mail-body').replace(/\r?\n/g, '\r\n')); return;
    }
    state.busy = true; open.disabled = true; note.textContent = 'Preparing email draft…';
    try {
      var files = await Promise.all(state.files.map(async function (file) { return {name:file.name, type:file.type, bytes:new Uint8Array(await file.arrayBuffer())}; }));
      if (memo.checked) {
        var response = await fetch('/r/' + state.rid + '/memo.docx?n=' + encodeURIComponent(state.list));
        if (!response.ok || !(response.headers.get('Content-Type') || '').includes('wordprocessingml')) throw Error('Could not attach the review memo. Sign in again and reopen the email.');
        var match = (response.headers.get('Content-Disposition') || '').match(/filename="([^"]+)"/);
        files.push({name:match ? match[1] : 'Clarity-review.docx', type:'application/vnd.openxmlformats-officedocument.wordprocessingml.document', bytes:new Uint8Array(await response.arrayBuffer())});
      }
      if (files.reduce(function (total, file) { return total + file.bytes.length; }, 0) > 20 * 1024 * 1024) throw Error('Documents and the review memo must total 20 MB or less.');
      var draft = buildDraft({to:val('mail-to'), subject:val('mail-subject'), body:val('mail-body'), attachments:files});
      var href = URL.createObjectURL(new Blob([draft], {type:'message/rfc822'})), link = document.createElement('a');
      link.href = href; link.download = 'Clarity-email-draft.eml'; document.body.appendChild(link); link.click(); link.remove();
      setTimeout(function () { URL.revokeObjectURL(href); }, 60000);
      note.textContent = 'Draft downloaded with ' + files.length + (files.length === 1 ? ' attachment.' : ' attachments.');
    } catch (error) { note.textContent = error.message || 'Could not prepare the email draft. Try again.'; }
    finally { state.busy = false; open.disabled = false; }
  });
  document.getElementById('mail-copy').addEventListener('click', function () {
    var text = 'Subject: ' + val('mail-subject') + '\n\n' + val('mail-body');
    function done() { note.textContent = state.files.length || memo.checked ? 'Message copied. Download the email draft to include attachments.' : 'Message copied.'; }
    function fallback() { var t = document.getElementById('mail-body'); t.select(); document.execCommand('copy'); done(); }
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, fallback); else fallback();
  });
  render();
})(globalThis);
