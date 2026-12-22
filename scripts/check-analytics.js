// Proves what Google Analytics is, and is not, told about an address.
//
// It loads the site in a real browser with the real Google script, stops every transmission to
// Google before it leaves, and reads what would have been sent. Made-up secrets stand in for the
// private things an address can hold. It fails if one appears in anything meant for Google, in a
// Referer header to another website, or in document.referrer on the next page.
//
//   node scripts/check-analytics.js                       this folder, served the way the live site serves it
//   node scripts/check-analytics.js https://example.org   the live site
//
// Covered: analytics accepted, declined, not decided and accepted later; a missing address followed
// by Home, a footer link, another website, Back, Forward and Reload; and a real page opened with
// something after ? or #, or from a private page on another website.
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {                  // installed for the whole computer
  ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright')));
}
const ROOT = path.join(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.json': 'application/json' };
const GOOGLE = /(^|\.)(google-analytics\.com|analytics\.google\.com|googletagmanager\.com|google\.com|google\.com\.au|doubleclick\.net)$/;

function serve() {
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
  const host = new URL(base).hostname, browser = await chromium.launch(), bad = [];
  let sent = 0;

  async function visit(name, consent, steps, expect) {
    const secret = 'madeup' + Math.random().toString(36).slice(2, 11);
    const has = x => { let y = String(x); for (let i = 0; i < 3; i++) { if (y.includes(secret)) return true; try { y = decodeURIComponent(y); } catch (e) { break; } } return y.includes(secret); };
    const ctx = await browser.newContext(), hits = [];
    // Everything for Google except its script file is stopped here. So is every other website
    await ctx.route(u => u.hostname !== host, async r => {
      const q = r.request(), u = new URL(q.url()), h = await q.allHeaders().catch(() => ({}));
      const google = GOOGLE.test(u.hostname), script = google && u.pathname.startsWith('/gtag/js');
      if (google && !script) hits.push({ url: q.url(), body: q.postData() || '', ref: h.referer || '' });
      if (has(q.url()) || has(h.referer || '') || has(q.postData() || '')) bad.push(`${name}: ${u.hostname} would have been sent the address`);
      if (script) return r.continue();
      return q.isNavigationRequest() ? r.fulfill({ status: 200, contentType: 'text/html', body: '<title>Another website</title>' }) : r.abort();
    });
    const page = await ctx.newPage();
    const refs = [];
    page.on('request', r => { if (new URL(r.url()).hostname === host) r.allHeaders().then(h => refs.push({ url: r.url(), ref: h.referer || '' })).catch(() => {}); });
    if (consent) {
      await page.goto(base + '/', { waitUntil: 'load' });
      await page.locator(consent === 'accept' ? '#cg-accept' : '#cg-decline').click();
      if (consent === 'accept') { for (let i = 0; i < 45 && !hits.length; i++) await page.waitForTimeout(200); }
    }
    const before = hits.length;
    // Google's script waits a few seconds before it sends, so wait for the transmission itself
    const settle = async (runs = consent === 'accept') => {
      const n = hits.length;
      if (!runs) return page.waitForTimeout(consent === 'accept' ? 1500 : 400);
      for (let i = 0; i < 45 && hits.length === n; i++) await page.waitForTimeout(200);
      await page.waitForTimeout(300);
    };
    await steps(page, secret, settle, has);
    const n = hits.length - before; sent += n;
    if (consent === 'accept' && expect !== 0 && !n) bad.push(`${name}: Google's script tried to send nothing, so nothing was proved`);
    if (consent !== 'accept' && expect !== 1 && hits.length) bad.push(`${name}: Google was contacted without consent (${hits.length})`);
    if (expect === 0 && n) bad.push(`${name}: analytics ran on the page-not-found page`);
    for (const r of refs) if (has(r.ref) && !has(r.url.split('?')[0]) && name.startsWith('missing')) bad.push(`${name}: ${r.url.replace(base, '').replace(secret, '...')} was sent the address in its Referer`);
    console.log(`${name}: ${n} transmission(s) stopped and read`);
    await ctx.close();
  }

  const miss = s => `${base}/no-such-page/${s}?reference=${s}#${s}`;
  const click = (page, sel) => Promise.all([page.waitForNavigation({ waitUntil: 'load' }), page.locator(sel).first().click()]);
  const reads = async (page, has, name) => { if (has(await page.evaluate(() => document.referrer))) bad.push(`${name}: the next page can read the address`); };
  const go = (name, fn) => async (page, s, settle, has) => { await page.goto(miss(s), { waitUntil: 'load' }); await settle(false); await fn(page, s, settle, has); };

  for (const c of ['accept', 'decline', '']) {
    const who = { accept: 'accepted', decline: 'declined', '': 'not decided' }[c];
    let name = `missing address, then Home, ${who}`;
    await visit(name, c, go(name, async (p, s, settle, has) => { await click(p, 'main a[href="/"], a[href="/"]'); await settle(); await reads(p, has, name); }));
    name = `missing address, then a footer link, ${who}`;
    await visit(name, c, go(name, async (p, s, settle, has) => { await click(p, 'footer a[href^="/"]:not([href="/"]):not([href$=".pdf"])'); await settle(); await reads(p, has, name); }));
  }
  let name = 'missing address, then another website, accepted';
  await visit(name, 'accept', go(name, async (p, s, settle) => {
    await p.evaluate(() => { const a = document.createElement('a'); a.href = 'https://example.org/'; a.id = 'away'; a.textContent = 'Away'; document.body.prepend(a); });
    await click(p, '#away'); await settle(false);
  }), 0);
  name = 'missing address, Home, Back, Forward, Reload, accepted';
  await visit(name, 'accept', go(name, async (p, s, settle, has) => {
    await click(p, 'main a[href="/"], a[href="/"]'); await settle();
    await p.goBack({ waitUntil: 'load' }); await settle(false); await p.goForward({ waitUntil: 'load' }); await settle(); await reads(p, has, name);
    await p.reload({ waitUntil: 'load' }); await settle(); await reads(p, has, name);
  }));
  name = 'missing address only, accepted';
  await visit(name, 'accept', go(name, async () => {}), 0);
  name = 'missing address, Home, then accepts there';
  await visit(name, '', go(name, async (p, s, settle) => { await click(p, 'main a[href="/"], a[href="/"]'); await p.locator('#cg-accept').click(); await settle(true); }), 1);
  name = 'real page with something private after ? and #, accepted';
  await visit(name, 'accept', async (p, s, settle) => {
    await p.goto(`${base}/?reference=${s}&q=${s}#${s}`, { waitUntil: 'load' }); await settle();
    await p.evaluate(x => { history.pushState(null, '', '/?later=' + x + '#' + x); history.replaceState(null, '', '/?again=' + x); }, s); await settle(false);
    await click(p, 'footer a[href^="/"]:not([href="/"]):not([href$=".pdf"])'); await settle();
  });
  name = 'from a private page on another website, accepted';
  await visit(name, 'accept', async (p, s, settle) => { await p.goto(base + '/', { waitUntil: 'load', referer: `https://mail.example.org/private/${s}?id=${s}` }); await settle(); });

  await browser.close(); if (server) server.close();
  const all = [...new Set(bad)];
  if (all.length) { console.log('\n' + all.join('\n')); console.log(`\n${all.length} problem(s).`); process.exit(1); }
  console.log(`\nAnalytics check passed on ${process.argv[2] || 'this folder'}: ${sent} transmission(s) to Google were stopped and read, and none held a private part of an address.`);
})();
