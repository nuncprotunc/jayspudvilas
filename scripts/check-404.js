// Proves that a wrong or old address is not passed on from the page-not-found page.
//
// It opens a missing address that carries a made-up secret, in a real browser, then follows the
// link to the home page. No request after the first may carry that address in its Referer header,
// and the home page must not be able to read it (document.referrer, which is what analytics reads).
//
//   node scripts/check-404.js                          this folder, served the way the live site serves it
//   node scripts/check-404.js https://example.org      the live site: run it after every change to 404.html
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {                  // installed for the whole computer
  ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright')));
}
const ROOT = path.join(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.json': 'application/json' };

function serve() {
  // The live headers (_headers, the block for every page) and the live rule: anything missing gets 404.html
  const headers = {};
  const block = fs.readFileSync(path.join(ROOT, '_headers'), 'utf8').split(/\n(?=\S)/).find(b => b.startsWith('/*')) || '';
  for (const l of block.split('\n').slice(1)) { const m = l.match(/^\s+([\w-]+):\s*(.+)$/); if (m && !/transport|content-security/i.test(m[1])) headers[m[1]] = m[2]; }
  const s = http.createServer((q, r) => {
    const p = path.normalize(decodeURIComponent(q.url.split('?')[0])).replace(/^([.][.][/\\])+/, '');
    const f = [p, p + 'index.html', p + '/index.html', p + '.html'].map(x => path.join(ROOT, x)).find(x => x.startsWith(ROOT) && fs.existsSync(x) && fs.statSync(x).isFile());
    const file = f || path.join(ROOT, '404.html');
    r.writeHead(f ? 200 : 404, { ...headers, 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
    r.end(fs.readFileSync(file));
  });
  return new Promise(ok => s.listen(0, '127.0.0.1', () => ok([`http://127.0.0.1:${s.address().port}`, s])));
}

(async () => {
  let [base, server] = [process.argv[2] && process.argv[2].replace(/\/$/, ''), null];
  if (!base) [base, server] = await serve();
  const browser = await chromium.launch(), bad = [];
  for (const missing of ['no-such-page', 'no/such/folder/page.html', 'no-such-page/']) {
    const page = await (await browser.newContext()).newPage(), seen = [], reads = [];
    page.on('request', r => reads.push(r.allHeaders().then(h => seen.push({ url: r.url(), ref: h.referer || '', nav: r.isNavigationRequest() })).catch(() => {})));
    const secret = 'made-up-' + Math.random().toString(36).slice(2, 10), address = `${base}/${missing}?reference=${secret}`;
    const carries = x => x.includes(secret) || x.includes('no-such-page') || x.includes('no/such/');
    const answer = await page.goto(address, { waitUntil: 'load' });
    if (answer.status() !== 404) bad.push(`/${missing}: answered ${answer.status()}, not 404`);
    await page.waitForTimeout(server ? 200 : 1200); await Promise.all(reads);
    const onPage = seen.filter(s => !s.nav), loaded = onPage.length;
    for (const s of onPage) if (carries(s.ref)) bad.push(`/${missing}: loading ${s.url.replace(base, '')} passed the address on`);
    const mark = seen.length;
    await Promise.all([page.waitForNavigation({ waitUntil: 'load' }), page.locator('main a[href="/"], a[href="/"]').first().click()]);
    await page.waitForTimeout(server ? 100 : 500); await Promise.all(reads);
    const next = seen.slice(mark).find(s => s.nav);
    if (!next) bad.push(`/${missing}: the click on Home was not seen, so nothing was proved`);
    else if (carries(next.ref)) bad.push(`/${missing}: following Home passed the address on (Referer: ${next.ref.replace(secret, '...')})`);
    const read = await page.evaluate(() => document.referrer);
    if (carries(read)) bad.push(`/${missing}: the home page can read the address (document.referrer)`);
    console.log(`/${missing}: ${answer.status()}, ${loaded} file(s) loaded, then Home with Referer "${next ? next.ref.replace(secret, '...') : ''}" and document.referrer "${read.replace(secret, '...')}"`);
    await page.context().close();
  }
  await browser.close(); if (server) server.close();
  if (bad.length) { console.log('\n' + bad.join('\n')); console.log(`\n${bad.length} problem(s). 404.html must carry <meta name="referrer" content="no-referrer"> before anything loads.`); process.exit(1); }
  console.log(`\nPage-not-found check passed on ${process.argv[2] || 'this folder'}: a missing address is not passed on.`);
})();
