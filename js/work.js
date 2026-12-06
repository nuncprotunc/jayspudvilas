/* Work page: search, filter by type, and copy citations.
   Without JavaScript the full list and every citation still show. */
(function () {
  var list = document.getElementById('work-list');
  if (!list) return;

  var items = Array.prototype.slice.call(list.querySelectorAll('.work-item'));
  var tools = document.querySelector('.work-tools');
  var input = document.getElementById('work-q');
  var chips = Array.prototype.slice.call(document.querySelectorAll('[data-filter]'));
  var count = document.getElementById('work-count');
  var empty = document.getElementById('work-empty');
  var status = document.getElementById('cite-status');
  var type = 'all';

  function norm(s) {
    return (s || '').toLowerCase()
      .normalize('NFD').replace(/[̀-ͯ]/g, '')
      .replace(/[‘’]/g, "'");
  }

  items.forEach(function (li) {
    var copy = li.cloneNode(true);
    Array.prototype.forEach.call(copy.querySelectorAll('.cite__copy, .cite summary'), function (n) { n.remove(); });
    li.setAttribute('data-text', norm(copy.textContent).replace(/\s+/g, ' '));
  });

  function apply() {
    var terms = norm(input.value).trim().split(/\s+/).filter(Boolean);
    var shown = 0;
    items.forEach(function (li) {
      var text = li.getAttribute('data-text');
      var ok = (type === 'all' || li.getAttribute('data-type') === type) &&
        terms.every(function (t) { return text.indexOf(t) !== -1; });
      li.hidden = !ok;
      if (ok) shown++;
    });
    count.textContent = shown === items.length ? 'Showing all ' + items.length : 'Showing ' + shown + ' of ' + items.length;
    empty.hidden = shown !== 0;
    try {
      var p = new URLSearchParams(location.search);
      if (type === 'all') p.delete('type'); else p.set('type', type);
      p.delete('q');   // What you type stays out of the address, so analytics never receives it
      var qs = p.toString();
      history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
    } catch (e) {}
  }

  function setType(t) {
    if (!chips.some(function (c) { return c.getAttribute('data-filter') === t; })) t = 'all';
    type = t;
    chips.forEach(function (c) { c.setAttribute('aria-pressed', String(c.getAttribute('data-filter') === t)); });
  }

  chips.forEach(function (c) {
    c.addEventListener('click', function () { setType(c.getAttribute('data-filter')); apply(); });
  });
  input.addEventListener('input', apply);
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && input.value) { input.value = ''; apply(); }
  });
  document.querySelector('.work-empty__reset').addEventListener('click', function () {
    input.value = '';
    setType('all');
    apply();
    input.focus();
  });

  // Start from the address: /work/?type=commentary&q=foi
  try {
    var params = new URLSearchParams(location.search);
    setType(params.get('type') || 'all');
    input.value = params.get('q') || '';
  } catch (e) {}
  tools.hidden = false;
  apply();

  // A link to one item (/work/#reasons-for-decisions) always shows it
  function reveal() {
    var target = location.hash && document.getElementById(location.hash.slice(1));
    if (target && target.classList.contains('work-item') && target.hidden) {
      input.value = '';
      setType('all');
      apply();
      target.scrollIntoView();
    }
  }
  window.addEventListener('hashchange', reveal);
  reveal();

  // Copy: rich text keeps the italics when pasted into Word or Docs
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) {}
    ta.remove();
    return ok ? Promise.resolve() : Promise.reject();
  }

  function copy(html, text) {
    var clip = navigator.clipboard;
    if (clip && clip.write && window.ClipboardItem) {
      try {
        return clip.write([new ClipboardItem({
          'text/html': new Blob([html], { type: 'text/html' }),
          'text/plain': new Blob([text], { type: 'text/plain' })
        })]).catch(function () { return clip.writeText(text); }).catch(function () { return fallbackCopy(text); });
      } catch (e) {}
    }
    if (clip && clip.writeText) return clip.writeText(text).catch(function () { return fallbackCopy(text); });
    return fallbackCopy(text);
  }

  Array.prototype.forEach.call(document.querySelectorAll('.cite__copy'), function (btn) {
    btn.hidden = false;
    var label = btn.getAttribute('data-style');
    var title = btn.closest('.work-item').querySelector('.work-item__title').textContent;
    btn.setAttribute('aria-label', 'Copy ' + label + ' citation for ' + title);
    btn.addEventListener('click', function () {
      var p = btn.parentNode.querySelector('.cite__text');
      copy(p.innerHTML, p.textContent.replace(/\s+/g, ' ').trim()).then(function () {
        btn.textContent = 'Copied';
        btn.setAttribute('data-done', '');
        status.textContent = label + ' citation copied.';
        clearTimeout(btn._t);
        btn._t = setTimeout(function () {
          btn.textContent = 'Copy';
          btn.removeAttribute('data-done');
        }, 2200);
      }, function () {
        status.textContent = 'Copying didn’t work here. Select the citation text and copy it instead.';
      });
    });
  });
})();
