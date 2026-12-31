#!/usr/bin/env node
/* The parts all three sites share, measured in a real browser on every page.

   GlassCase, LightKey and jayspudvilas.com are one family: each keeps its own colours, fonts and
   mark, and they share proportions. This check holds the shared proportions that had drifted
   before 1 January 2027 and were found only by measuring the three sites side by side:

     - the header is the same height on every page, and the same on all three sites
     - the page title starts at the header's left edge on phones and tablets (three kinds of
       GlassCase page had their own side margins: 20, 24 and 32px)
     - no page scrolls sideways at any width
     - no text is set under 12px (a tool page had labels at 8px)
     - the large and the compact button have one height and side padding on all three sites

   The footer has its own, closer check: scripts/check-footer.js.
   This file and scripts/design-spec.json are the same in all three repositories.

   Run:    node scripts/check-design.js
           node scripts/check-design.js --self-test   also prove the check catches known faults
   Needs:  Playwright with Chromium.
   A pass is a pass of these measures. It is not a judgement that a page looks good: a person judges that. */
const fs = require('fs'), path = require('path'), http = require('http');
const ROOT = path.resolve(__dirname, '..');
const SPEC = JSON.parse(fs.readFileSync(path.join(__dirname, 'design-spec.json'), 'utf8'));
const HOST = fs.readFileSync(path.join(ROOT, 'CNAME'), 'utf8').trim();
const SITE = SPEC.sites[HOST];
if (!SITE) { console.error(`scripts/design-spec.json has no entry for ${HOST}.`); process.exit(2); }
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.json': 'application/json' };

function fileFor(urlPath) {
  const p = decodeURIComponent(urlPath.split(/[?#]/)[0]);
  for (const c of [p, p + '.html', path.join(p, 'index.html')]) {
    const f = path.join(ROOT, c);
    if (f.startsWith(ROOT) && fs.existsSync(f) && fs.statSync(f).isFile()) return f;
  }
  return null;
}
function pages() {
  const list = new Set();
  for (const m of fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8').matchAll(/<loc>\s*([^<\s]+)\s*<\/loc>/g)) {
    const u = new URL(m[1]); if (!/\.(pdf|png|jpg|xml|json)$/.test(u.pathname)) list.add(u.pathname);
  }
  list.add('/404.html');
  return [...list];
}

/* Runs in the page */
function measure(minText) {
  const shown = e => { const r = e.getBoundingClientRect(); const c = getComputedStyle(e); return r.width > 0 && r.height > 0 && c.visibility !== 'hidden'; };
  const header = document.querySelector('header.site-header');
  const main = document.querySelector('main') || document.body;
  const brand = header && header.querySelector('.brand');
  const h1 = [...main.querySelectorAll('h1')].find(shown);
  const small = {};
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('svg, script, style, .visually-hidden, [hidden]')) continue;
    if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 1) || !shown(e)) continue;
    const size = parseFloat(getComputedStyle(e).fontSize);
    if (size < minText) { const k = e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className ? '.' + e.className.split(' ')[0] : '') + ' at ' + Math.round(size * 10) / 10 + 'px'; small[k] = (small[k] || 0) + 1; }
  }
  const btn = e => { const c = getComputedStyle(e); return `${Math.round(e.getBoundingClientRect().height)}px tall, ${c.paddingLeft} at the sides`; };
  const big = [...main.querySelectorAll('a.btn:is(.btn-primary, .btn-secondary):not(.btn-compact):not(.btn-small)')].filter(shown);
  return {
    header: header ? Math.round(header.getBoundingClientRect().height * 10) / 10 : null,
    brandLeft: brand ? Math.round(brand.getBoundingClientRect().left) : null,
    titleLeft: h1 ? Math.round(h1.getBoundingClientRect().left) : null,
    sideways: document.documentElement.scrollWidth - window.innerWidth,
    small: Object.entries(small).map(([k, n]) => `${k} (${n})`),
    buttons: [...new Set(big.map(btn))],
  };
}

