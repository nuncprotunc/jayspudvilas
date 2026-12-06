/* Glossary search and A–Z filter, shared by jayspudvilas.com, glasscase.org and lightkey.org.
 *
 * The page works without this script: both lists show in full and the tools stay hidden.
 * With it, a visitor can type to filter both lists, or pick a letter to see only the terms
 * that start with it. Typing clears the letter, and picking a letter clears the search, so the
 * two never combine into an empty result by accident. The result count is announced politely
 * (WCAG 4.1.3). A link to a definition on the page clears both filters first, so its target
 * is always visible. The state is kept in the address (?q= or ?letter=) so a view can be shared.
 */
(function () {
  'use strict';
  var tools = document.querySelector('.gloss-tools');
  var bar = document.querySelector('.gloss-az');
  var input = document.getElementById('gloss-q');
  var count = document.getElementById('gloss-count');
  var empty = document.getElementById('gloss-empty');
  var lists = document.getElementById('gloss-lists');
  if (!tools || !bar || !input || !count || !lists) return;

  var entries = Array.prototype.slice.call(lists.querySelectorAll('.gloss > div'));
  var sections = Array.prototype.slice.call(lists.querySelectorAll('.gloss-section'));
  var buttons = Array.prototype.slice.call(bar.querySelectorAll('button[data-letter]'));
  var reset = empty ? empty.querySelector('button') : null;
  var total = entries.length;
  var letter = '';

  function norm(s) {
    s = String(s || '');
    if (s.normalize) s = s.normalize('NFD').replace(/[̀-ͯ]/g, '');
    return s.toLowerCase().replace(/[‘’']/g, '').replace(/[‐-―-]/g, ' ').replace(/\s+/g, ' ');
  }
  entries.forEach(function (e) { e.setAttribute('data-text', norm(e.textContent)); });

  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }

  function apply() {
    var raw = input.value.trim();
    var q = norm(raw).trim();
    var shown = 0;
    entries.forEach(function (e) {
      var ok = q ? e.getAttribute('data-text').indexOf(q) !== -1
                 : (!letter || e.getAttribute('data-letter') === letter);
      e.hidden = !ok;
      if (ok) shown++;
    });
    sections.forEach(function (s) { s.hidden = !s.querySelector('.gloss > div:not([hidden])'); });
    if (empty) empty.hidden = shown !== 0;
    if (q) count.textContent = plural(shown, 'term matches', 'terms match') + ' “' + raw + '”';
    else if (letter) count.textContent = plural(shown, 'term starts', 'terms start') + ' with ' + letter;
    else count.textContent = 'Showing all ' + total + ' terms';
    try {
      var p = new URLSearchParams(location.search);
      p.delete('q');   // What you type stays out of the address, so analytics never receives it
      if (letter && !q) p.set('letter', letter); else p.delete('letter');
      var qs = p.toString();
      history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + location.hash);
    } catch (err) { /* the address just won't track the filter */ }
  }

  function setLetter(l) {
    letter = l;
    buttons.forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-letter') === l)); });
  }

  // After a letter is picked from further down the page, bring the top of the lists into view
  function showTop() {
    var r = lists.getBoundingClientRect();
    if (r.top < 0) lists.scrollIntoView({ block: 'start' });
  }

  buttons.forEach(function (b) {
    b.addEventListener('click', function () {
      input.value = '';
      setLetter(b.getAttribute('data-letter'));
      apply();
      showTop();
    });
  });
  input.addEventListener('input', function () {
    if (input.value.trim() && letter) setLetter('');
    apply();
  });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && input.value) { input.value = ''; apply(); }
  });
  if (reset) reset.addEventListener('click', function () {
    input.value = '';
    setLetter('');
    apply();
    input.focus();
  });
  // A link to a definition on this page clears the filters, so the definition can be seen
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href^="#g-"]') : null;
    if (a && (input.value || letter)) { input.value = ''; setLetter(''); apply(); }
  });

  // Start from the address: a link to one definition wins over any saved filter
  try {
    var p = new URLSearchParams(location.search);
    if (!location.hash) {
      if (p.get('q')) input.value = p.get('q');
      else if (p.get('letter')) {
        var want = p.get('letter').toUpperCase();
        if (buttons.some(function (b) { return b.getAttribute('data-letter') === want; })) setLetter(want);
      }
    }
  } catch (err) { /* start with everything shown */ }

  // Keep a focused letter wholly in view, clear of the screen edge and of the faded end of
  // the row (WCAG 2.4.12). The row's scroll-padding does this wherever a browser honours it
  // on focus; this covers the rest. The row moves at once, so the ring never trails behind.
  var inner = bar.querySelector('.gloss-az__inner');
  bar.addEventListener('focusin', function (e) {
    var b = e.target;
    if (!inner || !b || b.tagName !== 'BUTTON') return;
    var r = b.getBoundingClientRect(), c = inner.getBoundingClientRect();
    var cs = getComputedStyle(inner);
    var left = Math.max(c.left, 0) + (parseFloat(cs.paddingLeft) || 0) / 2;
    var right = Math.min(c.right, document.documentElement.clientWidth) - Math.max(parseFloat(cs.paddingRight) || 0, 4);
    if (r.left < left) inner.scrollLeft -= (left - r.left);
    else if (r.right > right) inner.scrollLeft += (r.right - right);
  });

  // The row draws its hairline only once it sticks to the top. At rest it sits just above
  // the first list's heavy rule, and the two lines would double up. A one-pixel mark where
  // the row starts tells us: once the mark has scrolled off the top, the row is stuck.
  if ('IntersectionObserver' in window) {
    var mark = document.createElement('div');
    mark.className = 'gloss-az__mark';
    mark.setAttribute('aria-hidden', 'true');
    bar.parentNode.insertBefore(mark, bar);
    new IntersectionObserver(function (es) {
      bar.setAttribute('data-stuck', es[es.length - 1].boundingClientRect.top < 0 ? 'true' : 'false');
    }).observe(mark);
  }

  tools.hidden = false;
  bar.hidden = false;
  apply();
})();
