#!/usr/bin/env node
/*
  Checks that the footer is the same on every page of this site, and that it follows the
  footer design GlassCase, LightKey and jayspudvilas.com share (scripts/footer-spec.json and
  the footer-family block at the end of css/style.css, both the same in all three repositories).

  Usage:   node scripts/check-footer.js               every page
           node scripts/check-footer.js --self-test   also prove the check catches known faults
           node scripts/check-footer.js --measure     print this site's measured sizes (to set the spec)
  Needs:   Playwright with Chromium.

  Why it exists: on 1 January 2027 LightKey's footer was found to change shape from page to page.
  The link for the current page was bold, the bold text was a few pixels wider, and on some pages
  the link columns dropped under "Get in touch". GlassCase also had seven hand-written footers.

  What it checks, on every page in sitemap.xml plus 404.html, in the light and the dark theme,
  at 1280, 820 and 390 pixels wide:
    1. the page has one footer, built by js/components.js, with the parts in the agreed order;
    2. every part sits in the same place on every page (measured positions, to the pixel);
    3. sizes, weights and spacing match the shared spec;
    4. the last two lines read exactly as the spec says for this site;
    5. a page's own notice, if it has one, sits directly above the footer and lines up with it;
    6. nothing in the footer makes the page scroll sideways.
  It also checks, without a browser, that the footer-family block is the agreed one and that no
  page has a footer written by hand.
*/
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const ROOT = path.resolve(__dirname, '..');
const HOST = fs.readFileSync(path.join(ROOT, 'CNAME'), 'utf8').trim();
const SPEC = JSON.parse(fs.readFileSync(path.join(__dirname, 'footer-spec.json'), 'utf8'));
const SITE = SPEC.sites[HOST];
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.json': 'application/json', '.xml': 'application/xml', '.ico': 'image/x-icon' };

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
    const u = new URL(m[1]);
    if (!/\.(pdf|png|jpe?g|csv|zip)$/i.test(u.pathname)) list.add(u.pathname);
  }
  list.add('/404.html');
  return [...list].filter(p => !(SITE.noFooter || {})[p]);
}

/* ---- without a browser ---------------------------------------------------------------- */
function staticProblems() {
  const out = [];
  const css = fs.readFileSync(path.join(ROOT, 'css/style.css'), 'utf8');
  const a = css.indexOf('/* footer-family:start'), b = css.indexOf('/* footer-family:end */');
  if (a < 0 || b < 0) out.push('css/style.css: the footer-family block is missing.');
  else {
    const sum = crypto.createHash('sha256').update(css.slice(a, b + '/* footer-family:end */'.length)).digest('hex');
    if (sum !== SPEC.block_sha256) out.push('css/style.css: the footer-family block is not the agreed one. Change it in all three repositories together, then set block_sha256 in scripts/footer-spec.json to ' + sum + '.');
    if (css.slice(b).replace('/* footer-family:end */', '').trim()) out.push('css/style.css: the footer-family block must be the last thing in the file, so nothing after it can override it.');
  }
  const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap(e => {
    if (e.name.startsWith('.') || e.name === 'node_modules' || e.name.startsWith('_')) return [];
    const f = path.join(dir, e.name);
    return e.isDirectory() ? walk(f) : (e.name.endsWith('.html') ? [f] : []);
  });
  for (const f of walk(ROOT)) {
    const rel = path.relative(ROOT, f);
    if ((SITE.notPages || []).some(x => rel === x || rel.startsWith(x))) continue;
    const html = fs.readFileSync(f, 'utf8').replace(/<!--[\s\S]*?-->/g, '');   // a comment may name a footer
    const handWritten = [...html.matchAll(/<footer\b[^>]*>/g)].filter(m => !/class="page-notice"/.test(m[0]));
    if (handWritten.length) out.push(`${rel}: a footer is written into the page (${handWritten[0][0]}). The footer comes from js/components.js; the page has only <div id="${SITE.mount}"></div>.`);
    const mounts = (html.match(new RegExp(`id="${SITE.mount}"`, 'g')) || []).length;
    const exempt = Object.keys(SITE.noFooter || {}).some(p => fileFor(p) === f);
    if (mounts !== 1 && !exempt) out.push(`${rel}: ${mounts} places for the footer (id="${SITE.mount}"); there must be one.`);
    const notice = html.match(/<footer class="page-notice"[^>]*>[\s\S]*?<\/footer>\s*<div id="([^"]*)"/);
    if (/class="page-notice"/.test(html) && !(notice && notice[1] === SITE.mount)) out.push(`${rel}: the page's notice must sit directly before <div id="${SITE.mount}"></div>.`);
  }
  return out;
}

