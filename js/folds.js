/* Folds (details.fold, details.fold-more, details.figures) and tabs on any page.
 *
 * - A link to something inside a closed fold opens the fold, so links from
 *   other pages and from "On this page" menus still land on their target.
 *   A link to one row of a list opens the fold inside that row.
 * - A list of links marked data-tabs becomes a set of tabs: one panel shows at
 *   a time. Each link's href names its panel (#id). Without this script every
 *   panel shows, one after another, and the links jump to them.
 */
(function () {
  'use strict';

  function openTo(target) {
    if (!target) return;
    if (target.tagName === 'DETAILS') target.open = true;
    var fold = target.parentElement && target.parentElement.closest('details');
    while (fold) {
      fold.open = true;
      fold = fold.parentElement && fold.parentElement.closest('details');
    }
    // A link to one row of a list (a correction, a version) opens that row's details too
    if (target.tagName === 'LI') {
      var own = target.querySelector('details');
      if (own) own.open = true;
    }
  }

  // Tabs
  var groups = [];
  Array.prototype.forEach.call(document.querySelectorAll('[data-tabs]'), function (list) {
    var links = Array.prototype.slice.call(list.querySelectorAll('a[href^="#"]'));
    var panels = links.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); });
    if (!links.length || panels.indexOf(null) !== -1) return;
    var key = list.getAttribute('data-tabs');
    list.setAttribute('role', 'tablist');
    Array.prototype.forEach.call(list.children, function (li) { li.setAttribute('role', 'presentation'); });
    links.forEach(function (a, i) {
      if (!a.id) a.id = 'tab-' + panels[i].id;
      a.setAttribute('role', 'tab');
      a.setAttribute('aria-controls', panels[i].id);
      panels[i].setAttribute('role', 'tabpanel');
      panels[i].setAttribute('aria-labelledby', a.id);
    });
    list.classList.add('is-tabs');

    function select(i, moveFocus, remember) {
      links.forEach(function (a, j) {
        var on = i === j;
        a.setAttribute('aria-selected', String(on));
        a.tabIndex = on ? 0 : -1;
        panels[j].classList.toggle('is-inactive', !on);
      });
      if (moveFocus) links[i].focus();
      if (remember && key) { try { sessionStorage.setItem('js-tab-' + key, panels[i].id); } catch (e) { /* not kept */ } }
    }

    links.forEach(function (a, i) {
      a.addEventListener('click', function (event) { event.preventDefault(); select(i, false, true); });
      a.addEventListener('keydown', function (event) {
        var n = null;
        if (event.key === 'ArrowRight' || event.key === 'ArrowDown') n = (i + 1) % links.length;
        else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') n = (i - 1 + links.length) % links.length;
        else if (event.key === 'Home') n = 0;
        else if (event.key === 'End') n = links.length - 1;
        else if (event.key === ' ') { event.preventDefault(); select(i, false, true); }
        if (n !== null) { event.preventDefault(); select(n, true, true); }
      });
    });

    var start = 0;
    try {
      var saved = key && sessionStorage.getItem('js-tab-' + key);
      if (saved) start = Math.max(0, panels.map(function (p) { return p.id; }).indexOf(saved));
    } catch (e) { /* start at the first */ }
    select(start, false, false);
    groups.push({ panels: panels, select: select });
  });

  function reveal() {
    var id = decodeURIComponent(location.hash.slice(1));
    var target = id && document.getElementById(id);
    if (!target) return;
    groups.forEach(function (g) {
      g.panels.forEach(function (p, i) { if (p === target || p.contains(target)) g.select(i, false, false); });
    });
    var wasClosed = target.closest('details:not([open])');
    openTo(target);
    if (wasClosed) target.scrollIntoView();
  }
  window.addEventListener('hashchange', reveal);
  // A link to the fragment already in the address changes nothing, so no hashchange fires.
  // Someone who followed "Section 5", closed it by hand and chose the same link again was
  // left looking at a closed section. Open it from the click as well.
  document.addEventListener('click', function (e) {
    if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a || !a.hash || a.hash !== location.hash) return;
    if (a.pathname !== location.pathname || a.search !== location.search || a.host !== location.host) return;
    reveal();
  });
  if (location.hash) reveal();
})();

/* A figure with data-play-once plays its animation once, the first time it is
   mostly on screen, and never when the device asks for reduced motion
   (WCAG 2.3.3). Without this script the figure stays still. */
(function () {
  var figs = document.querySelectorAll('[data-play-once]');
  if (!figs.length || !('IntersectionObserver' in window)) return;
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var seen = new IntersectionObserver(function (entries) {
    entries.forEach(function (e) {
      if (!e.isIntersecting) return;
      e.target.classList.add('is-playing');
      seen.unobserve(e.target);
    });
  }, { threshold: 0.6 });
  Array.prototype.forEach.call(figs, function (f) { seen.observe(f); });
})();
