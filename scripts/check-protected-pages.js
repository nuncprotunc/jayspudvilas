// Opens every protected page in a real browser and watches what leaves it.
//
//   node scripts/check-protected-pages.js
//
// The pages come from privacy-protected.json, not from any mark on the pages. Each one is opened three
// times: after accepting analytics on the home page, after declining, and with no choice made. Each time:
//   1. nothing may be requested from any other website (Google Analytics above all)
//   2. no Google script may be added to the page
//   3. following a link to another website must send no Referer header
//   4. the next page on this site must not be able to read the address it came from
//   5. where privacy-protected.json sets "banner": "only on request", a first visit must show no analytics
//      banner, and Cookie Settings must still bring it up
// Every request to another website is stopped here before it leaves, so the check needs no network.
// It also opens one ordinary page with analytics accepted and expects Google to be asked for there.
// That shows the watching works: a check that sees nothing anywhere would prove nothing.
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright')));
}
const ROOT = path.join(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.json': 'application/json', '.webp': 'image/webp', '.ico': 'image/x-icon' };
const reg = JSON.parse(fs.readFileSync(path.join(ROOT, 'privacy-protected.json'), 'utf8'));
const pages = Object.keys(reg.pages);
const address = rel => rel === '404.html' ? '/no-such-page-for-this-check/' : '/' + rel.replace(/index\.html$/, '');

function serve() {
  const s = http.createServer((q, r) => {
    const p = path.normalize(decodeURIComponent(q.url.split('?')[0])).replace(/^([.][.][/\\])+/, '');
    const f = [p, p + 'index.html', p + '/index.html', p + '.html'].map(x => path.join(ROOT, x)).find(x => x.startsWith(ROOT) && fs.existsSync(x) && fs.statSync(x).isFile());
    const file = f || path.join(ROOT, '404.html');
    r.writeHead(f ? 200 : 404, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' });
    r.end(fs.readFileSync(file));
  });
  return new Promise(ok => s.listen(0, '127.0.0.1', () => ok([`http://127.0.0.1:${s.address().port}`, s])));
}

(async () => {
  if (!pages.length) { console.log('privacy-protected.json lists no page.'); process.exit(1); }
  const [base, server] = await serve(), host = new URL(base).hostname, browser = await chromium.launch(), bad = [];
  let opened = 0;

  async function open(rel, consent) {
    const ctx = await browser.newContext(), away = [];
    await ctx.route(u => u.hostname !== host, async r => {
      const q = r.request(), h = await q.allHeaders().catch(() => ({}));
      away.push({ host: new URL(q.url()).hostname, ref: h.referer || '', nav: q.isNavigationRequest() });
      return q.isNavigationRequest() ? r.fulfill({ status: 200, contentType: 'text/html', body: '<title>Another website</title>' }) : r.abort();
    });
    const page = await ctx.newPage();
    if (consent) {
      await page.goto(base + '/', { waitUntil: 'load' });
      const button = page.locator(consent === 'accepted' ? '#cg-accept' : '#cg-decline');
      if (await button.count()) await button.click(); else bad.push(`the home page shows no analytics banner, so "${consent}" could not be set`);
      await page.waitForTimeout(300);
    }
    return { ctx, page, away };
  }

  for (const rel of pages) {
    for (const consent of ['accepted', 'declined', '']) {
      const name = `${rel}, analytics ${consent || 'not decided'}`;
      const { ctx, page, away } = await open(rel, consent);
      const before = away.length;                                   // the home page may ask Google once analytics is accepted
      await page.goto(base + address(rel), { waitUntil: 'load' });
      await page.waitForTimeout(1200);
      for (const a of away.slice(before)) bad.push(`${name}: the page asked ${a.host} for something`);
      if (await page.evaluate(() => !!document.querySelector('script[src*="googletagmanager"], script[src*="google-analytics"]'))) bad.push(`${name}: a Google script was added to the page`);
      if (reg.banner === 'only on request' && !consent) {
        if (await page.locator('#cg-banner').count()) bad.push(`${name}: the page opened with the analytics banner, but privacy-protected.json says protected pages ask only on request`);
        await page.evaluate(() => window.resetAnalyticsConsent && window.resetAnalyticsConsent()); await page.waitForTimeout(400);
        if (!await page.locator('#cg-banner').count()) bad.push(`${name}: Cookie Settings did not bring up the analytics banner`);
        if (await page.evaluate(() => !!document.querySelector('script[src*="googletagmanager"]'))) bad.push(`${name}: a Google script was added after Cookie Settings was used`);
        else { await page.locator('#cg-accept').click().catch(() => {}); await page.waitForTimeout(600);
          if (await page.evaluate(() => !!document.querySelector('script[src*="googletagmanager"]'))) bad.push(`${name}: accepting analytics on a protected page loaded Google there`); }
      }
      // a link to another website: no Referer header may go with it
      const n = away.length;
      await page.evaluate(() => { const a = document.createElement('a'); a.href = 'https://example.org/next'; a.id = 'lk-away'; a.textContent = 'Away'; document.body.prepend(a); });
      await Promise.all([page.waitForNavigation({ waitUntil: 'load' }), page.locator('#lk-away').click()]);
      const nav = away.slice(n).find(a => a.nav);
      if (!nav) bad.push(`${name}: the link to another website was not followed, so the referrer was not tested`);
      else if (nav.ref) bad.push(`${name}: following a link told the other website where the reader came from (${nav.ref.replace(base, '')})`);
      // the next page on this site: it must not be able to read where the reader came from
      await page.goto(base + address(rel), { waitUntil: 'load' });
      await page.evaluate(() => { const a = document.createElement('a'); a.href = '/'; a.id = 'lk-home'; a.textContent = 'Home'; document.body.prepend(a); });
      await Promise.all([page.waitForNavigation({ waitUntil: 'load' }), page.locator('#lk-home').click()]);
      const seen = await page.evaluate(() => document.referrer);
      if (seen) bad.push(`${name}: the next page could read the address it came from (${seen.replace(base, '')})`);
      opened++; await ctx.close();
    }
  }
  // The control: on an ordinary page, with analytics accepted, Google must be asked for. Otherwise the watching is broken.
  {
    const { ctx, page, away } = await open('', 'accepted');
    await page.goto(base + '/', { waitUntil: 'load' }); await page.waitForTimeout(1500);
    if (!away.some(a => /googletagmanager\.com$/.test(a.host))) bad.push('control: with analytics accepted, the home page did not ask for Google Analytics, so this check cannot tell whether it would see it on a protected page');
    await ctx.close();
  }
  await browser.close(); server.close();
  const all = [...new Set(bad)];
  if (all.length) { console.log(all.join('\n')); console.log(`\n${all.length} problem(s) on protected pages.`); process.exit(1); }
  console.log(`Protected pages passed: ${pages.length} page(s), each opened ${opened / pages.length} ways (accepted, declined, not decided). None asked another website for anything, none sent a referrer, and the control page did ask for Google Analytics.`);
})().catch(e => { console.error(e); process.exit(1); });