/* ---- in the page ---------------------------------------------------------------------- */
function measure(partNames) {
  const q = (s, r) => (r || document).querySelector(s);
  const foot = document.querySelectorAll('footer.site-footer');
  if (foot.length !== 1) return { fatal: `${foot.length} footers with class site-footer (there must be one)` };
  const f = foot[0]; const base = f.getBoundingClientRect();
  const box = el => { const r = el.getBoundingClientRect(); return [Math.round(r.left - base.left), Math.round(r.top - base.top), Math.round(r.width), Math.round(r.height)].join(','); };
  const type = el => { const c = getComputedStyle(el); return `${c.fontSize} ${c.fontWeight} ${c.lineHeight}`; };
  const cls = [...f.querySelectorAll('[class]')].map(e => (e.getAttribute('class') || '').split(' ')[0]);
  const parts = partNames.filter(n => cls.includes(n));
  const order = cls.filter((c, i) => partNames.includes(c) && cls.indexOf(c) === i);
  const top = q('.site-footer__top', f), cols = [...f.querySelectorAll('.site-footer__col')], inner = q('.site-footer__inner', f), fam = q('.family', f), bottom = q('.site-footer__bottom', f);
  if (!top || !inner || !fam || !bottom || cols.length !== 3) return { fatal: 'the footer is missing a part (top, inner, three columns, the three sites row or the last lines)' };
  const layout = { footerWidth: Math.round(base.width), brand: box(top.firstElementChild), columns: cols.map(box).join(' | '),
    links: cols.map(c => [...c.querySelectorAll('a')].map(a => box(a)).join(';')).join(' | '),
    family: box(fam), familyLinks: [...fam.children].map(box).join(' | '), bottom: box(bottom), height: Math.round(base.height) };
  const ci = getComputedStyle(inner), ct = getComputedStyle(top), cc = getComputedStyle(q('.site-footer__cols', f)), cf = getComputedStyle(fam), cb = getComputedStyle(bottom);
  const current = q('.site-footer__col a[aria-current]', f), plain = q('.site-footer__col a:not([aria-current])', f);
  const styles = {
    title_size: getComputedStyle(q('.site-footer__title', f)).fontSize + ' ' + getComputedStyle(q('.site-footer__title', f)).lineHeight,
    email: type(q('.site-footer__email', f)), tagline: type(q('.site-footer__tagline', f)), statement_link: type(q('.site-footer__wcag a:not(.site-footer__wcag-badge)', f)),
    column_heading: type(q('.site-footer__col h2', f)) + ' pad ' + getComputedStyle(q('.site-footer__col h2', f)).paddingBottom + ' margin ' + getComputedStyle(q('.site-footer__col h2', f)).marginBottom,
    link: type(plain), family_label: type(q('.family__label', f)), family_link: type(q('.family a:not(.site-footer__totop)', f)), back_to_top: type(q('.site-footer__totop', f)),
    copyright: type(q('.site-footer__copyright', f)), legal: type(q('.site-footer__legal', f)),
    inner_padding: `${ci.paddingTop} ${ci.paddingBottom} ${ci.paddingLeft}`, inner_max: ci.maxWidth, top_gap: ct.gap, columns_gap: cc.gap,
    family_spacing: `${cf.marginTop} ${cf.paddingTop} ${cf.gap}`, bottom_margin: cb.marginTop, stripe: getComputedStyle(q('.stripe', f)).height,
    /* where the left side's lines start, counted from the top of the footer: the same on all three sites */
    brand_offsets: ['.site-footer__title', '.site-footer__email', '.site-footer__tagline', '.site-footer__wcag'].map(sel => Math.round(q(sel, f).getBoundingClientRect().top - base.top)).join(' ') + ' to ' + Math.round(top.firstElementChild.getBoundingClientRect().bottom - base.top),
    /* the square the mark takes in the layout (not the size it is drawn at), or "hidden" on phones */
    mark_slot: (m => !m || getComputedStyle(m).display === 'none' ? 'hidden' : `${m.offsetWidth === undefined ? m.clientWidth : m.offsetWidth}x${m.offsetHeight === undefined ? m.clientHeight : m.offsetHeight}`)(q('.site-footer__top .mark', f)),
    title_spacing: getComputedStyle(q('.site-footer__title', f)).marginTop + ' ' + getComputedStyle(q('.site-footer__title', f)).letterSpacing,
    /* a column's widest: a measured width between the phone layout and 1280px, so one long link name cannot squeeze the others */
    column_max: getComputedStyle(cols[0]).maxWidth,
    family_logo: (i => i ? `${Math.round(i.getBoundingClientRect().width)}x${Math.round(i.getBoundingClientRect().height)}` : 'none')(q('.family img, .family svg', f)) };
  const text = el => el.innerText.replace(/\s+/g, ' ').trim();
  const notice = q('.page-notice'); let noticeInfo = null;
  if (notice) {
    const ni = q('.page-notice__inner', notice).getBoundingClientRect(), ti = top.getBoundingClientRect();
    noticeInfo = { beforeFooter: notice.nextElementSibling === f, left: Math.round(ni.left - ti.left), right: Math.round(ni.right - ti.right), gap: Math.round(base.top - notice.getBoundingClientRect().bottom), size: getComputedStyle(q('.page-notice__inner', notice)).fontSize };
  }
  return { layout, styles, order: order.join('>'), parts: parts.length,
    titleWeight: getComputedStyle(q('.site-footer__title', f)).fontWeight, currentWeight: current ? getComputedStyle(current).fontWeight : null, plainWeight: getComputedStyle(plain).fontWeight,
    copyright: text(q('.site-footer__copyright', f)), legal: text(q('.site-footer__legal', f)), badge: !!q('.site-footer__wcag-badge', f), comments: !!document.querySelector('script[src*="giscus.app"], .comments-note'),
    backToTop: !!document.querySelector(q('.site-footer__totop', f).getAttribute('href')), overflow: document.documentElement.scrollWidth > window.innerWidth, notice: noticeInfo };
}

