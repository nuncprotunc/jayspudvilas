/**
 * Jay Spudvilas — Shared Component System
 *
 * Injects the header and footer into every page automatically.
 * New pages only need:
 *   <div id="js-header"></div>
 *   <div id="js-footer"></div>
 *   <script src="/js/components.js"></script>
 *
 * Nav links, footer text and the mark are maintained here — one place only.
 *
 * A page can put its header on a field colour by setting
 *   <body data-band="yellow">   (Education)
 *   <body data-band="blue">     (Use, Privacy & Legal)
 * Styles are in /css/style.css.
 */

/* The mark: three bars (Education yellow, Law blue, Technology pink) crossing
   at one point. Where two bars overlap they overprint to a third colour. */
/* The three sites, for the strip at the foot of every page (same marks as
   on GlassCase and LightKey) */
const JS_FAMILY = {
  jay: `<svg viewBox="0 0 60 60" aria-hidden="true" focusable="false">
    <circle cx="30" cy="30" r="30" fill="#F6F6F2"/>
    <g transform="translate(30 30) scale(0.98)">
      <rect x="-5.5" y="-21" width="11" height="42" rx="5.5" fill="#2F5DF5"/>
      <rect x="-5.5" y="-21" width="11" height="42" rx="5.5" fill="#FFC933" transform="rotate(60)"/>
      <rect x="-5.5" y="-21" width="11" height="42" rx="5.5" fill="#F9477E" transform="rotate(120)"/>
      <path d="M11 0 L5.5 3.175 L5.5 -3.175 Z M-11 0 L-5.5 3.175 L-5.5 -3.175 Z" fill="#FF7A2F"/>
      <path d="M5.5 9.526 L5.5 3.175 L0 6.351 Z M-5.5 -9.526 L-5.5 -3.175 L0 -6.351 Z" fill="#8B3DEB"/>
      <path d="M-5.5 9.526 L0 6.351 L-5.5 3.175 Z M5.5 -9.526 L0 -6.351 L5.5 -3.175 Z" fill="#1DB86A"/>
      <path d="M5.5 3.175 L0 6.351 L-5.5 3.175 L-5.5 -3.175 L0 -6.351 L5.5 -3.175 Z" fill="#2E1418"/>
    </g>
  </svg>`,
  glasscase: `<svg viewBox="0 0 60 60" aria-hidden="true" focusable="false">
    <circle cx="30" cy="30" r="28.5" fill="#0F1730" stroke="#4A9FD8" stroke-width="3"/>
    <g transform="translate(9 9) scale(0.42)">
      <path d="M6 50 H25" fill="none" stroke="#E8F4F8" stroke-width="9" stroke-linecap="round"/>
      <path d="M34 16 L62 50 L34 50 Z" fill="#E8F4F8"/>
      <path d="M34 50 L62 50 L34 84 Z" fill="#8FB4D6"/>
      <path d="M74.4 41.6 L92.7 29.3" fill="none" stroke="#4A9FD8" stroke-width="8" stroke-linecap="round"/>
      <path d="M77 50 H95" fill="none" stroke="#3ABEF9" stroke-width="8" stroke-linecap="round"/>
      <path d="M74.4 58.4 L92.7 70.7" fill="none" stroke="#F4C430" stroke-width="8" stroke-linecap="round"/>
    </g>
  </svg>`,
  lightkey: `<svg viewBox="0 0 60 60" aria-hidden="true" focusable="false">
    <circle cx="30" cy="30" r="30" fill="#F5F0E8"/>
    <svg x="9" y="8.5" width="42" height="42" viewBox="6 5 88 88">
      <path d="M31 85V46A19 19 0 0 1 69 46V85Z" fill="#F1D4AE"/>
      <path d="M17 83V46A33 33 0 0 1 83 46V83H69V46A19 19 0 0 0 31 46V83Z" fill="#8B7355"/>
      <path d="M14.5 83a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2zM68.5 83a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z" fill="#5C4D3A"/>
      <path d="M37.5 84h25a2.5 2.5 0 0 1 0 5h-25a2.5 2.5 0 0 1 0-5z" fill="#3D7A8A"/>
      <path d="M46.12 31.51 L40.42 10.26 L59.58 10.26 L53.88 31.51Z" fill="#9A5530"/>
    </svg>
  </svg>`
};


