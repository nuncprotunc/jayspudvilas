#!/usr/bin/env node
/* Opens every page in sitemap.xml in a real browser, lets its scripts run, and reads what the page then tells
   search engines. Google does the same. A script could add a "noindex" tag that is in none of our files.

     node scripts/check-search-tags.js                        this folder
     node scripts/check-search-tags.js https://example.org    the live site

   It fails if a page tells search engines to leave it out, or names another page as its main address.
   It starts with a page of its own that does both from a script, to show that it would notice. */
'use strict';
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {                  // installed for the whole computer
  ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright')));
}
const ROOT = path.join(__dirname, '..'), live = (process.argv[2] || '').replace(/\/$/, '');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.json': 'application/json' };
const PLANTED = '/planted-by-the-check', TRICK = `<!doctype html><title>T</title><script>const m = document.createElement('meta'); m.name = 'ro' + 'bots'; m.content = 'no' + 'index'; document.head.append(m); const l = document.createElement('link'); l.rel = 'canonical'; l.href = 'https://example.org/'; document.head.append(l)</script>`;
const serve = () => new Promise(ok => {
  const s = http.createServer((q, r) => {
    const p = decodeURIComponent(q.url.split('?')[0]);
    if (p === PLANTED) { r.writeHead(200, { 'Content-Type': TYPES['.html'] }); return r.end(TRICK); }
    const f = [p, p + '.html', path.join(p, 'index.html')].map(x => path.join(ROOT, x)).find(x => x.startsWith(ROOT) && fs.existsSync(x) && fs.statSync(x).isFile());
    r.writeHead(f ? 200 : 404, { 'Content-Type': TYPES[path.extname(f || '')] || 'application/octet-stream' }); r.end(f ? fs.readFileSync(f) : '');
  });
  s.listen(0, '127.0.0.1', () => ok([`http://127.0.0.1:${s.address().port}`, s]));
});
(async () => {
  const [base, server] = await serve(), browser = await chromium.launch(), bad = [];
  const xml = live ? await (await fetch(live + '/sitemap.xml')).text() : fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8');
  const all = [...xml.matchAll(/<loc>([^<\s]+)<\/loc>/g)].map(m => m[1]), pages = all.filter(u => !/\.pdf$/.test(u));
  const read = async (url, address) => {
    const c = await browser.newContext(), p = await c.newPage();
    await p.route('**/*', r => r.request().url().startsWith(new URL(url).origin) ? r.continue() : r.abort());
    const a = await p.goto(url, { waitUntil: 'load' }); await p.waitForTimeout(400);
    const said = await p.evaluate(() => [...document.querySelectorAll('meta')].map(m => [(m.getAttribute('name') || '').trim().toLowerCase(), m.content]).filter(m => /^(robots|[a-z-]*bot(-[a-z]+)?)$/.test(m[0])).map(m => m.join(': '))
      .concat([...document.querySelectorAll('link')].filter(l => l.relList.contains('canonical')).map(l => 'main address: ' + l.href)));
    await c.close();
    if (a.status() !== 200) return [`answered ${a.status()}`];
    return said.filter(s => s.startsWith('main address: ') ? s !== 'main address: ' + address : /noindex|unavailable_after|\bnone\b/i.test(s.replace(/max-image-preview\s*:\s*none/i, '')));
  };
  const trick = await read(base + PLANTED, 'https://example.org' + PLANTED);
  if (trick.length !== 2) bad.push('The check did not notice its own planted page, so it proves nothing. It saw: ' + (trick.join(', ') || 'nothing'));
  if (!pages.length) bad.push('sitemap.xml lists no pages');
  for (const u of pages) for (const s of await read(live ? u : base + new URL(u).pathname, u)) bad.push(`${u}: ${s}`);
  await browser.close(); server.close();
  if (bad.length) { console.log(bad.join('\n')); console.log(`\n${bad.length} problem(s): a page we want found tells search engines to leave it out once its scripts have run.`); process.exit(1); }
  console.log(`Search tags passed on ${live || 'this folder'}: ${pages.length} pages opened in a browser, and none tells search engines to stay away after its scripts have run.`);
})();
