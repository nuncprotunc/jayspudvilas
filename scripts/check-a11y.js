#!/usr/bin/env node
/*
  Runs the automated accessibility tests that stand behind the accessibility
  statement on the legal page (WORKFLOW.md, "Accessibility statement and
  practice").

  Usage:   node scripts/check-a11y.js              every page
           node scripts/check-a11y.js /legal/      only the pages named
  Needs:   Playwright with Chromium, and axe-core
           (npm i -g playwright axe-core && npx playwright install chromium)

  It serves this folder on a free local port and opens every page in
  sitemap.xml plus 404.html in the light and the dark theme, at desktop
  (1280px) and phone (390px) widths, with every fold closed and then open.
  Each time it runs axe-core with the rules for this site's level. On a
  Level AAA site it also turns Relaxed reading on and fails if any line of
  text is longer than 80 characters (WCAG 1.4.8).

  The site is recognised from the CNAME file. Automated tests find only some
  problems: the hand checks listed in the statement still have to be done.

  A pass on every page writes its date to scripts/a11y-last-run.json. The
  statement on the legal page must show that date (scripts/check-dates.py).
*/
const http = require('http');
const fs = require('fs');
const path = require('path');

function need(name, hint) {
  try { return require(name); } catch (e) {
    try { return require(path.join(require('child_process').execSync('npm root -g').toString().trim(), name)); }
    catch (e2) { console.error(`${name} is not installed. Run: ${hint}`); process.exit(2); }
  }
}
const { chromium } = need('playwright', 'npm i -g playwright && npx playwright install chromium');
const axePath = (() => {
  for (const base of [null, (() => { try { return require('child_process').execSync('npm root -g').toString().trim(); } catch (e) { return null; } })()]) {
    try { return base ? require.resolve(path.join(base, 'axe-core/axe.min.js')) : require.resolve('axe-core/axe.min.js'); } catch (e) { /* try the next place */ }
  }
  console.error('axe-core is not installed. Run: npm i -g axe-core'); process.exit(2);
})();
const AXE = fs.readFileSync(axePath, 'utf8');

const ROOT = path.resolve(__dirname, '..');
const HOST = fs.existsSync(path.join(ROOT, 'CNAME')) ? fs.readFileSync(path.join(ROOT, 'CNAME'), 'utf8').trim() : '';
/* theme: the storage key each site reads before first paint, and the value
   that is not its default. relaxed: the key that turns Relaxed reading on. */
const SITES = {
  'jayspudvilas.com': { level: 'AAA', theme: 'js-theme', relaxed: 'js-reading' },
  'lightkey.org': { level: 'AAA', theme: 'lightkey-theme', relaxed: 'lightkey-reading' },
  'glasscase.org': { level: 'AA', theme: 'glasscase-theme', relaxed: null },
};
const SITE = SITES[HOST] || { level: 'AA', theme: null, relaxed: null };
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'].concat(SITE.level === 'AAA' ? ['wcag2aaa'] : []);

const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif',
  '.woff2': 'font/woff2', '.woff': 'font/woff', '.json': 'application/json', '.xml': 'application/xml', '.ico': 'image/x-icon', '.csv': 'text/csv' };

