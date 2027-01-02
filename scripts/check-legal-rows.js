#!/usr/bin/env node
/*
  The legal page on a narrow screen, in a real browser. The same file runs on jayspudvilas.com,
  glasscase.org and lightkey.org.

  Usage:   node scripts/check-legal-rows.js               check the page
           node scripts/check-legal-rows.js --self-test   also break it twice on a copy and expect both to fail
  Needs:   Playwright with Chromium

  Written on 2 January 2027. On a phone the page listed its section headings twice, one list
  straight under the other: "On this page", then the sections themselves. Each section also stood
  175px tall with its number above its heading. And a link to a section the reader had closed by
  hand did nothing, because the address had not changed.

  What it checks, at 390px, 768px and 1280px:
  1. "On this page" shows only where it sits beside the summary (wider than 1000px). Below that it
     is out of the layout and out of what a screen reader reads.
  2. On a phone each section is one row: the number inside the row, left of the heading, the row as
     wide as the page and at least 44px tall (WCAG 2.5.5). A tap on the number opens the section.
  3. Nothing scrolls sideways.
  4. A link to something inside a closed section opens the section and brings the thing into view.
  5. A link opens its section, and opens it again after the reader closed it by hand.

  It does not judge how the page looks. A person does that, at phone and desktop widths.
*/
const http = require('http'), fs = require('fs'), path = require('path'), os = require('os');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  try { ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright'))); }
  catch (e2) { console.error('Playwright is not installed. Run: npm i -g playwright && npx playwright install chromium'); process.exit(2); }
}
const HERE = path.resolve(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.json': 'application/json' };

async function check(root) {
  const page_path = fs.existsSync(path.join(root, 'legal.html')) ? '/legal' : '/legal/';
  const fileFor = u => { const p = decodeURIComponent(u.split(/[?#]/)[0]); for (const c of [p, p + '.html', path.join(p, 'index.html')]) { const f = path.join(root, c); if (f.startsWith(root) && fs.existsSync(f) && fs.statSync(f).isFile()) return f; } return null; };
  const server = http.createServer((req, res) => { const f = fileFor(req.url); if (!f) { res.writeHead(404); return res.end(); } res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch();
  const problems = []; let n = 0;
  const ok = (what, good, got) => { n++; if (!good) problems.push(what + (got === undefined ? '' : ' (' + JSON.stringify(got).slice(0, 160) + ')')); };
  for (const w of [390, 768, 1280]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: 900 }, hasTouch: w < 500 });
    await ctx.route(u => !u.href.startsWith(base), r => r.abort());
    await ctx.addInitScript(() => { try { localStorage.setItem('analytics_consent', 'declined'); } catch (e) { /* the banner just shows */ } });
    const page = await ctx.newPage();
    await page.goto(base + page_path, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts && document.fonts.ready);
    await page.waitForTimeout(300);
    const at = w + 'px: ';
    const s = await page.evaluate(() => {
      const R = e => e.getBoundingClientRect(), toc = document.querySelector('.legal-toc');
      const rows = [...document.querySelectorAll('.legal-fold > summary')], nums = [...document.querySelectorAll('.legal-section-num')];
      return { toc: !!(toc && toc.getClientRects().length), sideways: document.documentElement.scrollWidth - innerWidth,
        tall: rows.map(r => Math.round(R(r).height)), wide: rows.map(r => Math.round(R(r).width)), card: Math.round(R(document.querySelector('.legal-card')).width),
        inside: nums.map((x, i) => R(x).top >= R(rows[i]).top - 1 && R(x).bottom <= R(rows[i]).bottom + 1 && R(x).right <= R(rows[i].querySelector('h2')).left + 1) };
    });
    ok(at + (w > 1000 ? '"On this page" is missing beside the summary' : '"On this page" is showing again above the sections it repeats'), s.toc === (w > 1000));
    ok(at + 'the page scrolls sideways', s.sideways <= 0, s.sideways);
    ok(at + 'a section row is under 44px tall', s.tall.every(h => h >= 44), s.tall);
    const open = i => page.evaluate(i => document.querySelectorAll('.legal-fold')[i].open, i);
    if (w <= 700) {
      ok(at + 'a section number is not inside its row, left of the heading', s.inside.every(Boolean), s.inside);
      ok(at + 'a section row is not as wide as the page', s.wide.every(x => x >= s.card - 1), s.wide);
      const mid = await page.evaluate(() => { const e = document.querySelector('.legal-section-num'); e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; });
      await page.mouse.click(mid.x, mid.y);
      ok(at + 'a tap on the section number does not open the section', await open(0));
      await page.evaluate(() => { document.querySelectorAll('.legal-fold')[0].open = false; });
    }
    await page.evaluate(() => { location.hash = '#complaints'; });
    await page.waitForTimeout(250);
    const deep = await page.evaluate(() => { const t = document.getElementById('complaints'); if (!t) return null; const r = t.getBoundingClientRect(); return { open: t.closest('details').open, seen: r.top >= -2 && r.top < innerHeight }; });
    ok(at + 'a link to "How to complain" does not open its section and bring it into view', deep && deep.open && deep.seen, deep);
    const href = await page.evaluate(() => document.querySelector('.legal-glance a[href^="#s"]').getAttribute('href'));
    const i = await page.evaluate(h => [...document.querySelectorAll('.legal-fold')].indexOf(document.querySelector(h).closest('details')), href);
    const link = `.legal-glance a[href="${href}"]`;
    await page.click(link); await page.waitForTimeout(200);
    ok(at + 'a link under "At a glance" does not open its section', await open(i));
    await page.evaluate(i => document.querySelectorAll('.legal-fold > summary')[i].click(), i);
    await page.evaluate(sel => document.querySelector(sel).scrollIntoView({ block: 'center' }), link);
    await page.click(link); await page.waitForTimeout(200);
    ok(at + 'the same link does not open its section again after the reader closed it', await open(i));
    await ctx.close();
  }
  await browser.close(); server.close();
  return { n, problems };
}

function copy(edit) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'legal-rows-'));
  fs.cpSync(HERE, tmp, { recursive: true, filter: s => !/(^|\/)(\.git|node_modules|print|downloads)(\/|$)/.test(path.relative(HERE, s)) && !/\.pdf$/.test(s) });
  edit(tmp); return tmp;
}
const rewrite = (root, files, from, to) => { let hit = false; for (const f of files) { const p = path.join(root, f); if (!fs.existsSync(p)) continue; const t = fs.readFileSync(p, 'utf8'); const u = t.replace(from, to); if (u !== t) { fs.writeFileSync(p, u); hit = true; } } if (!hit) throw new Error('the self-test could not make its change'); };

(async () => {
  const real = await check(HERE);
  if (real.problems.length) { console.log(`Legal rows: ${real.problems.length} problem(s).\n  ` + real.problems.join('\n  ')); process.exit(1); }
  let tail = '';
  if (process.argv.includes('--self-test')) {
    const cases = [
      ['the narrow-screen rules taken out', r => rewrite(r, ['legal.html', 'legal/index.html', 'css/style.css'], /\/\* legal-rows:start \*\/[\s\S]*?\/\* legal-rows:end \*\//, ''), '"On this page" is showing again'],
      ['the link that reopens a closed section taken out', r => rewrite(r, ['js/folds.js'], /if \(!a \|\| !a\.hash \|\| a\.hash !== location\.hash\) return;/, 'return;'), 'does not open its section again'],
    ];
    for (const [name, edit, want] of cases) {
      const tmp = copy(edit); const got = await check(tmp); fs.rmSync(tmp, { recursive: true, force: true });
      if (!got.problems.some(p => p.includes(want))) { console.log(`Legal rows self-test: with ${name}, the check did not fail for its reason. It said: ${got.problems.join(' | ') || 'nothing'}`); process.exit(1); }
    }
    tail = ` Broken on purpose twice on a copy, and each break was caught for its own reason.`;
  }
  console.log(`Legal rows passed: ${real.n} checks at 390px, 768px and 1280px. "On this page" shows only beside the summary, each section is one row on a phone, and a link reopens a section closed by hand.` + tail);
})().catch(e => { console.error(e); process.exit(2); });