function jsMark(extraClass) {
  return `<svg class="mark${extraClass ? ' ' + extraClass : ''}" viewBox="-24 -24 48 48" aria-hidden="true" focusable="false">
    <rect x="-5.5" y="-21" width="11" height="42" rx="5.5" fill="#2F5DF5"/>
    <rect x="-5.5" y="-21" width="11" height="42" rx="5.5" fill="#FFC933" transform="rotate(60)"/>
    <rect x="-5.5" y="-21" width="11" height="42" rx="5.5" fill="#F9477E" transform="rotate(120)"/>
    <path d="M11 0 L5.5 3.175 L5.5 -3.175 Z M-11 0 L-5.5 3.175 L-5.5 -3.175 Z" fill="#FF7A2F"/>
    <path d="M5.5 9.526 L5.5 3.175 L0 6.351 Z M-5.5 -9.526 L-5.5 -3.175 L0 -6.351 Z" fill="#8B3DEB"/>
    <path d="M-5.5 9.526 L0 6.351 L-5.5 3.175 Z M5.5 -9.526 L0 -6.351 L5.5 -3.175 Z" fill="#1DB86A"/>
    <path class="mark-core" d="M5.5 3.175 L0 6.351 L-5.5 3.175 L-5.5 -3.175 L0 -6.351 L5.5 -3.175 Z"/>
  </svg>`;
}


const JS_SITE = {

  header: `
    <a class="skip-link" href="#main">Skip to content</a>
    <header class="site-header" id="top">
      <div class="site-header__inner">
        <a href="/" class="brand" aria-label="Jay Spudvilas home">
          ${jsMark()}
          <span class="brand__name">Jay Spudvilas</span>
        </a>
        <button type="button" class="toggle menu-button" aria-expanded="false" aria-controls="siteNav" data-on-click="toggleMobileMenu">Menu</button>
        <nav class="site-nav" id="siteNav" aria-label="Primary">
          <a href="/work/">Work</a>
          <a href="/education/">Education</a>
          <a href="/cv/">CV</a>
          <a href="mailto:jay@jayspudvilas.com">Contact</a>
          <span class="site-nav__rule" aria-hidden="true"></span>
          <a href="https://glasscase.org">GlassCase</a>
          <a href="https://lightkey.org">LightKey</a>
        </nav>
        <div class="site-header__tools">
          <button type="button" class="toggle" id="jsReadingToggle"
                  aria-pressed="false"
                  title="Wider line spacing for easier reading">
            <b aria-hidden="true">Aa</b> <span class="toggle__label">Relaxed reading</span>
          </button>
          <button type="button" class="toggle" id="jsThemeToggle"
                  aria-pressed="false"
                  title="Switch between the light and dark themes">
            <svg class="toggle__icon" viewBox="0 0 20 20" aria-hidden="true" focusable="false"><path d="M15.6 12.6 A6.8 6.8 0 1 1 7.4 4.4 A5.4 5.4 0 0 0 15.6 12.6 Z" fill="currentColor"/></svg><span class="toggle__label">Dark</span>
          </button>
        </div>
      </div>
    </header>
  `,

  footer: `
    <footer class="site-footer" id="contact">
      <div class="stripe" aria-hidden="true"><i></i><i></i><i></i></div>
      <div class="site-footer__inner">
        <div class="site-footer__top">
          <div>
            ${jsMark()}
            <p class="site-footer__title">Get in touch</p>
            <a class="site-footer__email" href="mailto:jay@jayspudvilas.com">jay@jayspudvilas.com</a>
            <p class="site-footer__tagline">Jay Spudvilas. Fairness by design.</p>
            <p class="site-footer__wcag"><a class="site-footer__wcag-badge" href="https://www.w3.org/WAI/WCAG2AAA-Conformance" title="Explanation of WCAG 2 Level AAA conformance"><img src="/badges/wcag2.2AAA.png" width="88" height="31" alt="Level AAA conformance, W3C Web Content Accessibility Guidelines 2.2"></a><a href="/legal/#conformance">Accessibility statement</a></p>
          </div>
          <nav class="site-footer__cols" aria-label="Footer links">
            <div class="site-footer__col site-footer__col--tall">
              <h2>Site</h2>
              <a href="/">Home</a>
              <a href="/work/">Work</a>
              <a href="/education/">Education</a>
              <a href="/cv/">CV</a>
              <a href="mailto:jay@jayspudvilas.com">Contact</a>
            </div>
            <div class="site-footer__col">
              <h2>More</h2>
              <a href="/glossary/">Glossary</a>
              <a href="/legal/">Use, Privacy &amp; Legal</a>
              <a href="#" data-on-click="resetAnalyticsConsent">Cookie Settings</a>
            </div>
            <div class="site-footer__col">
              <h2>Elsewhere</h2>
              <a href="https://linkedin.com/in/jayspudvilas/" target="_blank" rel="noopener noreferrer" aria-describedby="new-tab-note" title="Opens in a new tab.">LinkedIn</a>
              <a href="https://orcid.org/0009-0000-0945-0380" target="_blank" rel="noopener noreferrer" aria-describedby="new-tab-note" title="Opens in a new tab.">ORCID</a>
              <a href="https://glasscase.substack.com/" target="_blank" rel="noopener noreferrer" aria-describedby="new-tab-note" title="Opens in a new tab.">Substack</a>
            </div>
          </nav>
        </div>
        <div class="family">
          <span class="family__label">The three sites</span>
          <a href="/" aria-current="true">${JS_FAMILY.jay}<span>Jay Spudvilas</span></a>
          <a href="https://glasscase.org/">${JS_FAMILY.glasscase}<span>GlassCase</span></a>
          <a href="https://lightkey.org/">${JS_FAMILY.lightkey}<span>LightKey</span></a>
          <a class="site-footer__totop" href="#top">Back to top<svg width="11" height="11" viewBox="0 0 10 10" aria-hidden="true" focusable="false"><path d="M5 9 V1.5 M1.5 5 L5 1.5 L8.5 5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></a>
        </div>
        <div class="site-footer__bottom">
          <p class="site-footer__copyright">&copy; 2014&ndash;2027 Jay Spudvilas. Built in Australia.</p>
          <p class="site-footer__legal">Information only, not legal advice. GlassCase® is a <a href="https://search.ipaustralia.gov.au/trademarks/search/view/2622499" target="_blank" rel="noopener noreferrer" aria-describedby="new-tab-note" title="Opens in a new tab.">registered trade mark<span class="visually-hidden">: the GlassCase record on IP Australia</span></a> of Jayden Spudvilas-Powell.</p>
        </div>
      </div>
    </footer>
  `
};

