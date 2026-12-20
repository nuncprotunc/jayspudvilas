/* Court Observation Tool (/work/court-observation/)
 *
 * Saves what you type in each template to this browser's localStorage, under
 * js-cot-observation and js-cot-single-focus. Nothing is sent anywhere.
 * "Clear this template" deletes the saved copy, with an Undo while the page stays
 * open. "Clear for good" drops the Undo copy as well.
 * "Print this template" prints only that template, with what you typed.
 * "Use this question" puts a question from the bank into the Single-Focus form.
 * Tabs show one template at a time; a link to a part of the page opens its fold.
 * Text wraps onto the next ruled line by itself, and each box grows to fit
 * what you write, so it never runs out of room.
 */
(function () {
  'use strict';

  var root = document.documentElement;
  var live = document.getElementById('cot-live');

  function say(message) {
    if (!live) return;
    live.textContent = '';
    window.setTimeout(function () { live.textContent = message; }, 60);
  }

  var canStore = (function () {
    try {
      localStorage.setItem('js-cot-test', '1');
      localStorage.removeItem('js-cot-test');
      return true;
    } catch (e) {
      return false;
    }
  })();

  function clock(date) {
    return date.toLocaleTimeString('en-AU', { hour: 'numeric', minute: '2-digit' });
  }

  function when(date) {
    return date.toLocaleString('en-AU', { day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit' });
  }

  // Boxes grow as you type. Browsers with CSS field-sizing do this themselves;
  // for the rest, set the height from the content.
  var growByScript = !(window.CSS && CSS.supports && CSS.supports('field-sizing', 'content'));
  function grow(box) {
    if (!growByScript || box.tagName !== 'TEXTAREA') return;
    box.style.height = 'auto';
    box.style.height = (box.scrollHeight + box.offsetHeight - box.clientHeight) + 'px';
  }
  function growAll() {
    Array.prototype.forEach.call(document.querySelectorAll('form[data-cot] textarea'), grow);
  }
  if (growByScript) {
    var resizeTimer = null;
    window.addEventListener('resize', function () {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(growAll, 150);
    });
  }

  var forms = {};

  Array.prototype.forEach.call(document.querySelectorAll('form[data-cot]'), function (form) {
    var name = form.getAttribute('data-cot');
    var key = 'js-cot-' + name;
    var fields = Array.prototype.slice.call(form.querySelectorAll('input[type="text"], textarea'));
    var status = form.querySelector('[data-cot-status]');
    var printBtn = form.querySelector('[data-cot-print]');
    var clearBtn = form.querySelector('[data-cot-clear]');
    var undoBtn = form.querySelector('[data-cot-undo]');
    var forgetBtn = form.querySelector('[data-cot-forget]');
    var snapshot = null;
    var timer = null;

    function values() {
      var out = {};
      fields.forEach(function (f) { if (f.value) out[f.id] = f.value; });
      return out;
    }

    function fill(data) {
      fields.forEach(function (f) { f.value = (data && data[f.id]) || ''; grow(f); });
    }

    function empty(data) {
      return Object.keys(data).length === 0;
    }

    function show(text) {
      status.textContent = text;
      status.hidden = false;
    }

    // The cleared words are kept in this page's memory only (never in storage), so Undo can
    // put them back. They go when you type again, undo, choose "Clear for good", or close
    // or reload the page. "Clear for good" is offered after a clear.
    function offerUndo(previous, label, canForget) {
      snapshot = previous;
      undoBtn.textContent = label;
      undoBtn.hidden = false;
      if (forgetBtn) forgetBtn.hidden = !canForget;
    }

    function dropUndo() {
      if (!snapshot) return;
      snapshot = null;
      if (document.activeElement === undoBtn || document.activeElement === forgetBtn) clearBtn.focus();
      undoBtn.hidden = true;
      if (forgetBtn) forgetBtn.hidden = true;
    }

    function save() {
      var data = values();
      if (!canStore) return;
      try {
        if (empty(data)) {
          localStorage.removeItem(key);
          show('This template is empty, so nothing is saved.');
        } else {
          localStorage.setItem(key, JSON.stringify({ saved: new Date().toISOString(), fields: data }));
          show('Saved in this browser at ' + clock(new Date()) + '.');
        }
      } catch (e) {
        show('This browser would not save your notes. Print them or save them as a PDF before you leave.');
      }
    }

    if (!canStore) {
      show('This browser is blocking storage, so your notes will be lost when you close the tab. Print them or save them as a PDF before you leave.');
    } else {
      try {
        var raw = localStorage.getItem(key);
        if (raw) {
          var stored = JSON.parse(raw);
          fill(stored.fields);
          show('Your notes from ' + when(new Date(stored.saved)) + ' are back. They are saved in this browser only.');
        } else {
          show('What you type is saved in this browser only.');
        }
      } catch (e) {
        show('What you type is saved in this browser only.');
      }
    }

    form.addEventListener('submit', function (event) { event.preventDefault(); });
    form.addEventListener('input', function (event) {
      grow(event.target);
      dropUndo();
      window.clearTimeout(timer);
      timer = window.setTimeout(function () { timer = null; save(); }, 500);
    });

    // Save at once if the page is closed or hidden before the short wait ends
    function flush() {
      if (timer) { window.clearTimeout(timer); timer = null; save(); }
    }
    window.addEventListener('pagehide', flush);
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden') flush(); });

    printBtn.hidden = false;
    clearBtn.hidden = false;

    printBtn.addEventListener('click', function () {
      window.clearTimeout(timer);
      save();
      root.setAttribute('data-print', name);
      window.print();
    });

    clearBtn.addEventListener('click', function () {
      var data = values();
      window.clearTimeout(timer);
      if (empty(data)) {
        show('This template is already empty.');
        say('This template is already empty.');
        return;
      }
      fill({});
      try { localStorage.removeItem(key); } catch (e) { /* nothing was saved */ }
      offerUndo(data, 'Undo clear', true);
      show('Template cleared and deleted from this browser. Undo brings it back while this page is open. Clear for good removes Undo too.');
      say('Template cleared. Undo is available. Clear for good removes it.');
    });

    undoBtn.addEventListener('click', function () {
      if (!snapshot) return;
      fill(snapshot);
      snapshot = null;
      clearBtn.focus();
      undoBtn.hidden = true;
      if (forgetBtn) forgetBtn.hidden = true;
      save();
      say('Your notes are back.');
    });

    if (forgetBtn) forgetBtn.addEventListener('click', function () {
      if (!snapshot) return;
      dropUndo();
      clearBtn.focus();
      show('Cleared for good. Undo is no longer available for these notes.');
      say('Cleared for good. Undo is no longer available.');
    });

    forms[name] = { values: values, save: save, show: show, offerUndo: offerUndo };
  });

  // The question bank fills the Single-Focus form's focus question
  var focusField = document.getElementById('sf-focus');
  var single = forms['single-focus'];
  if (focusField && single) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-cot-use]'), function (button) {
      button.hidden = false;
      button.addEventListener('click', function () {
        var question = button.getAttribute('data-cot-use');
        var replaced = focusField.value && focusField.value !== question;
        var before = single.values();
        focusField.value = question;
        grow(focusField);
        single.save();
        if (replaced) {
          single.offerUndo(before, 'Undo: put back my question');
          single.show('Focus question set. It replaced the one you had written, which Undo puts back.');
        }
        focusField.focus();
        say(replaced ? 'Focus question set. Undo puts back your earlier question.' : 'Focus question set.');
      });
    });
  }

  // Tabs: one template at a time. Without this script both templates show.
  var tablist = document.querySelector('.cot-tabs');
  var tabs = tablist ? Array.prototype.slice.call(tablist.querySelectorAll('[role="tab"]')) : [];
  function selectTab(tab, moveFocus, remember) {
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      var panel = document.getElementById(t.getAttribute('aria-controls'));
      if (panel) panel.classList.toggle('is-inactive', !on);
    });
    if (moveFocus) tab.focus();
    if (remember) { try { localStorage.setItem('js-cot-tab', tab.id); } catch (e) { /* not kept */ } }
  }
  if (tabs.length) {
    tablist.hidden = false;
    tabs.forEach(function (tab, i) {
      tab.addEventListener('click', function () { selectTab(tab, false, true); });
      tab.addEventListener('keydown', function (event) {
        var next = null;
        if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = tabs[(i + 1) % tabs.length];
        else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = tabs[(i - 1 + tabs.length) % tabs.length];
        else if (event.key === 'Home') next = tabs[0];
        else if (event.key === 'End') next = tabs[tabs.length - 1];
        if (next) { event.preventDefault(); selectTab(next, true, true); }
      });
    });
    var first = tabs[0];
    try {
      var saved = localStorage.getItem('js-cot-tab');
      if (saved && document.getElementById(saved)) first = document.getElementById(saved);
    } catch (e) { /* use the first tab */ }
    selectTab(first, false, false);
  }

  // A link to a part of the page opens the tab and the folds it sits in
  function reveal() {
    var id = decodeURIComponent(location.hash.slice(1));
    var target = id && document.getElementById(id);
    if (!target) return;
    var panel = target.closest('.cot-panel');
    if (panel) {
      var tab = document.querySelector('[role="tab"][aria-controls="' + panel.id + '"]');
      if (tab) selectTab(tab, false, false);
    }
    if (target.tagName === 'DETAILS') target.open = true;
    var fold = target.parentElement && target.parentElement.closest('details');
    while (fold) { fold.open = true; fold = fold.parentElement && fold.parentElement.closest('details'); }
    target.scrollIntoView();
  }
  window.addEventListener('hashchange', reveal);
  if (location.hash) reveal();

  // When printing, show what was typed as plain text: form fields print unevenly across browsers
  function dropCopies() {
    Array.prototype.forEach.call(document.querySelectorAll('.cot-print-value'), function (copy) { copy.remove(); });
  }
  window.addEventListener('beforeprint', function () {
    dropCopies();
    Array.prototype.forEach.call(document.querySelectorAll('form[data-cot] textarea, form[data-cot] input[type="text"]'), function (field) {
      var copy = document.createElement('div');
      copy.className = 'cot-print-value';
      copy.setAttribute('aria-hidden', 'true');
      copy.textContent = field.value;
      field.insertAdjacentElement('afterend', copy);
    });
  });
  window.addEventListener('afterprint', function () {
    dropCopies();
    root.removeAttribute('data-print');
  });
})();
