#!/usr/bin/env node
/*
  Crawls the site from its home page, following ordinary links only (the way a search engine or a
  reader does), and compares what it reaches with sitemap.xml and the files in the repository.

  It fails when:
    - a link on the site leads to nothing;
    - a page listed in sitemap.xml cannot be reached by links from the home page;
    - a page or file reached by links is not in sitemap.xml and crawl.json does not say why;
    - an HTML page in the repository cannot be reached by links and crawl.json does not say why.

  crawl.json records each intended exception with its reason:
    { "not_in_sitemap": { "path": "why" }, "not_linked": { "path": "why" } }

  Usage:  node scripts/check-crawl.js
  Needs:  Playwright with Chromium (npm i -g playwright && npx playwright install chromium)
*/
const http = require('http'), fs = require('fs'), path = require('path'), cp = require('child_process');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  try { ({ chromium } = require(path.join(cp.execSync('npm root -g').toString().trim(), 'playwright'))); }
  catch (e2) { console.error('Playwright is not installed. Run: npm i -g playwright && npx playwright install chromium'); process.exit(2); }
}
const ROOT = path.resolve(__dirname, '..');
const PROD = 'https://' + fs.readFileSync(path.join(ROOT, 'CNAME'), 'utf8').trim();
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.png': 'image/png', '.jpg': 'image/jpeg', '.pdf': 'application/pdf', '.csv': 'text/csv' };
const fileFor = p => { p = decodeURIComponent(p.split('#')[0].split('?')[0]); for (const c of [p, p + '.html', path.join(p, 'index.html')]) { const f = path.join(ROOT, c); if (f.startsWith(ROOT) && fs.existsSync(f) && fs.statSync(f).isFile()) return path.relative(ROOT, f); } return null; };
const conf = fs.existsSync(path.join(ROOT, 'crawl.json')) ? JSON.parse(fs.readFileSync(path.join(ROOT, 'crawl.json'), 'utf8')) : {};
const okOutside = conf.not_in_sitemap || {}, okUnlinked = conf.not_linked || {};

(async () => {
  const server = http.createServer((req, res) => { const f = fileFor(req.url); if (!f) { res.writeHead(404); return res.end(); } res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(path.join(ROOT, f)).pipe(res); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch(); const page = await browser.newPage();
  const seen = new Map(), queue = ['/'], from = { '/': 'the start' }, problems = [];
  while (queue.length) {
    const u = queue.shift(), f = fileFor(u);
    if (!f) { problems.push(`a link leads to nothing: ${u} (on ${from[u]})`); continue; }
    if (seen.has(f)) continue; seen.set(f, u);
    if (!f.endsWith('.html')) continue;
    await page.goto(base + '/' + f, { waitUntil: 'networkidle' }).catch(() => {});
    const links = await page.evaluate(prod => [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')).filter(h => h && !/^(mailto:|tel:|#|javascript:)/.test(h)).map(h => { try { const x = new URL(h, prod + location.pathname.replace(/index\.html$/, '').replace(/\.html$/, '')); return x.origin === prod ? x.pathname : null; } catch (e) { return null; } }).filter(Boolean), PROD);
    for (const l of links) { if (!(l in from)) from[l] = u; const lf = fileFor(l); if (!lf || !seen.has(lf)) queue.push(l); }
  }
  await browser.close(); server.close();
  const sitemap = [...fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8').matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => [m[1], fileFor(m[1].replace(PROD, '') || '/')]);
  const found = [...seen.keys()], listed = sitemap.map(s => s[1]);
  for (const [loc, f] of sitemap) { if (!f) problems.push(`sitemap.xml lists an address with no file: ${loc}`); else if (!found.includes(f)) problems.push(`in sitemap.xml but no link from the home page reaches it: ${f}`); }
  for (const f of found) if (!listed.includes(f) && !(f in okOutside)) problems.push(`reached by links but not in sitemap.xml, and crawl.json gives no reason: ${f}`);
  const pages = cp.execSync('git ls-files "*.html"', { cwd: ROOT }).toString().trim().split('\n');
  for (const f of pages) if (!found.includes(f) && !(f in okUnlinked) && !Object.keys(okUnlinked).some(k => k.endsWith('/') && f.startsWith(k))) problems.push(`a page in the repository that no link reaches, and crawl.json gives no reason: ${f}`);
  if (problems.length) { console.log(problems.map(x => '  ' + x).join('\n')); console.log(`Crawl: ${problems.length} to fix.`); process.exit(1); }
  console.log(`Crawl passed: ${found.filter(f => f.endsWith('.html')).length} pages and ${found.filter(f => !f.endsWith('.html')).length} files reached from the home page; all ${sitemap.length} sitemap addresses are among them; ${Object.keys(okOutside).length} left out of the sitemap on purpose.`);
})();