function compare(m, width, where, p) {
  const out = [];
  const bare = (SITE.no_header || []).includes(p);
  if (!bare) {
    const want = width >= SPEC.header.wide_from ? SPEC.header.wide : SPEC.header.narrow;
    if (m.header !== want) out.push(`${where}: the header is ${m.header}px tall; on all three sites it is ${want}px at this width.`);
    if (width <= SPEC.title_lines_up_to && m.titleLeft !== null && m.brandLeft !== null && m.titleLeft !== m.brandLeft && !(SITE.title_inset || []).includes(p))
      out.push(`${where}: the page title starts ${m.titleLeft}px from the left and the header's mark ${m.brandLeft}px. On phones and tablets they share one edge.`);
  }
  if (m.sideways > 0) out.push(`${where}: the page scrolls sideways by ${m.sideways}px.`);
  const allowed = (SITE.small_text || {})[p];
  for (const s of m.small) if (!(allowed && parseFloat(s.split(' at ')[1]) >= allowed)) out.push(`${where}: text under ${SPEC.min_text_px}px: ${s}.`);
  for (const b of m.buttons) if (!SPEC.large_button.includes(b)) out.push(`${where}: a main button is ${b}; the shared sizes are ${SPEC.large_button.join(' or ')}.`);
  return out;
}

(async () => {
  let chromium;
  try { ({ chromium } = require('playwright')); } catch (e) {
    try { ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright'))); }
    catch (e2) { console.error('Playwright is not installed. Run: npm i -g playwright && npx playwright install chromium'); process.exit(2); }
  }
  const server = http.createServer((req, res) => {
    const f = fileFor(req.url);
    if (!f) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(f).toLowerCase()] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(res);
  });
  await new Promise(r => server.listen(0, r));
  const origin = `http://localhost:${server.address().port}`;
  const browser = await chromium.launch();
  const list = pages(); const problems = []; let looks = 0;
  const open = async width => {
    const ctx = await browser.newContext({ viewport: { width, height: 900 } });
    await ctx.addInitScript(([k]) => { try { localStorage.setItem(k, 'light'); } catch (e) { /* storage blocked */ } }, [SITE.theme_key]);
    return ctx;
  };
  const look = async (page, p) => { await page.goto(origin + p, { waitUntil: 'load' }); await page.evaluate(() => document.fonts && document.fonts.ready); return page.evaluate(measure, SPEC.min_text_px); };
  for (const width of SPEC.widths) {
    const ctx = await open(width); const page = await ctx.newPage();
    for (const p of list) { problems.push(...compare(await look(page, p), width, `${p} (${width}px)`, p)); looks++; }
    await ctx.close();
  }

  if (process.argv.includes('--self-test')) {
    /* Each fault is put into one page. The check must report it; if it does not, the check is broken. */
    const first = list.find(p => !(SITE.no_header || []).includes(p));
    const faults = [
      ['menu links on a taller line, which makes the header taller', 1280, '.site-nav a { line-height: 1.9 !important; }'],
      ['a page with its own side margin on a phone', 390, 'main h1 { margin-left: 12px !important; }'],
      ['a label set at 9px', 390, 'main p { font-size: 9px !important; }'],
      ['a page wider than the screen', 390, 'main { min-width: 460px !important; }'],
    ];
    let caught = 0;
    for (const [name, width, css] of faults) {
      const ctx = await open(width); const page = await ctx.newPage();
      await page.goto(origin + first, { waitUntil: 'load' }); await page.addStyleTag({ content: css });
      if (compare(await page.evaluate(measure, SPEC.min_text_px), width, 'self-test', first).length) caught++; else problems.push(`Self-test: the check did not notice ${name}.`);
      await ctx.close();
    }
    console.log(`Self-test: ${caught} of ${faults.length} planted faults were caught.`);
  }

  await browser.close(); server.close();
  if (problems.length) {
    const seen = new Set(); const uniq = problems.filter(x => !seen.has(x) && seen.add(x));
    console.error(uniq.slice(0, 40).map(x => ' - ' + x).join('\n'));
    if (uniq.length > 40) console.error(` … and ${uniq.length - 40} more.`);
    console.error(`\n${uniq.length} shared-design problem(s) on ${HOST}.`);
    process.exit(1);
  }
  console.log(`Shared design passed on ${HOST}: ${list.length} pages at ${SPEC.widths.join(', ')}px (${looks} looks). One header height, titles on the header's edge, no sideways scroll, no text under ${SPEC.min_text_px}px, one size of main button.`);
})();