function jsStore(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    localStorage.setItem(key, value);
  } catch (e) { /* storage blocked: preferences just won't persist */ }
  return null;
}

function jsInjectComponents() {
  const headerEl = document.getElementById('js-header');
  const footerEl = document.getElementById('js-footer');

  if (headerEl) headerEl.outerHTML = JS_SITE.header;
  if (footerEl) footerEl.outerHTML = JS_SITE.footer;

  // Field-colour header, when the page asks for one
  const band = document.body.getAttribute('data-band');
  const header = document.querySelector('.site-header');
  if (band && header) header.classList.add('band', 'band--' + band);

  // Mark the current page in the header and footer menus. A page inside a
  // section (for example /education/curriculum/) marks that section's link.
  const here = location.pathname.replace(/index\.html$/, '');
  document.querySelectorAll('.site-nav a[href^="/"], .site-footer__col a[href^="/"]').forEach((a) => {
    const href = a.getAttribute('href');
    if (href === here) a.setAttribute('aria-current', 'page');
    else if (href !== '/' && here.startsWith(href)) a.setAttribute('aria-current', 'true');
  });
}

function toggleMobileMenu() {
  const nav = document.getElementById('siteNav');
  const button = document.querySelector('.menu-button');
  if (!nav || !button) return;
  const open = !nav.classList.contains('is-open');
  nav.classList.toggle('is-open', open);
  button.setAttribute('aria-expanded', String(open));
  button.textContent = open ? 'Close' : 'Menu';
}

function closeMobileMenu() {
  const nav = document.getElementById('siteNav');
  const button = document.querySelector('.menu-button');
  if (!nav || !button || !nav.classList.contains('is-open')) return;
  const hadFocus = nav.contains(document.activeElement);
  nav.classList.remove('is-open');
  button.setAttribute('aria-expanded', 'false');
  button.textContent = 'Menu';
  // Focus would otherwise stay on a link that is now hidden (WCAG 2.4.3)
  if (hadFocus) button.focus();
}

function jsInitReadingToggle() {
  const btn = document.getElementById('jsReadingToggle');
  if (!btn) return;
  const root = document.documentElement;

  function apply(on) {
    if (on) root.setAttribute('data-reading', 'relaxed');
    else root.removeAttribute('data-reading');
    btn.setAttribute('aria-pressed', String(on));
    document.body.classList.toggle('reading-relaxed', on);
  }

  // The <head> of each page sets data-reading before first paint; mirror it here.
  apply(root.getAttribute('data-reading') === 'relaxed' || jsStore('js-reading') === 'relaxed');
  btn.addEventListener('click', function () {
    const on = btn.getAttribute('aria-pressed') !== 'true';
    apply(on);
    jsStore('js-reading', on ? 'relaxed' : 'standard');
  });
}