function compare(m, ref, width, where) {
  const out = [];
  if (m.fatal) return [`${where}: ${m.fatal}.`];
  if (m.order !== SPEC.parts.join('>') && m.order !== SPEC.parts.filter(p => p !== 'site-footer__wcag-badge').join('>')) out.push(`${where}: the footer's parts are out of order or one is missing (found ${m.order}).`);
  if (m.badge === m.comments) out.push(`${where}: the conformance logo is ${m.badge ? 'shown on a page with a comments box' : 'missing'}.`);
  for (const k of Object.keys(ref.layout)) if (m.layout[k] !== ref.layout[k]) out.push(`${where}: ${k} sits at ${m.layout[k]} here and at ${ref.layout[k]} on ${ref.page}. The footer must not change shape between pages.`);
  const want = SPEC.styles[String(width)] || {};
  if (!SPEC.styles[String(width)]) out.push(`scripts/footer-spec.json has no sizes for ${width}px. Run with --measure and record them.`);
  for (const k of Object.keys(want)) if (m.styles[k] !== want[k]) out.push(`${where}: ${k} is "${m.styles[k]}"; the shared footer design says "${want[k]}".`);
  if (m.titleWeight !== SITE.title_weight) out.push(`${where}: the footer title's weight is ${m.titleWeight}; this site's heading weight is ${SITE.title_weight}.`);
  if (m.currentWeight && m.currentWeight !== m.plainWeight) out.push(`${where}: the link for the current page has its own weight (${m.currentWeight}). It must match the other links, or its width changes the layout.`);
  if (m.copyright !== SITE.copyright) out.push(`${where}: the copyright line reads "${m.copyright}"; the spec says "${SITE.copyright}".`);
  if (m.legal !== SITE.legal) out.push(`${where}: the legal line reads "${m.legal}"; the spec says "${SITE.legal}".`);
  if (!m.backToTop) out.push(`${where}: "Back to top" points at something that is not on the page.`);
  if (m.overflow) out.push(`${where}: the page scrolls sideways.`);
  if (m.notice) {
    if (!m.notice.beforeFooter) out.push(`${where}: the page's notice is not directly above the footer.`);
    if (m.notice.left !== 0 || m.notice.right !== 0) out.push(`${where}: the page's notice does not line up with the footer (left ${m.notice.left}px, right ${m.notice.right}px).`);
    if (m.notice.gap !== SPEC.notice.gap_px) out.push(`${where}: the gap between the page's notice and the footer is ${m.notice.gap}px, not ${SPEC.notice.gap_px}px.`);
    if (m.notice.size !== SPEC.notice.font_size) out.push(`${where}: the page's notice is set at ${m.notice.size}, not ${SPEC.notice.font_size}.`);
  }
  return out;
}