function fileFor(urlPath) {
  const p = decodeURIComponent(urlPath.split(/[?#]/)[0]);
  for (const c of [p, p + '.html', path.join(p, 'index.html')]) {
    const f = path.join(ROOT, c);
    if (f.startsWith(ROOT) && fs.existsSync(f) && fs.statSync(f).isFile()) return f;
  }
  return null;
}

function pages() {
  const asked = process.argv.slice(2).filter(a => a.startsWith('/'));
  if (asked.length) return asked;
  const list = new Set();
  const sm = path.join(ROOT, 'sitemap.xml');
  if (fs.existsSync(sm)) {
    for (const m of fs.readFileSync(sm, 'utf8').matchAll(/<loc>\s*([^<\s]+)\s*<\/loc>/g)) {
      const u = new URL(m[1]);
      if (!/\.(pdf|png|jpe?g|csv|zip)$/i.test(u.pathname)) list.add(u.pathname);
    }
  }
  if (fs.existsSync(path.join(ROOT, '404.html'))) list.add('/404.html');
  if (!list.size) list.add('/');
  return [...list];
}

/* Runs in the page: the longest line of text, in characters, per element over the limit */
function longLines(limit) {
  const out = [];
  const main = document.querySelector('main') || document.body;
  for (const el of main.querySelectorAll('p, li, dd, dt, td, th, figcaption, blockquote')) {
    if (!el.offsetParent || el.querySelector('p, li, dd, dt, td, th, figcaption, blockquote')) continue;
    const lines = {}; const range = document.createRange();
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = walk.nextNode())) {
      if (n.parentElement.closest('.visually-hidden, [hidden]')) continue;
      for (let i = 0; i < n.length; i++) {
        range.setStart(n, i); range.setEnd(n, i + 1);
        const r = range.getClientRects()[0];
        if (r && r.width >= 1) { const k = Math.round(r.top); lines[k] = (lines[k] || 0) + 1; }
      }
    }
    const counts = Object.values(lines);
    if (counts.length > 1 && Math.max(...counts) > limit) out.push(`a line of ${Math.max(...counts)} characters in "${el.textContent.trim().slice(0, 40)}"`);
  }
  return out;
}

(async () => {
  const server = http.createServer((req, res) => {
    const f = fileFor(req.url);
    if (!f) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(f).toLowerCase()] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(res);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch();
  const bad = []; const list = pages(); const themesSeen = new Set();

  const open = async (width, store) => {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, bypassCSP: true });
    await ctx.addInitScript(s => { try { localStorage.setItem('analytics_consent', 'declined'); for (const k in s) localStorage.setItem(k, s[k]); } catch (e) {} }, store);
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1)/, route => route.abort());
    return ctx;
  };
  const folds = (page, on) => page.evaluate(on => {
    document.querySelectorAll('details').forEach(d => { d.open = on; });
    if (on) document.querySelectorAll('[role="tabpanel"]').forEach(t => { t.classList.remove('is-inactive'); t.hidden = false; });
  }, on);

  for (const theme of ['light', 'dark']) {
    for (const width of [1280, 390]) {
      const ctx = await open(width, SITE.theme ? { [SITE.theme]: theme } : {});
      const page = await ctx.newPage();
      for (const p of list) {
        await page.goto(base + p, { waitUntil: 'load' });
        await page.waitForTimeout(150);
        themesSeen.add(theme + ':' + (await page.evaluate(() => document.documentElement.getAttribute('data-theme') || 'default')));
        await page.addScriptTag({ content: AXE });
        for (const on of [false, true]) {
          await folds(page, on);
          const found = await page.evaluate(tags => axe.run(document, { runOnly: tags }).then(r => r.violations.map(v => `${v.id} (${v.nodes.length}): ${v.nodes[0].target.join(' ')}`)), TAGS);
          for (const line of found) bad.push(`${p} ${theme} ${width}px, folds ${on ? 'open' : 'closed'}: ${line}`);
        }
      }
      await ctx.close();
    }
  }

  if (SITE.level === 'AAA' && SITE.relaxed) {
    const ctx = await open(1280, { [SITE.relaxed]: 'relaxed' });
    const page = await ctx.newPage();
    for (const p of list) {
      await page.goto(base + p, { waitUntil: 'load' });
      await page.waitForTimeout(250);
      await folds(page, true);
      for (const line of await page.evaluate(longLines, 80)) bad.push(`${p} Relaxed reading: ${line}`);
    }
    await ctx.close();
  }

  await browser.close(); server.close();
  // Both themes must really have been shown, or the run proves less than it says
  if (SITE.theme && new Set([...themesSeen].map(t => t.split(':')[1])).size < 2) bad.push(`The theme did not change between runs (${[...themesSeen].join(', ')}). Check the storage key in SITES.`);
  if (bad.length) { console.log(`Accessibility failed: ${bad.length} finding(s).\n  ` + [...new Set(bad)].join('\n  ')); process.exit(1); }
  console.log(`Accessibility passed on ${list.length} pages: axe-core, WCAG 2.2 Level ${SITE.level} rules, light and dark themes, 1280px and 390px, folds closed and open` +
    (SITE.level === 'AAA' && SITE.relaxed ? '; Relaxed reading keeps every line to 80 characters or fewer.' : '.'));
  // A pass on every page is recorded, so the date in the accessibility statement can only be the date of a real run.
  // scripts/check-dates.py compares the statement with this file (WORKFLOW.md, "Accessibility statement and practice").
  if (!process.argv.slice(2).some(a => a.startsWith('/'))) {
    const date = new Intl.DateTimeFormat('en-CA', { timeZone: 'Australia/Melbourne' }).format(new Date());
    fs.writeFileSync(path.join(__dirname, 'a11y-last-run.json'), JSON.stringify({ date, pages: list.length, level: SITE.level }, null, 1) + '\n');
    console.log(`Recorded a full pass on ${date} in scripts/a11y-last-run.json.`);
  }
})();
