// Proves how long a saved analytics choice counts, in a real browser.
//
// An acceptance lasts 12 months from the day it was given. After that nothing loads, the cookies
// Google Analytics set are removed, and the banner asks again and says the earlier choice has expired.
// It never says how long ago that choice was made: an older save carries no day. A decline has no end.
// A page that never loads analytics does not ask at all, whatever is saved.
//
// Every date below is worked out from today, so the check does not go stale. The one case that
// depends on a fixed date, a save made before days were recorded, works out what to expect from
// the set-up date in js/consent-gate.js.
//
//   node scripts/check-consent-expiry.js
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright')));
}
const ROOT = path.join(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.json': 'application/json', '.txt': 'text/plain; charset=utf-8', '.xml': 'application/xml' };
const SETUP = (fs.readFileSync(path.join(ROOT, 'js/consent-gate.js'), 'utf8').match(/var SETUP = '(\d{4}-\d{2}-\d{2})'/) || [])[1];
const reg = JSON.parse(fs.readFileSync(path.join(ROOT, 'privacy-protected.json'), 'utf8'));

const day = d => d.toISOString().slice(0, 10);
const now = new Date();
const monthsAgo = n => { const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - n, Math.min(now.getUTCDate(), 28))); return day(d); };
const yearAgoToday = `${now.getUTCFullYear() - 1}-${day(now).slice(5)}`;
const tomorrow = day(new Date(now.getTime() + 2 * 86400000));
const setupEnded = day(now) >= `${Number(SETUP.slice(0, 4)) + 1}-${SETUP.slice(5)}`;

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
  if (!SETUP) { console.log('Could not read the set-up date from js/consent-gate.js.'); process.exit(1); }
  const [base, server] = await serve(), host = new URL(base).hostname, browser = await chromium.launch(), bad = [];
  let cases = 0;

  // saved: what is in the browser before the page opens (null for nothing). where: the address to open.
  // expect: { loads, banner, says, kept, cookie }
  async function check(name, saved, where, expect, then) {
    cases++;
    const ctx = await browser.newContext(); let google = 0;
    await ctx.route(u => u.hostname !== host, r => { if (/googletagmanager\.com$/.test(new URL(r.request().url()).hostname)) google++; return r.abort(); });
    await ctx.addCookies([{ name: '_ga', value: 'GA1.1.111.222', url: base }]);
    const page = await ctx.newPage();
    await page.goto(base + '/robots.txt').catch(() => {});                                   // a plain file, to reach this site's storage before any script runs
    await page.evaluate(v => { localStorage.clear(); if (v !== null) localStorage.setItem('analytics_consent', v); }, saved);
    await page.goto(base + where, { waitUntil: 'load' }); await page.waitForTimeout(500);
    if (then) { await then(page); await page.waitForTimeout(500); }
    const banner = await page.locator('#cg-banner').count() > 0;
    const text = banner ? await page.locator('#cg-banner p').innerText() : '';
    const added = await page.evaluate(() => !!document.querySelector('script[src*="googletagmanager"]'));
    const kept = await page.evaluate(() => localStorage.getItem('analytics_consent'));
    const cookie = await page.evaluate(() => /(^|;\s*)_ga=/.test(document.cookie));
    const loaded = added || google > 0;
    if (loaded !== expect.loads) bad.push(`${name}: Google Analytics ${loaded ? 'loaded' : 'did not load'}`);
    if (banner !== expect.banner) bad.push(`${name}: the banner ${banner ? 'showed' : 'did not show'}`);
    if (expect.says && !text.includes(expect.says)) bad.push(`${name}: the banner did not say "${expect.says}". It said: ${text.slice(0, 90)}`);
    if (expect.notSays && text.includes(expect.notSays)) bad.push(`${name}: the banner said "${expect.notSays}"`);
    if (expect.kept && !(expect.kept instanceof RegExp ? expect.kept.test(kept || '') : kept === expect.kept)) bad.push(`${name}: the saved choice is ${JSON.stringify(kept)}`);
    if ('cookie' in expect && cookie !== expect.cookie) bad.push(`${name}: the Google Analytics cookie ${cookie ? 'is still there' : 'was removed'}`);
    console.log(`${name}: ${loaded ? 'loaded' : 'nothing loaded'}, ${banner ? 'asked' : 'did not ask'}`);
    await ctx.close();
  }

  const YES = { loads: true, banner: false, cookie: true }, AGAIN = { loads: false, banner: true, says: 'Your previous analytics choice has expired. Analytics are off until you choose again.', notSays: 'ago', cookie: false };
  await check('nothing saved', null, '/', { loads: false, banner: true, notSays: 'has expired' });
  await check('declined', 'declined', '/', { loads: false, banner: false, kept: 'declined' });
  await check('accepted just now, on the banner', null, '/', { loads: true, banner: false, kept: new RegExp(`^accepted:${SETUP}:${day(now)}$`) }, p => p.locator('#cg-accept').click({ timeout: 3000 }).catch(() => {}));
  await check('accepted 11 months ago', `accepted:${SETUP}:${monthsAgo(11)}`, '/', YES);
  await check('accepted a year ago today', `accepted:${SETUP}:${yearAgoToday}`, '/', AGAIN);
  await check('accepted 13 months ago', `accepted:${SETUP}:${monthsAgo(13)}`, '/', AGAIN);
  await check('accepted 13 months ago, then accepted again', `accepted:${SETUP}:${monthsAgo(13)}`, '/', { loads: true, banner: false, kept: new RegExp(`^accepted:${SETUP}:${day(now)}$`) }, p => p.locator('#cg-accept').click({ timeout: 3000 }).catch(() => {}));
  await check('accepted 13 months ago, then declined', `accepted:${SETUP}:${monthsAgo(13)}`, '/', { loads: false, banner: false, kept: 'declined', cookie: false }, p => p.locator('#cg-decline').click({ timeout: 3000 }).catch(() => {}));
  await check('accepted on a day still to come', `accepted:${SETUP}:${tomorrow}`, '/', AGAIN);
  await check('accepted with something that is not a day', `accepted:${SETUP}:soon`, '/', AGAIN);
  await check('accepted for an earlier set-up', `accepted:2001-01-01:${day(now)}`, '/', { loads: false, banner: true, says: 'have changed', notSays: 'has expired' });
  await check('accepted before days were saved', `accepted:${SETUP}`, '/', setupEnded ? AGAIN : YES);
  await check('declined long ago stays declined', 'declined', '/', { loads: false, banner: false, kept: 'declined' });
  for (const rel of Object.keys(reg.pages)) {
    const where = rel === '404.html' ? '/no-such-page-' + Math.random().toString(36).slice(2, 8) : '/' + rel.replace(/index\.html$/, '');
    await check(`${rel}, accepted 11 months ago`, `accepted:${SETUP}:${monthsAgo(11)}`, where, { loads: false, banner: false });
    await check(`${rel}, accepted 13 months ago`, `accepted:${SETUP}:${monthsAgo(13)}`, where, { loads: false, banner: reg.banner !== 'only on request', cookie: false });
  }

  await browser.close(); server.close();
  if (bad.length) { console.log('\n' + bad.join('\n') + `\n\n${bad.length} problem(s).`); process.exit(1); }
  console.log(`\nConsent expiry passed: ${cases} cases. An acceptance counts for 12 months, a decline has no end, and pages that never load analytics stay silent.`);
})();
