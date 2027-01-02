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

  /* Finding a term from the word a reader met.
   *
   * A reader types the word as the page used it: "served", "waived", "appeals". The entry is
   * filed under "Service of documents", "Fee waiver" and "Appeal". So a search looks for the
   * term in this order and shows the first kind that finds anything:
   *
   *   5  the whole search is the term, or another word for it, in any of its forms
   *   4  the search is a whole word of the term or of another word for it
   *   3  the search starts a word of the term (someone still typing)
   *   2  the letters sit somewhere inside the term
   *   1  the letters sit somewhere in the definition
   *
   * When a 5 is found, the 4s show with it (Appeal, then Court of Appeal) and the rest stay
   * hidden, so "serve" no longer brings up Server and "filing" no longer brings up Profiling.
   *
   * "Another word for it" comes from data-also on the term. scripts/glossary-add.py writes that
   * from vocabulary.json, the same list the word check reads, so there is one list and not two.
   * forms() follows forms() in scripts/check-vocabulary.py: keep the two in step.
   */
  var ENDS = [['ies', 'y'], ['ied', 'y'], ['es', ''], ['s', ''], ['ed', ''], ['ed', 'e'], ['d', ''],
              ['ing', ''], ['ing', 'e'], ['ly', ''], ['ally', '']];
  function forms(w) {
    var out = [w];
    ENDS.forEach(function (p) {
      var end = p[0];
      if (w.length - end.length >= 3 && w.slice(-end.length) === end) {
        var stem = w.slice(0, w.length - end.length) + p[1];
        out.push(stem);
        if (stem.length > 3 && stem.charAt(stem.length - 1) === stem.charAt(stem.length - 2)) out.push(stem.slice(0, -1));
      }
    });
    return out;
  }
  // A run of words in each form its first or last word may take: "interim orders" -> "interim order"
  function shapes(s) {
    var w = s.split(' '), out = [s];
    if (!w.length) return out;
    forms(w[w.length - 1]).forEach(function (f) { out.push(w.slice(0, -1).concat(f).join(' ')); });
    if (w.length > 1) forms(w[0]).forEach(function (f) { out.push([f].concat(w.slice(1)).join(' ')); });
    return out;
  }
  function meet(a, b) { for (var i = 0; i < a.length; i++) if (b.indexOf(a[i]) !== -1) return true; return false; }
  function bare(t) { return t.replace(/^[^a-z0-9]+|[^a-z0-9]+$/g, ''); }

  var index = entries.map(function (e) {
    var dt = e.querySelector('dt');
    var term = norm(dt ? dt.textContent : '').trim();
    var keys = [term];
    var plain = term.replace(/\s*\([^)]*\)/g, '').trim();          // "Exemption (FOI)" is also found as "exemption"
    if (plain && plain !== term) keys.push(plain);
    ((dt && dt.getAttribute('data-also')) || '').split('|').forEach(function (a) {
      a = norm(a).trim();
      if (a && keys.indexOf(a) === -1) keys.push(a);
    });
    var words = [];
    keys.forEach(function (k) { k.split(' ').forEach(function (t) { t = bare(t); if (t && words.indexOf(t) === -1) words.push(t); }); });
    return {
      el: e, term: term, keys: keys, text: e.getAttribute('data-text'),
      keyShapes: keys.map(shapes), wordForms: words.map(forms)
    };
  });

  function rank(x, q, qShapes, qForms, one) {
    var i;
    for (i = 0; i < x.keys.length; i++) if (meet(qShapes, x.keyShapes[i])) return 5;
    if (one) { for (i = 0; i < x.wordForms.length; i++) if (meet(qForms, x.wordForms[i])) return 4; }
    else { for (i = 0; i < x.keys.length; i++) if (qShapes.some(function (s) { return (' ' + x.keys[i] + ' ').indexOf(' ' + s + ' ') !== -1; })) return 4; }
    for (i = 0; i < x.keys.length; i++) if ((' ' + x.keys[i]).indexOf(' ' + q) !== -1) return 3;
    for (i = 0; i < x.keys.length; i++) if (x.keys[i].indexOf(q) !== -1) return 2;
    return x.text.indexOf(q) !== -1 ? 1 : 0;
  }

  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }

  function apply() {
    var raw = input.value.trim();
    var q = norm(raw).trim();
    var shown = 0, best = 0, floor = 0, ranks = null;
    if (q) {
      var one = q.indexOf(' ') === -1, qShapes = shapes(q), qForms = forms(bare(q) || q);
      ranks = index.map(function (x) { var r = rank(x, q, qShapes, qForms, one); if (r > best) best = r; return r; });
      floor = best === 5 ? 4 : best >= 3 ? 3 : best;      // a whole-term match brings its whole-word matches; nothing weaker rides along
    }
    index.forEach(function (x, i) {
      var ok = q ? (best > 0 && ranks[i] >= floor)
                 : (!letter || x.el.getAttribute('data-letter') === letter);
      x.el.hidden = !ok;
      if (ok) shown++;
    });
    sections.forEach(function (s) { s.hidden = !s.querySelector('.gloss > div:not([hidden])'); });
    if (empty) empty.hidden = shown !== 0;
    if (q && best === 1) count.textContent = plural(shown, 'definition mentions', 'definitions mention') + ' “' + raw + '”';
    else if (q) count.textContent = plural(shown, 'term matches', 'terms match') + ' “' + raw + '”';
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

  // The same when the address changes to a definition that a search or a letter is hiding
  window.addEventListener('hashchange', function () {
    var t = /^#g-/.test(location.hash) ? document.getElementById(location.hash.slice(1)) : null;
    if (t && t.closest('[hidden]')) { input.value = ''; setLetter(''); apply(); t.scrollIntoView({ block: 'start' }); }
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
