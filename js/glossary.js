/* Glossary search and A–Z filter, shared by jayspudvilas.com, glasscase.org and lightkey.org.
 *
 * The page works without this script: both lists show in full and the tools stay hidden.
 * With it, a visitor can type to search, or pick a letter to see only the terms that start
 * with it. Typing clears the letter, and picking a letter clears the search, so the two never
 * combine into an empty result by accident. A search shows its results in one list, best match
 * first; the two alphabetical lists come back untouched when the search is cleared. The result
 * count is announced politely (WCAG 4.1.3). A link to a definition on the page clears both
 * filters first, so its target is always visible. A chosen letter is kept in the address
 * (?letter=) so that view can be shared. What is typed never goes into the address.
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
   * A reader types the word as the page used it: "served", "waived", "appeals", "the bench",
   * or a phrase copied with its full stop. The entry is filed under "Service of documents",
   * "Fee waiver", "Appeal" and "Bench". Each entry gets a score for what was typed:
   *
   *   9  the heading itself, in the same capitals ("ACT" is not "Act")
   *   8  the heading, in any of its forms
   *   7  another word for the term, where this entry is the meaning most readers here need
   *   6  the same, where this entry is a second meaning of the word
   *   5  a whole word of the heading, or every word typed is in the heading
   *   4  the same for another word for the term
   *   3  the search starts a word of the term (someone still typing)
   *   2  the letters sit somewhere inside the term
   *   1  the letters sit somewhere in the definition
   *
   * The best score decides what shows: a 6 or better brings the 5s and 4s with it (Appeal, then
   * Court of Appeal) and nothing weaker, so "serve" does not bring up Profiling. Results are then
   * put in one list in score order, so the heading a reader typed is the first thing on the screen
   * and the first thing a screen reader meets. The entries themselves are moved, not copied, and
   * go back to their own lists in their own order when the search is cleared.
   *
   * "Another word for it" comes from data-also on the term, and "a second meaning" from
   * data-after. scripts/glossary-add.py writes both from vocabulary.json, the same list the word
   * check reads, so there is one list and not two. Where a word has two meanings (correction,
   * consent, serve), the order of its entries in vocabulary.json is the order they show in.
   * forms() follows forms() in scripts/check-vocabulary.py: keep the two in step.
   */
  var ENDS = [['ies', 'y'], ['ied', 'y'], ['es', ''], ['s', ''], ['ed', ''], ['ed', 'e'], ['d', ''],
              ['ing', ''], ['ing', 'e'], ['ly', ''], ['ally', '']];
  var SMALL = ['a', 'an', 'the', 'of', 'to', 'for', 'and', 'or', 'in', 'on'];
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
  function words(k) { var out = []; k.split(' ').forEach(function (t) { t = bare(t); if (t && out.indexOf(t) === -1) out.push(t); }); return out; }
  function same(s) { return String(s || '').replace(/[‘’]/g, "'").replace(/\s+/g, ' ').trim(); }
  function list(dt, name) {
    return ((dt && dt.getAttribute(name)) || '').split('|').map(function (a) { return norm(a).trim(); }).filter(Boolean);
  }

  var index = entries.map(function (e) {
    var dt = e.querySelector('dt');
    var shown = same(dt ? dt.textContent : '');
    var term = norm(shown).trim();
    var heads = [term];
    var plain = term.replace(/\s*\([^)]*\)/g, '').trim();            // "Exemption (FOI)" is also found as "exemption"
    var flat = term.replace(/[()\[\]]/g, ' ').replace(/\s+/g, ' ').trim();   // and "Leave (court)" as "leave court"
    [plain, flat].forEach(function (k) { if (k && heads.indexOf(k) === -1) heads.push(k); });
    var also = list(dt, 'data-also').filter(function (a) { return heads.indexOf(a) === -1; });
    return {
      el: e, home: e.parentNode, text: e.getAttribute('data-text'),
      shown: shown, shownPlain: shown.replace(/\s*\([^)]*\)/g, '').trim(),
      heads: heads, also: also,
      headShapes: heads.map(shapes), alsoShapes: also.map(shapes), afterShapes: list(dt, 'data-after').map(shapes),
      headWords: words(flat || term).map(forms),
      alsoWords: also.map(function (k) { return words(k).map(forms); })
    };
  });

  function has(list, f) { for (var i = 0; i < list.length; i++) if (f(list[i])) return true; return false; }
  // Every word typed is a word of this one heading, or of this one other name: "mandatory consideration"
  function within(tokens, keyWords) {
    return tokens.length > 0 && tokens.every(function (t) { return has(keyWords, function (w) { return meet(t, w); }); });
  }
  function rank(x, Q) {
    var q = Q.q;
    var head = has(x.headShapes, function (s) { return meet(Q.shapes, s); });
    if (head || has(x.alsoShapes, function (s) { return meet(Q.shapes, s); })) {
      if (has(x.afterShapes, function (s) { return meet(Q.shapes, s); })) return 6;
      if (!head) return 7;
      return (Q.typed === x.shown || Q.typed === x.shownPlain) ? 9 : 8;
    }
    function phrase(k) { return has(Q.shapes, function (s) { return (' ' + k + ' ').indexOf(' ' + s + ' ') !== -1; }); }
    if (Q.one ? has(x.headWords, function (w) { return meet(Q.forms, w); }) : (has(x.heads, phrase) || within(Q.tokens, x.headWords))) return 5;
    if (Q.one ? has(x.alsoWords, function (k) { return has(k, function (w) { return meet(Q.forms, w); }); })
              : (has(x.also, phrase) || has(x.alsoWords, function (k) { return within(Q.tokens, k); }))) return 4;
    var keys = x.heads.concat(x.also);
    if (has(keys, function (k) { return (' ' + k).indexOf(' ' + q) !== -1; })) return 3;
    if (has(keys, function (k) { return k.indexOf(q) !== -1; })) return 2;
    return x.text.indexOf(q) !== -1 ? 1 : 0;
  }

  function score(q, typed) {
    var tokens = words(q).filter(function (t) { return SMALL.indexOf(t) === -1; });
    if (!tokens.length) tokens = words(q);
    var Q = { q: q, typed: typed, one: q.indexOf(' ') === -1, shapes: shapes(q), forms: forms(bare(q) || q), tokens: tokens.map(forms) };
    var best = 0, ranks = index.map(function (x) { var r = rank(x, Q); if (r > best) best = r; return r; });
    return { q: q, label: typed, ranks: ranks, best: best };
  }
  /* What was typed is tried as it stands first, so "pp.", "et al." and "CC BY 4.0" keep their
   * full stops. Only if that finds no term is it tried again without the quotation marks and
   * sentence punctuation around it ("internal review."), and then without a leading "a", "an"
   * or "the" when what is left is a term ("the bench", "a stay"). Small words inside a phrase
   * are never dropped. */
  function tidy(s) {
    s = s.replace(/^[\s"'“”‘’«»]+/, '').replace(/[\s"'“”‘’«».,;:!?…]+$/, '');
    if (/^[(\[]/.test(s) && /[)\]]$/.test(s)) s = s.slice(1, -1).trim();     // "(cookies)" copied with its brackets
    return s;
  }
  function search(raw) {
    var typed = same(raw), a = score(norm(typed).trim(), typed), b;
    if (a.best >= 6) return a;                                   // what was typed names a term as it stands
    var t = tidy(typed), q1 = norm(t).trim();
    if (q1 && q1 !== a.q) { b = score(q1, t); if (b.best > a.best) a = b; }
    if (a.best >= 6) return a;
    var m = /^(?:a|an|the) (.+)$/.exec(q1);
    if (m) { b = score(m[1], t.replace(/^\S+\s+/, '')); if (b.best >= 6 || (b.best >= 4 && b.best > a.best)) a = b; }
    return a;
  }

  // One list for what a search finds, made here so the page reads the same without this script.
  // It is built like the site's own lists (the same classes and the same wrappers), so it looks like them.
  var model = sections[0], modelList = model ? model.querySelector('dl') : null, modelTitle = model ? model.querySelector('h2') : null;
  var results = document.createElement('section');
  results.className = model ? model.className : 'gloss-section';
  results.id = 'gloss-results';
  results.hidden = true;
  results.setAttribute('aria-labelledby', 'gloss-results-title');
  var resultsTitle = document.createElement('h2');
  resultsTitle.id = 'gloss-results-title';
  resultsTitle.className = modelTitle ? modelTitle.className : '';
  resultsTitle.textContent = 'Search results';
  var resultsList = document.createElement('dl');
  resultsList.className = modelList ? modelList.className : 'gloss';
  results.appendChild(resultsTitle);
  var holder = results, chain = [];
  for (var up = modelList ? modelList.parentNode : null; up && up !== model; up = up.parentNode) chain.unshift(up);
  chain.forEach(function (n) { var d = document.createElement(n.tagName); d.className = n.className; holder.appendChild(d); holder = d; });
  holder.appendChild(resultsList);
  lists.insertBefore(results, lists.firstChild);
  var out = false;
  function home() {           // every entry back in its own list, in its own place
    if (!out) return;
    index.forEach(function (x) { x.home.appendChild(x.el); });
    out = false;
  }

  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }

  function apply() {
    var raw = input.value.trim();
    var found = raw ? search(raw) : null;
    var q = found ? found.q : '';
    var shown = 0, best = found ? found.best : 0, ranks = found ? found.ranks : null, picks = [];
    var floor = best >= 6 ? 4 : best >= 3 ? 3 : best;      // a whole-term match brings its whole-word matches; nothing weaker rides along
    home();
    index.forEach(function (x, i) {
      var ok = q ? (best > 0 && ranks[i] >= floor)
                 : (!letter || x.el.getAttribute('data-letter') === letter);
      x.el.hidden = !ok;
      if (ok) { shown++; if (q) picks.push(i); }
    });
    if (picks.length) {
      picks.sort(function (a, b) { return ranks[b] - ranks[a] || a - b; });
      picks.forEach(function (i) { resultsList.appendChild(index[i].el); });
      out = true;
    }
    results.hidden = !picks.length;
    sections.forEach(function (s) { s.hidden = !s.querySelector('.gloss > div:not([hidden])'); });
    if (empty) empty.hidden = shown !== 0;
    if (q && best === 1) count.textContent = plural(shown, 'definition mentions', 'definitions mention') + ' “' + found.label + '”';
    else if (q) count.textContent = plural(shown, 'term matches', 'terms match') + ' “' + found.label + '”';
    else if (letter) count.textContent = plural(shown, 'term starts', 'terms start') + ' with ' + letter;
    else count.textContent = 'Showing all ' + total + ' terms';
    try {
      var p = new URLSearchParams(location.search);
      p.delete('q');   // What you type stays out of the address, so analytics never receives it
      if (letter && !q) p.set('letter', letter); else p.delete('letter');
      var qs = p.toString();
      // A link to one definition stops describing the view once a search or a letter is on
      var hash = (q || letter) && /^#g-/.test(location.hash) ? '' : location.hash;
      history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + hash);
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
