/* consent-gate.js — jayspudvilas.com
   Lightweight analytics consent gate.
   No scripts load before explicit consent. Default = decline. */
(function () {
  'use strict';

  var GA_ID = 'G-MPQ6XEHTJM';
  var STORE = 'analytics_consent';

  /* A page that never loads analytics does not ask about them either. School
     students may use the Court Observation Tool, and a wrong address lands on
     the page-not-found page: neither should open with a question about
     analytics. Cookie Settings still asks, on any page. The pages are listed
     in privacy-protected.json. */
  var QUIET = document.documentElement.hasAttribute('data-js-no-analytics');

  /* The analytics setup a visitor is asked about: Google Analytics 4, as the
     legal page describes it. Change this date only when
     the analytics expand: a new service, more data, a new purpose or a longer
     retention period. An acceptance counts only for the setup it was given for,
     so after a change nothing loads until the visitor accepts again. A decline
     stays in force whatever the setup. */
  var SETUP = '2026-11-30';
  /* Acceptances saved before setups were dated were all given for this setup:
     the banner has named Google Analytics since it was added. Removing Ahrefs
     (8 December 2026) and trimming what Google Analytics collects reduced the
     setup, so earlier acceptances still stand and the date did not change. */
  var FIRST_SETUP = '2026-11-30';

  /* ── state ── */
  function get()  { try { return localStorage.getItem(STORE); } catch (e) { return null; } }
  function set(v) { try { localStorage.setItem(STORE, v); }    catch (e) {} }

  /* An acceptance counts for 12 months from the day it was given. After that
     nothing loads until the visitor accepts again. Twelve months is the longest
     the Children's Online Privacy Code lets a consent be relied on (s 18(4)); this
     site does not ask anyone's age, so it uses that limit for every visitor. A
     decline has no end date: it stays until the visitor changes it. */
  function today() { return new Date().toISOString().slice(0, 10); }      /* the day in UTC, the same wherever the visitor is */
  function ended(day) {
    var m = /^(\d{4})-(\d{2}-\d{2})$/.exec(day || '');
    if (!m || day > today()) return true;                                  /* no day, or a day still to come: ask again */
    return today() >= (Number(m[1]) + 1) + '-' + m[2];                      /* the same day a year on */
  }

  /* What is saved: 'declined', or 'accepted:<setup date>:<day accepted>'.
     Saves made before 31 December 2026 carry no day. They are counted from
     the setup date, the earliest day they can have been given, so they end
     sooner than 12 months and never later. A plain 'accepted' is older still,
     made for the first setup.
     Returns 'accepted', 'declined', 'changed' (accepted for an earlier setup),
     'ended' (its 12 months have run, counted from the day saved or, for an
     older save with no day, from the setup date) or 'none'. The banner then
     says the choice has expired and names no length of time, because an
     older save does not record when it was given. */
  function choice() {
    var c = get();
    if (c === 'declined') return 'declined';
    if (c === 'accepted') c = 'accepted:' + FIRST_SETUP;
    var p = (c || '').split(':');
    if (p[0] !== 'accepted' || !p[1]) return 'none';
    if (p[1] !== SETUP) return 'changed';
    return ended(p[2] || p[1]) ? 'ended' : 'accepted';
  }

  /* Withdrawing consent also removes the cookies Google Analytics has set. */
  function clearGaCookies() {
    try {
      var host = location.hostname.replace(/^www\./, '');
      var scopes = ['', '; domain=' + host, '; domain=.' + host];
      document.cookie.split(';').forEach(function (c) {
        var name = c.split('=')[0].trim();
        if (name.indexOf('_ga') !== 0 && name !== '_gid' && name !== '_gat') return;
        scopes.forEach(function (d) {
          document.cookie = name + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/' + d;
        });
      });
    } catch (e) {}
  }

  /* ── loaders ── */
  function loadGA() {
    if (document.querySelector('script[src*="googletagmanager"]')) return;
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA_ID;
    document.head.appendChild(s);
    window.dataLayer = window.dataLayer || [];
    function gtag() { dataLayer.push(arguments); }
    window.gtag = gtag;
    /* Analytics only, as the legal page says: no advertising storage, no
       data sent for advertising, no ad personalisation, and no Google
       signals (which would link visits across devices and sites). */
    gtag('consent', 'default', {
      ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied',
      analytics_storage: 'granted'
    });
    gtag('js', new Date());
    /* The cookie lasts 60 days after the last visit (Google's default is two
       years), matching the 2-month retention set in the property.
       Google gets each page's address with nothing after it: a ?query or a
       #part can hold something private. It gets only the name of the website
       a visitor came from, never the page there, and nothing at all about the
       page before on this site. scripts/check-analytics.js reads what would
       be sent and fails if any of that gets through. */
    gtag('config', GA_ID, {
      allow_google_signals: false,
      allow_ad_personalization_signals: false,
      cookie_expires: 60 * 24 * 60 * 60,
      page_location: location.origin + location.pathname,
      page_referrer: cameFrom()
    });
  }

  function cameFrom() {
    try {
      var from = new URL(document.referrer).origin;
      return from === location.origin ? '' : from + '/';
    } catch (e) { return ''; }
  }

  function loadAll() {
    // Protected pages never load analytics, whatever was chosen.
    if (QUIET) return;
    loadGA();
  }

  /* ── banner ── */
  function css() {
    var el = document.createElement('style');
    el.textContent =
      '#cg-banner{position:fixed;bottom:0;left:0;right:0;z-index:10000;' +
      'background:#2E1418;color:#F6F6F2;border-top:4px solid #FFC933;' +
      'font-family:"Public Sans","Helvetica Neue",Arial,sans-serif;' +
      'font-size:15px;line-height:1.5;padding:16px 24px;display:flex;align-items:center;' +
      'justify-content:center;gap:12px 16px;flex-wrap:wrap}' +
      '#cg-banner a{color:inherit;text-decoration:underline;text-underline-offset:3px;font-weight:600;white-space:nowrap}' +
      '#cg-banner p{margin:0;flex:1 1 320px;max-width:760px}' +
      '.cg-btn{min-height:44px;border:2px solid #F6F6F2;border-radius:999px;padding:0 20px;' +
      'font:600 15px/1 "Public Sans","Helvetica Neue",Arial,sans-serif;cursor:pointer}' +
      '.cg-btn--accept{background:#F6F6F2;color:#2E1418}' +
      '.cg-btn--decline{background:transparent;color:#F6F6F2}' +
      '.cg-btn:hover{background:#FFC933;border-color:#FFC933;color:#2E1418}' +
      '.cg-btn:focus-visible{outline:3px solid #FFC933;outline-offset:3px}' +
      '@supports (text-box:trim-both cap alphabetic){.cg-btn{text-box:trim-both cap alphabetic}}' +
      '@media(max-width:600px){#cg-banner{flex-direction:column;align-items:stretch;text-align:left}' +
      '#cg-banner p{flex:none}}';
    document.head.appendChild(el);
  }

  /* Keep keyboard focus in view above the banner (WCAG 2.2, 2.4.11).
     While the banner is open, the page keeps the banner's height free at
     its foot, and a control that takes focus behind the banner scrolls up. */
  function reserveSpace(b) {
    var root = document.documentElement, body = document.body, before = body.style.paddingBottom;
    function fit() {
      root.style.scrollPaddingBottom = (b.offsetHeight + 16) + 'px';
      body.style.paddingBottom = b.offsetHeight + 'px';
    }
    function onFocus(e) {
      var t = e.target;
      if (!t || !t.getBoundingClientRect || b.contains(t)) return;
      var r = t.getBoundingClientRect(), top = b.getBoundingClientRect().top;
      if (r.bottom > top - 8) window.scrollBy({ top: r.bottom - top + 16, behavior: 'instant' });
    }
    fit();
    window.addEventListener('resize', fit);
    /* Text spacing or zoom can make the banner taller without a resize event */
    var ro = window.ResizeObserver ? new ResizeObserver(fit) : null;
    if (ro) ro.observe(b);
    document.addEventListener('focusin', onFocus);
    return function release() {
      if (ro) ro.disconnect();
      window.removeEventListener('resize', fit);
      document.removeEventListener('focusin', onFocus);
      root.style.scrollPaddingBottom = '';
      body.style.paddingBottom = before;
    };
  }

  function show(why) {
    css();
    var b = document.createElement('div');
    b.id = 'cg-banner';
    b.setAttribute('role', 'dialog');
    b.setAttribute('aria-label', 'Analytics consent');
    b.innerHTML =
      '<p>' + (why === 'changed' ? 'The analytics here have changed since you accepted them, so they stay off until you choose again. ' :
               why === 'ended' ? 'Your previous analytics choice has expired. Analytics are off until you choose again. ' : '') +
      'This site uses Google Analytics to see which pages are read, and only if you accept. It sets cookies. <a href="/legal/#s5">What is collected</a></p>' +
      '<button type="button" class="cg-btn cg-btn--decline" id="cg-decline">Decline</button>' +
      '<button type="button" class="cg-btn cg-btn--accept" id="cg-accept">Accept analytics</button>';
    document.body.appendChild(b);
    var release = reserveSpace(b);
    document.getElementById('cg-accept').addEventListener('click', function () {
      set('accepted:' + SETUP + ':' + today()); loadAll(); release(); b.remove();
    });
    document.getElementById('cg-decline').addEventListener('click', function () {
      set('declined'); clearGaCookies(); release(); b.remove();
    });
  }

  /* ── public: footer "Cookie Settings" link ── */
  window.resetAnalyticsConsent = function () {
    try { localStorage.removeItem(STORE); } catch (e) {}
    clearGaCookies();
    /* Nothing was loaded on a protected page, so there is nothing to reload away: ask here. */
    if (QUIET) { if (!document.getElementById('cg-banner')) show('none'); return; }
    location.reload();
  };

  /* ── init ── */
  var c = choice();
  if (c === 'accepted') { loadAll(); }
  else if (c !== 'declined') {
    /* No choice yet, an acceptance given for an earlier setup, or one that has run its 12 months:
       load nothing, and ask unless this page never asks. An acceptance that has ended no longer
       covers the cookies it allowed, so they go now. */
    if (c === 'ended') clearGaCookies();
    if (!QUIET) {
      var ask = function () { show(c); };
      if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ask);
      else ask();
    }
  }
})();
