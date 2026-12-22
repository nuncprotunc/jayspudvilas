#!/usr/bin/env node
/*
  Checks that every page gets a reader to its main part quickly on a phone (WORKFLOW.md, "The main
  part comes first"). It measures two things on a 390 x 844 screen:

    - depth: how many phone screens down the main part starts. The main part is what the page is for:
      the worksheet, the first step, the list, the essay. page-order.json names it for every page. The
      aim is within one screen, and the limit is one and a half. A page that needs more has its own
      limit in page-order.json, with the reason.
    - order: that the page never shows things in one order and gives them to a keyboard or screen
      reader in another. If the next control sits well above the last one, the layout has moved
      something with CSS that should be moved in the page itself.

  Usage:   node scripts/check-depth.js            every page in sitemap.xml plus 404.html
           node scripts/check-depth.js matrix     only pages whose address contains "matrix"
           node scripts/check-depth.js --list     also print every page's figure
  Needs:   Playwright with Chromium (npm i -g playwright && npx playwright install chromium)

  A new page fails until page-order.json says what its main part is. Choose that before the page is
  laid out: if it is hard to name, the page is trying to do too much.

  It measures distance, not meaning. It cannot tell whether what comes first is the right thing, or
  whether a warning someone needs has been pushed too far down: a person decides that.
*/
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  try { ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright'))); }
  catch (e2) { console.error('Playwright is not installed. Run: npm i -g playwright && npx playwright install chromium'); process.exit(2); }
}
const ROOT = path.resolve(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.json': 'application/json' };
function fileFor(u) { const p = decodeURIComponent(u.split(/[?#]/)[0]); for (const c of [p, p + '.html', path.join(p, 'index.html')]) { const f = path.join(ROOT, c); if (f.startsWith(ROOT) && fs.existsSync(f) && fs.statSync(f).isFile()) return f; } return null; }
const args = process.argv.slice(2), only = args.find(a => !a.startsWith('--')) || '', list = args.includes('--list');
const xml = fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8');
const site = (xml.match(/<loc>https?:\/\/[^/]+/) || [''])[0].replace('<loc>', '');
const PAGES = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1].replace(site, '') || '/').concat(['/404.html']).filter(p => (!/\.[a-z0-9]{2,5}$/i.test(p) || /\.html$/.test(p)) && p.includes(only));
const PLAN = JSON.parse(fs.readFileSync(path.join(ROOT, 'page-order.json'), 'utf8'));
const LIMIT = PLAN.limit, W = 390, H = 844, JUMP = 160;   // px: a control this far above the one before it is a jump back
const median = a => { a = [...a].sort((x, y) => x - y); const n = a.length; return n % 2 ? a[(n - 1) / 2] : (a[n / 2 - 1] + a[n / 2]) / 2; };

(async () => {
  const server = http.createServer((q, r) => { const f = fileFor(q.url); if (!f) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
  await new Promise(ok => server.listen(0, '127.0.0.1', ok));
  const origin = `http://127.0.0.1:${server.address().port}`, b = await chromium.launch(), bad = [], figs = [];
  for (const url of PAGES) {
    const plan = PLAN.pages[url];
    if (!plan) { bad.push(`${url}: not in page-order.json. Say what this page is for (its main part) and add it.`); continue; }
    if (plan.max && !plan.why) bad.push(`${url}: has its own limit (${plan.max}) with no reason. Add "why".`);
    const c = await b.newContext({ viewport: { width: W, height: H }, reducedMotion: 'reduce' }), p = await c.newPage();
    await p.route('**/*', r => r.request().url().startsWith(origin) ? r.continue() : r.abort());
    await p.goto(origin + url, { waitUntil: 'load' }); await p.waitForTimeout(250);
    const h = await p.locator(plan.main).filter({ visible: true }).first().elementHandle({ timeout: 2500 }).catch(() => null);
    if (!h) { bad.push(`${url}: its main part (${plan.what}) was not found with "${plan.main}". Update page-order.json.`); await c.close(); continue; }
    const depth = await h.evaluate((e, H) => (e.getBoundingClientRect().top + scrollY) / H, H), max = plan.max || LIMIT;
    figs.push([url, depth, plan.what, max]);
    if (depth > max) bad.push(`${url}: ${plan.what} starts ${depth.toFixed(1)} phone screens down (limit ${max}). Move what comes before it below it, fold it or shorten it.`);
    const jumps = await p.evaluate(J => {
      const m = document.querySelector('main') || document.body, out = []; let last = null;
      for (const x of m.querySelectorAll('a[href], button, input, select, textarea, summary, [tabindex="0"]')) {
        if (x.disabled || x.tabIndex < 0 || !x.checkVisibility({ checkVisibilityCSS: true }) || x.closest('#cg-banner, dialog')) continue;
        const r = x.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
        const now = { y: r.top + scrollY, t: (x.innerText || x.getAttribute('aria-label') || x.name || x.tagName).replace(/\s+/g, ' ').trim().slice(0, 40) };
        if (last && now.y < last.y - J) out.push(`from "${last.t}" back up ${Math.round(last.y - now.y)}px to "${now.t}"`); last = now;
      } return out; }, JUMP);
    for (const j of jumps) bad.push(`${url}: on a phone, Tab goes ${j}. Put it where it is shown, in the page itself.`);
    await c.close();
  }
  await b.close(); server.close();
  if (list) for (const [u, d, w, m] of figs.sort((x, y) => y[1] - x[1])) console.log(`${d.toFixed(2).padStart(5)}  ${u}  (${w}${m !== LIMIT ? `, limit ${m}` : ''})`);
  if (!only) for (const u of Object.keys(PLAN.pages)) if (!PAGES.includes(u)) bad.push(`${u}: in page-order.json but not on the site. Remove it.`);
  const sum = figs.length ? `${figs.length} pages, median ${median(figs.map(f => f[1])).toFixed(2)} phone screens to the main part, ${figs.filter(f => f[1] <= 1).length} within one screen` : 'no pages';
  if (bad.length) { console.log(bad.join('\n')); console.log(`\nDepth check failed: ${bad.length} problem(s). ${sum}.`); process.exit(1); }
  console.log(`Depth check passed: ${sum}. No page jumps back up for a keyboard. It measures distance, not whether the right thing comes first: a person judges that.`);
})();