(async () => {
  const problems = staticProblems();
  let chromium;
  try { ({ chromium } = require('playwright')); } catch (e) {
    // Installed with "npm install -g", Node does not look in the global folder by itself.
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
  const list = pages(); let looks = 0; const measured = {};
  const open = async (width, theme) => {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, colorScheme: theme });
    await ctx.addInitScript(([k, v]) => { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }, [SITE.theme_key, theme]);
    return ctx;
  };
  const look = async (page, p) => { await page.goto(origin + p, { waitUntil: 'load' }); await page.evaluate(() => document.fonts && document.fonts.ready); return page.evaluate(measure, SPEC.parts); };

  /* Layout does not depend on the theme, so every width is measured in the light theme and the dark theme at three of them */
  for (const width of SPEC.widths) for (const theme of (SPEC.theme_widths.includes(width) ? ['light', 'dark'] : ['light'])) {
    const ctx = await open(width, theme); const page = await ctx.newPage(); let ref = null;
    for (const p of list) {
      const m = await look(page, p); looks++;
      if (!ref && !m.fatal) { ref = m; ref.page = p; if (theme === 'light') { measured[width] = m.styles; measured.site = { title_weight: m.titleWeight, copyright: m.copyright, legal: m.legal }; } }
      problems.push(...compare(m, ref || m, width, `${p} (${width}px, ${theme})`));
    }
    await ctx.close();
  }

  /* Paper: the footer prints, or does not, as this site has always done */
  { const ctx = await open(1280, 'light'); const page = await ctx.newPage(); await page.goto(origin + list[0]); await page.emulateMedia({ media: 'print' });
    const shown = await page.evaluate(() => getComputedStyle(document.querySelector('footer.site-footer')).display !== 'none');
    if (shown !== SITE.prints) problems.push(`On paper the footer is ${shown ? 'printed' : 'hidden'}; this site's rule is that it is ${SITE.prints ? 'printed' : 'hidden'}.`);
    await ctx.close(); }

  if (process.argv.includes('--measure')) console.log(JSON.stringify(measured, null, 1));

  if (process.argv.includes('--self-test')) {
    /* Each fault is put into one page. The check must report it; if it does not, the check is broken. */
    const faults = [
      ['a bold link for the current page', '.site-footer .site-footer__col a[aria-current] { font-weight: 700 !important; }', null],
      ['a page style reaching the footer headings', '.site-footer .site-footer__col h2 { padding-bottom: 9px !important; }', null],
      ['a flex row that can wrap, as before 1 January 2027', '.site-footer .site-footer__top { display: flex !important; flex-wrap: wrap; } .site-footer .site-footer__col a { letter-spacing: 0.06em; }', null],
      ['a changed legal line', null, () => { document.querySelector('.site-footer__legal').firstChild.textContent = 'Legal advice. '; }],
      ['a changed copyright year', null, () => { const c = document.querySelector('.site-footer__copyright'); c.innerHTML = c.innerHTML.replace(/20\d\d(?!.*20\d\d)/, '2031'); }],
      ['a second footer written into the page', null, () => { document.body.insertAdjacentHTML('beforeend', '<footer class="site-footer"><p>Another footer</p></footer>'); }],
      ['a mark that takes its own space, moving "Get in touch"', '.site-footer .site-footer__top .mark { width: 90px !important; height: 90px !important; }', null],
      ['a footer title with its own top margin', '.site-footer .site-footer__title { margin-top: 26px !important; }', null],
      ['columns with no measured width at 1024px, where one long link name squeezed all three', '.site-footer .site-footer__col { max-width: none !important; }', null, 1024],
    ];
    const ctx = await open(1280, 'light'); const page = await ctx.newPage();
    const ref = await look(page, list[0]); ref.page = list[0];
    /* The faults go into a page whose own link is in the footer menu, so the "current page" faults can show */
    let withCurrent = list[0];
    for (const p of list) { if (p !== list[0] && (await look(page, p)).currentWeight) { withCurrent = p; break; } }
    let caught = 0;
    const refs = { 1280: ref };
    for (const [name, css, mutate, at] of faults) {
      const width = at || 1280;
      await page.setViewportSize({ width, height: 900 });
      if (!refs[width]) { refs[width] = await look(page, list[0]); refs[width].page = list[0]; }
      await page.goto(origin + withCurrent, { waitUntil: 'load' });
      if (css) await page.addStyleTag({ content: css });
      if (mutate) await page.evaluate(mutate);
      const found = compare(await page.evaluate(measure, SPEC.parts), refs[width], width, 'self-test');
      if (found.length) caught++; else problems.push(`Self-test: the check did not notice ${name}.`);
    }
    console.log(`Self-test: ${caught} of ${faults.length} planted faults were caught.`);
    await ctx.close();
  }

  await browser.close(); server.close();
  if (problems.length) {
    const seen = new Set(); const uniq = problems.filter(x => !seen.has(x) && seen.add(x));
    console.error(uniq.slice(0, 40).map(x => ' - ' + x).join('\n'));
    if (uniq.length > 40) console.error(` … and ${uniq.length - 40} more.`);
    console.error(`\n${uniq.length} footer problem(s) on ${HOST}.`);
    process.exit(1);
  }
  console.log(`Footer passed on ${HOST}: ${list.length} pages at ${SPEC.widths.join(', ')}px, and in the dark theme at ${SPEC.theme_widths.join(', ')}px (${looks} looks). One footer, the same shape on every page, matching the shared design.`);
})();
