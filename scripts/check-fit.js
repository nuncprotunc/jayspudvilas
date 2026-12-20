#!/usr/bin/env node
/*
  Checks how the text sits on every page: nothing runs off the side, nothing is cut off,
  phone numbers stay whole and are written one way, and
  short paragraphs and headings do not strand a word or two on a last line
  (WORKFLOW.md, "Every content change is a design change").

  Usage:   node scripts/check-fit.js            every page in sitemap.xml plus 404.html
           node scripts/check-fit.js privacy     only pages whose address contains "privacy"
  Needs:   Playwright with Chromium (npm i -g playwright && npx playwright install chromium)

  It serves this folder on a free local port and opens each page at 320, 390, 768, 1024,
  1280 and 1920px, with every fold open. On pathway pages it also chooses each state and
  territory in turn, at 390 and 1280px. It reports:
    - a page wider than the window (sideways scrolling);
    - text cut off by its box;
    - a phone number split across two lines, or one number written two ways on the site;
    - a line that starts with a comma or full stop, or a no-wrap run (a phone number, a dated
      phrase) with its punctuation left outside it, where that can happen at some width;
    - a heading, or a block of text of three lines or fewer, whose last line is a stranded
      word or two (at 768px and wider).
  To leave an element out on purpose, give it data-fit-ignore.

  Line length is not a failure. Running text fills its section, table or box on this site
  (WORKFLOW.md, "Tables, lists and grids"; decided 7 December 2026), and Relaxed reading is the
  mode that keeps every line to 80 characters. To see where lines pass about 110 characters,
  add --long: node scripts/check-fit.js --long

  It finds candidates. It cannot tell whether a section looks composed: a person still looks.
*/
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  try { ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright'))); }
  catch (e2) { console.error('Playwright is not installed. Run: npm i -g playwright && npx playwright install chromium'); process.exit(2); }
}
const ROOT = path.resolve(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.json': 'application/json', '.xml': 'application/xml', '.ico': 'image/x-icon', '.pdf': 'application/pdf' };
function fileFor(u) { const p = decodeURIComponent(u.split(/[?#]/)[0]); for (const c of [p, p + '.html', path.join(p, 'index.html')]) { const f = path.join(ROOT, c); if (f.startsWith(ROOT) && fs.existsSync(f) && fs.statSync(f).isFile()) return f; } return null; }
const LONG = process.argv.includes('--long');   // also list running text whose lines pass about 110 characters
const only = process.argv.slice(2).find(a => !a.startsWith('--')) || '';
const site = (fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8').match(/<loc>https?:\/\/[^/]+/) || [''])[0].replace('<loc>', '');
const PAGES = [...fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8').matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1].replace(site, '') || '/').concat(['/404.html']).filter(p => (!/\.[a-z0-9]{2,5}$/i.test(p) || /\.html$/.test(p)) && p.includes(only));
const WIDTHS = [320, 390, 768, 1024, 1280, 1920];

function measure(opts) {
  const out = [];
  const say = (kind, el, extra) => { const t = (el.textContent || '').replace(/\s+/g, ' ').trim(); out.push({ kind, text: t.length > 70 ? t.slice(0, 67) + '…' : t, extra: extra || '' }); };
  const shown = el => { if (el.closest('[data-fit-ignore], .visually-hidden, [hidden], [aria-hidden="true"]')) return false; const r = el.getClientRects(); return r.length && r[0].width > 0; };
  if (document.documentElement.scrollWidth > window.innerWidth + 1) {
    const wide = [...document.querySelectorAll('body *')].filter(e => shown(e) && e.getBoundingClientRect().right > window.innerWidth + 1 && getComputedStyle(e).position !== 'fixed').slice(0, 1)[0];
    out.push({ kind: 'page is wider than the window', text: wide ? (wide.className || wide.tagName).toString().slice(0, 60) : '', extra: document.documentElement.scrollWidth + 'px' });
  }
  for (const a of document.querySelectorAll('a[href^="tel:"]')) {
    if (!shown(a)) continue;
    const tops = new Set([...a.getClientRects()].map(r => Math.round(r.top)));
    if (tops.size > 1) say('phone number split across lines', a);
  }
  // A line must not start with a comma, a full stop or another closing mark. The site lets a long
  // word break anywhere (overflow-wrap), so when a no-wrap run (a phone number, a dated phrase) ends
  // a line, the mark after it drops to the next line. The mark has to sit inside the no-wrap run
  // (class lk-nb on LightKey, nb on the other two sites): <span class="lk-nb"><a href="tel:…">…</a>.</span>
  for (const el of document.querySelectorAll('main *, footer *')) {
    const n = el.nextSibling;
    if (!n || n.nodeType !== 3 || !/^[,.;:!?)]/.test(n.data) || !shown(el) || !getComputedStyle(el).display.startsWith('inline')) continue;
    const loose = getComputedStyle(el).whiteSpace === 'nowrap' && getComputedStyle(el.parentElement).whiteSpace !== 'nowrap';
    const a = [...el.getClientRects()].filter(q => q.width > 0).pop(); if (!a) continue;
    const r = document.createRange(); r.setStart(n, 0); r.setEnd(n, 1);
    const q = r.getClientRects()[0];
    const after = 'after "' + el.textContent.trim().slice(-24) + '"';
    if (q && q.top > a.top + a.height * 0.6) say('a line starts with punctuation', el.parentElement, after);
    else if (loose) say('punctuation can drop to the next line: put it inside the no-wrap run', el.parentElement, after);
  }
  const lines = el => {
    const r = document.createRange(); r.selectNodeContents(el);
    const rows = [];
    for (const q of r.getClientRects()) { if (q.width < 1) continue; const row = rows.find(x => Math.abs(x.top - q.top) < q.height * 0.6); if (row) { row.left = Math.min(row.left, q.left); row.right = Math.max(row.right, q.right); } else rows.push({ top: q.top, left: q.left, right: q.right }); }
    return rows.sort((a, b) => a.top - b.top).map(x => x.right - x.left);
  };
  const blocky = new Set(['block', 'flex', 'grid', 'list-item', 'table', 'flow-root', 'inline-flex', 'inline-grid', 'inline-block']);
  for (const el of document.querySelectorAll('main p, main li, main dd, main h1, main h2, main h3, main h4, main figcaption, main summary, footer p')) {
    if (!shown(el)) continue;
    if ([...el.children].some(c => blocky.has(getComputedStyle(c).display) && c.getClientRects().length)) continue;
    // only the words shown now: innerText leaves out hidden variants; screen-reader-only words are taken off too
    const sr = [...el.querySelectorAll('.visually-hidden')].reduce((n, x) => n + x.textContent.length, 0);
    const text = (el.innerText || '').replace(/\s+/g, ' ').trim(); if (text.length - sr < 12) continue;
    const cs = getComputedStyle(el);
    if ((cs.overflowX !== 'visible' && el.scrollWidth > el.clientWidth + 1) || (cs.overflowY !== 'visible' && el.scrollHeight > el.clientHeight + 2)) say('text cut off by its box', el);
    const w = lines(el); if (w.length < 2) continue;
    const max = Math.max(...w), last = w[w.length - 1], sum = w.reduce((a, b) => a + b, 0);
    const heading = /^H[1-4]$/.test(el.tagName);
    // A short last line is ordinary in running text that fills its column. It is a fault in a heading, and in a
    // short block held to a narrow measure while there is room beside it: two lines "in the middle of nowhere".
    const room = el.parentElement ? el.parentElement.clientWidth - parseFloat(getComputedStyle(el.parentElement).paddingLeft) - parseFloat(getComputedStyle(el.parentElement).paddingRight) : 0;
    // "held to a narrow measure": the block has a max-width that is doing the holding, and its column is much wider
    const own = el.getBoundingClientRect().width, cap = parseFloat(cs.maxWidth);
    // A whole column held to one reading width (an article page) is a column, not a squeeze: compare with the widest block beside it
    const beside = Math.max(0, ...[...el.parentElement.children].filter(c => c !== el).map(c => c.getBoundingClientRect().width));
    const squeezed = cap > 0 && own >= cap - 2 && own < 0.72 * room && own < 0.72 * beside;
    if (opts.strand && last < Math.min(0.28 * max, 190) && (heading || (w.length <= 3 && squeezed))) say('last line is a stranded word or two', el, Math.round(last) + 'px of ' + Math.round(max) + 'px');
    // A boxed notice or callout fills its column on purpose (scripts/check-widths.js asks for that), so its lines are not measured here
    let boxed = false;
    for (let b = el, i = 0; b && i < 4 && !/^(MAIN|SECTION|BODY)$/.test(b.tagName); b = b.parentElement, i++) {
      const s = getComputedStyle(b);
      if (s.backgroundColor !== 'rgba(0, 0, 0, 0)' || parseFloat(s.borderLeftWidth) >= 1 || parseFloat(s.borderTopWidth) >= 1) { boxed = true; break; }
    }
    if (opts.long && !heading && !boxed && w.length >= 2 && (text.length - sr) * max / sum > 112) say('lines too long to read comfortably', el, 'about ' + Math.round((text.length - sr) * max / sum) + ' characters a line');
  }
  return out;
}

(async () => {
  const server = http.createServer((req, res) => { const f = fileFor(req.url); if (!f) { res.writeHead(404); return res.end(); } res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch();
  const found = new Map(); const tel = {}; let views = 0;
  const add = (pg, w, where, items) => { for (const it of items) { const k = pg + '|' + it.kind + '|' + it.text; if (!found.has(k)) found.set(k, { pg, kind: it.kind, text: it.text, extra: it.extra, at: [] }); found.get(k).at.push(w + 'px' + (where ? ' ' + where : '')); } };
  for (const pg of PAGES) {
    for (const width of WIDTHS) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: 'reduce' });
      await ctx.addInitScript(() => { try { localStorage.setItem('analytics_consent', 'declined'); } catch (e) {} });
      const page = await ctx.newPage();
      await page.goto(base + pg); await page.waitForLoadState('networkidle');
      await page.evaluate(() => { document.querySelectorAll('details').forEach(d => d.open = true); return document.fonts.ready; });
      await page.waitForTimeout(120);
      const opts = { strand: width >= 768, long: LONG && width >= 1024 };
      add(pg, width, '', await page.evaluate(measure, opts)); views++;
      if (width === 1280) for (const [href, text] of await page.evaluate(() => [...document.querySelectorAll('a[href^="tel:"]')].map(a => [a.getAttribute('href'), a.textContent.replace(/\s+/g, ' ').trim()]))) { (tel[href] = tel[href] || {}); (tel[href][text] = tel[href][text] || new Set()).add(pg); }
      if (width === 390 || width === 1280) {
        const places = await page.evaluate(() => [...document.querySelectorAll('input[name="jx"], input[name="st"]')].map(i => i.id));
        const steps = await page.evaluate(() => { const r = document.getElementById('pv-v-steps'); if (r) { r.checked = true; r.dispatchEvent(new Event('change', { bubbles: true })); return true; } return false; });
        for (const id of places.slice(1)) {
          await page.evaluate(id => { const i = document.getElementById(id); i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true })); }, id);
          add(pg, width, '(' + id.replace(/^(jx|st)-/, '').toUpperCase() + ')', await page.evaluate(measure, opts)); views++;
        }
        if (steps && !places.length) { add(pg, width, '(steps)', await page.evaluate(measure, opts)); views++; }
      }
      await ctx.close();
    }
  }
  await browser.close(); server.close();
  const problems = [];
  for (const [href, all] of Object.entries(tel)) { const forms = Object.fromEntries(Object.entries(all).filter(([t]) => !/[A-Za-z]/.test(t)));   // a phoneword (1300 CYBER1) beside its digits is fine
    if (Object.keys(forms).length > 1) problems.push(`one phone number written ${Object.keys(forms).length} ways: ` + Object.entries(forms).map(([t, s]) => `"${t}" (${[...s][0]})`).join(', ')); }
  for (const f of found.values()) problems.push(`${f.pg}: ${f.kind}: "${f.text}"${f.extra ? ' [' + f.extra + ']' : ''} at ${[...new Set(f.at)].slice(0, 5).join(', ')}${f.at.length > 5 ? ' …' : ''}`);
  if (problems.length) { console.error(`Text fit: ${problems.length} to look at.\n` + problems.map(p => '  ' + p).join('\n')); process.exit(1); }
  console.log(`Text fit passed: ${PAGES.length} pages, ${views} views (six widths, every fold open, every state and territory on the pathway pages). Nothing runs off the page, is cut off, splits a phone number or strands a last line.`);
})();