function jsInitThemeToggle() {
  const btn = document.getElementById('jsThemeToggle');
  if (!btn) return;
  const root = document.documentElement;

  const themeMeta = document.querySelector('meta[name="theme-color"]');
  const lightColour = themeMeta ? themeMeta.getAttribute('content') : null;

  function apply(dark) {
    if (dark) root.setAttribute('data-theme', 'dark');
    else root.removeAttribute('data-theme');
    btn.setAttribute('aria-pressed', String(dark));
    // Browser chrome on phones: Midnight in dark, unless the page has a field-colour header
    if (themeMeta && !document.body.getAttribute('data-band')) themeMeta.setAttribute('content', dark ? '#0E1326' : lightColour);
  }

  // The <head> of each page sets data-theme before first paint; mirror it here. Until someone
  // picks a theme, that is the device's light or dark setting, and the page keeps following it.
  apply(root.getAttribute('data-theme') === 'dark');
  const mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  if (mq && mq.addEventListener) mq.addEventListener('change', function (e) { if (!jsStore('js-theme')) apply(e.matches); });
  btn.addEventListener('click', function () {
    const dark = root.getAttribute('data-theme') !== 'dark';
    apply(dark);
    jsStore('js-theme', dark ? 'dark' : 'light');
  });
}

/* A page's section menu (<nav data-jumpnav>): marks the section being read and
   keeps that link in view when the menu scrolls sideways on small screens. */
function jsInitJumpNav() {
  const nav = document.querySelector('[data-jumpnav]');
  if (!nav) return;
  const row = nav.firstElementChild;
  const pairs = [...nav.querySelectorAll('a[href^="#"]')]
    .map((a) => [a, document.getElementById(a.getAttribute('href').slice(1))])
    .filter(([, t]) => t);
  let current = null;
  let queued = false;
  function mark() {
    queued = false;
    const line = nav.getBoundingClientRect().bottom + 40;
    let pick = null;
    for (const [a, t] of pairs) if (t.getBoundingClientRect().top <= line) pick = a;
    const de = document.documentElement;
    if (de.scrollTop + window.innerHeight >= de.scrollHeight - 4 && pairs.length) pick = pairs[pairs.length - 1][0];
    if (pick === current) return;
    if (current) current.removeAttribute('aria-current');
    current = pick;
    if (!pick) return;
    pick.setAttribute('aria-current', 'true');
    // While a link in the menu has keyboard focus, keep that link in view instead (WCAG 2.4.12)
    if (nav.contains(document.activeElement)) return;
    const r = row.getBoundingClientRect(), p = pick.getBoundingClientRect();
    if (p.left < r.left + 16 || p.right > r.right - 40) {
      row.scrollBy({ left: p.left - r.left - 24 });
    }
  }
  // A link that takes keyboard focus scrolls fully into the menu's view, focus ring included
  nav.addEventListener('focusin', (e) => {
    const a = e.target.closest('a'); if (!a) return;
    const r = row.getBoundingClientRect(), p = a.getBoundingClientRect();
    const left = Math.max(r.left, 0), right = Math.min(r.right, document.documentElement.clientWidth);
    if (p.left < left + 8) row.scrollBy({ left: p.left - left - 12 });
    else if (p.right > right - 8) row.scrollBy({ left: p.right - right + 12 });
  });
  // The menu shows its hairline only once it sticks to the top (see the CSS). A one-pixel
  // flag where the menu starts tells us: once the flag has scrolled off the top, it is stuck.
  if ('IntersectionObserver' in window) {
    const flag = document.createElement('div');
    flag.className = 'jump-nav__mark';
    flag.setAttribute('aria-hidden', 'true');
    nav.before(flag);
    new IntersectionObserver((es) => {
      nav.dataset.stuck = es[es.length - 1].boundingClientRect.top < 0 ? 'true' : 'false';
    }).observe(flag);
  }
  window.addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(mark); } }, { passive: true });
  window.addEventListener('resize', mark);
  mark();
}

function jsInit() {
  jsInjectComponents();
  jsInitReadingToggle();
  jsInitThemeToggle();
  jsInitJumpNav();
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeMobileMenu();
  });
}

// This script sits at the end of <body>, so the placeholders already exist:
// build the header straight away rather than waiting, to avoid a layout jump.
if (document.getElementById('js-header') || document.readyState !== 'loading') jsInit();
else document.addEventListener('DOMContentLoaded', jsInit);

/* Buttons and links name the function they run in a data-on-click,
   data-on-input or data-on-change attribute. The content security policy
   blocks inline onclick="…" handlers, so one listener here runs them. */
(function () {
  function run(e) {
    var attr = 'data-on-' + e.type;
    var el = e.target && e.target.closest ? e.target.closest('[' + attr + ']') : null;
    if (!el) return;
    var fn = window[el.getAttribute(attr)];
    if (typeof fn !== 'function') return;
    if (e.type === 'click' && el.tagName === 'A') e.preventDefault();
    fn.call(el, el, e);
  }
  ['click', 'input', 'change'].forEach(function (type) {
    document.addEventListener(type, run);
  });
})();
