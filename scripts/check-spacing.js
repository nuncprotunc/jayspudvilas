#!/usr/bin/env node
/*
  Checks the breathing space around text on every page (WORKFLOW.md, "Every content change is a
  design change"). It catches the cramped spots that are easy to miss when text is added or changed:

    - text too close to a rule: a line of text sits within 10px of a horizontal line (an hr, or the
      top or bottom border of a row, table, list or section) that separates it from the block beside it
      (a heading may sit 6px above its own underline);
    - boxes crowding each other: a box (a note with a background or border, a group of buttons, a
      fieldset, a figure, a picture) sits within 11px of the text or box above or below it (8px under
      the heading that introduces it). Rows of a list, cells of a table and items laid out in a grid
      keep their own rhythm and are not measured against each other;
    - choices too close to the text above them: a set of three or more buttons or tiles (the state and
      territory picker, for example) sits within 24px of text above it that is not its own heading;
    - an open fold crowding its own button: the first thing shown when a fold (details) opens sits
      within 14px of the "Show / Hide" line that opened it;
    - a heading between two heavy lines: a heading with a line of 2px or more both above and below it
      (a double bar), where one line is enough;
    - two items joined by a bare line break: a box or paragraph holds two separate items with only
      <br> between them, so they sit on consecutive lines with no space. Give each its own <p>.
    - too much space above the footer: the footer's own top margin is the space above it on every
      page. A container's bottom padding or a last paragraph's margin at the end of the page must not
      add to it (more than 16px over, measured from the last thing you can see).
    - a new-tab link built as a flex or grid box: Safari then makes the arrow a box of its own, and when
      the words wrap it drifts to the far edge. Such a link takes its 44px height from padding instead.

  Usage:   node scripts/check-spacing.js            every page in sitemap.xml plus 404.html
           node scripts/check-spacing.js privacy     only pages whose address contains "privacy"
  Needs:   Playwright with Chromium (npm i -g playwright && npx playwright install chromium)

  It serves this folder on a free local port and opens each page at 390, 768 and 1280px with every
  fold open. On pathway pages it also chooses each state and territory in turn, at 390 and 1280px.
  Gaps are measured from the drawn text (the glyph box), not the line box.

  To leave an element out on purpose, give it data-spacing-ok (for example a heading broken across
  two lines for effect). Use it sparingly: a person should be able to say why the gap is right.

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
const only = process.argv.slice(2).find(a => !a.startsWith('--')) || '';
const site = (fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8').match(/<loc>https?:\/\/[^/]+/) || [''])[0].replace('<loc>', '');
const PAGES = [...fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8').matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1].replace(site, '') || '/').concat(['/404.html']).filter(p => (!/\.[a-z0-9]{2,5}$/i.test(p) || /\.html$/.test(p)) && p.includes(only));
const WIDTHS = [390, 768, 1280];
const RULE_GAP = 10;   // px between a separating line and the text beside it
const BOX_GAP = 11;    // px between a box and the text or box above or below it
const CHOICE_GAP = 24; // px between a set of choices (state tiles, view buttons) and the text above it
const FOLD_GAP = 14;   // px between an open fold's Show / Hide line and the first thing it shows

function measure(lim) {
  const out = [];
  const label = el => { const t = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim(); return t.length > 70 ? t.slice(0, 67) + '…' : (t || (el.className || el.tagName).toString().slice(0, 60)); };
  const say = (kind, el, extra) => out.push({ kind, text: label(el), extra: extra || '' });
  const skip = el => !!el.closest('[data-spacing-ok], [data-fit-ignore], .visually-hidden, [hidden], [aria-hidden="true"], nav, .site-nav, .skip-link, dialog:not([open])');
  const shown = el => { if (skip(el)) return false; const r = el.getClientRects(); if (!r.length || r[0].width < 1) return false; const s = getComputedStyle(el); return s.visibility !== 'hidden' && parseFloat(s.opacity) > 0.05; };
  const scope = [...document.querySelectorAll('main, footer')];
  const inScope = el => scope.some(s => s.contains(el));
  const inlineish = d => d.startsWith('inline') && d !== 'inline-block' && d !== 'inline-flex' && d !== 'inline-grid';
  const isControl = el => !!el.closest('button, a, input, select, textarea, label, summary, [role="button"], [role="tab"], [role="radio"], .pill, [class*="pill"], [class*="chip"], [class*="tag"], [class*="badge"]');
  const visibleColour = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return c !== 'transparent'; const p = m[1].split(',').map(Number); return p.length < 4 || p[3] > 0.05; };

  // Text, as drawn: each block's glyph boxes grouped into lines
  const TEXT = 'p, li, dd, dt, h1, h2, h3, h4, h5, figcaption, td, th, blockquote, legend, .rv-step__state, .trb-step__state';
  const texts = [];
  for (const el of document.querySelectorAll(TEXT)) {
    if (!inScope(el) || !shown(el) || isControl(el)) continue;
    if ([...el.children].some(c => !inlineish(getComputedStyle(c).display) && c.getClientRects().length && (c.innerText || '').trim())) continue;   // only leaf blocks
    // drawn words only: screen-reader text is clipped off-screen and would stretch the measurement
    const rects = [];
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      if (!n.data.trim() || n.parentElement.closest('.visually-hidden, [hidden], [aria-hidden="true"]')) continue;
      const r = document.createRange(); r.selectNodeContents(n);
      for (const q of r.getClientRects()) if (q.width > 1 && q.height > 4) rects.push(q);
    }
    if (!rects.length) continue;
    texts.push({ el, top: Math.min(...rects.map(q => q.top)), bottom: Math.max(...rects.map(q => q.bottom)), left: Math.min(...rects.map(q => q.left)), right: Math.max(...rects.map(q => q.right)) });
  }

  // 1. Text too close to a separating line
  const lines = [];
  for (const el of document.querySelectorAll('main *, footer *')) {
    if (!shown(el) || isControl(el)) continue;
    const s = getComputedStyle(el); if (inlineish(s.display)) continue;
    const b = el.getBoundingClientRect(); if (b.width < 60) continue;
    const outlined = ['Left', 'Right'].every(k => parseFloat(s['border' + k + 'Width']) >= 1 && s['border' + k + 'Style'] !== 'none' && visibleColour(s['border' + k + 'Color']));
    if (outlined && b.height < 40 && b.width < 200) continue;   // a badge or a pill
    if (el.tagName === 'HR') { lines.push({ el, y: b.top + b.height / 2, left: b.left, right: b.right }); continue; }
    if (parseFloat(s.borderTopWidth) >= 1 && s.borderTopStyle !== 'none' && visibleColour(s.borderTopColor)) lines.push({ el, y: b.top, left: b.left, right: b.right, edge: 'top' });
    if (parseFloat(s.borderBottomWidth) >= 1 && s.borderBottomStyle !== 'none' && visibleColour(s.borderBottomColor)) lines.push({ el, y: b.bottom, left: b.left, right: b.right, edge: 'bottom' });
  }
  for (const L of lines) {
    for (const t of texts) {
      if (L.el.contains(t.el)) continue;   // the line belongs to this text's own box: that is padding, measured elsewhere
      if (Math.min(L.right, t.right) - Math.max(L.left, t.left) < 20) continue;
      const below = t.top - L.y, above = L.y - t.bottom;
      const head = !!t.el.closest('h1, h2, h3, h4, h5, h6, legend, caption');   // a heading may sit on its own underline
      if (below >= -1 && below < lim.rule) say('text too close to the line above it', t.el, Math.max(0, Math.round(below)) + 'px');
      else if (above >= -1 && above < (head ? lim.headRule : lim.rule)) say('text too close to the line below it', t.el, Math.max(0, Math.round(above)) + 'px');
    }
  }

  // 2. Boxes crowding the text or box next to them
  const boxes = [];
  for (const el of document.querySelectorAll('main *, footer *')) {
    if (!shown(el)) continue;
    const s = getComputedStyle(el); if (inlineish(s.display) || s.position === 'absolute' || s.position === 'fixed') continue;
    const b = el.getBoundingClientRect(); if (b.width < 60 || b.height < 12) continue;
    const boxed = visibleColour(s.backgroundColor) && s.backgroundColor !== getComputedStyle(document.body).backgroundColor
      || ['Left', 'Right'].some(k => parseFloat(s['border' + k + 'Width']) >= 2 && s['border' + k + 'Style'] !== 'none' && visibleColour(s['border' + k + 'Color']))
      || el.tagName === 'IMG' || el.tagName.toLowerCase() === 'svg';
    if (!boxed) continue;
    if (el.parentElement && el.parentElement.closest('button, a, label, summary, [role="radio"]')) continue;
    if (el.matches('input, select, textarea')) continue;   // a form field sits close to its own label and hint
    if (b.height < 30 && b.width < 160) continue;          // a badge or a pill sits close to what it labels
    boxes.push({ el, top: b.top, bottom: b.bottom, left: b.left, right: b.right, box: true });
  }
  const things = boxes.concat(texts);
  for (const A of boxes) {
    // the nearest thing below the box, and the nearest thing above it, that is not inside it and does not contain it
    let best = { d: Infinity }, bestUp = { d: Infinity };
    for (const B of things) {
      if (B.el === A.el || A.el.contains(B.el) || B.el.contains(A.el)) continue;
      if (Math.min(A.right, B.right) - Math.max(A.left, B.left) < 40) continue;
      // items laid out together in a grid or a row set their own gap, and bands that meet edge to edge are joined on purpose
      let ca = A.el.parentElement; while (ca && !ca.contains(B.el)) ca = ca.parentElement;   // the nearest container holding both
      if (ca && /^(grid|inline-grid|flex|inline-flex)$/.test(getComputedStyle(ca).display) && getComputedStyle(ca).rowGap !== 'normal' && parseFloat(getComputedStyle(ca).rowGap) > 0) continue;
      // a run of like items (rows of a list, cards in a column) at least 6px apart keeps its own rhythm
      if (ca) { const a1 = [...ca.children].find(k => k.contains(A.el)), b1 = [...ca.children].find(k => k.contains(B.el));
        if (a1 && b1 && a1 !== b1 && a1.tagName === b1.tagName && Math.min(Math.abs(B.top - A.bottom), Math.abs(A.top - B.bottom)) >= 6) continue; }
      if (B.box && Math.abs(B.top - A.bottom) <= 1 || B.box && Math.abs(A.top - B.bottom) <= 1) continue;
      // cells of one table, and a run of like boxes (rows of a list) at least 6px apart, keep their own rhythm
      if (A.el.closest('table') && A.el.closest('table') === B.el.closest('table')) continue;
      if (B.box && B.el.parentElement === A.el.parentElement && B.el.tagName === A.el.tagName && Math.min(Math.abs(B.top - A.bottom), Math.abs(A.top - B.bottom)) >= 6) continue;
      const d = B.top - A.bottom; if (d >= -1 && d < best.d) best = { d, B };
      const u = A.top - B.bottom; if (u >= -1 && u < bestUp.d) bestUp = { d: u, B };
    }
    const isHead = el => !!el.closest('h1, h2, h3, h4, h5, h6, legend, caption');   // a heading sits close to the box it introduces
    if (best.B && best.d < lim.box) say('box too close to what is below it', A.el, Math.max(0, Math.round(best.d)) + 'px to "' + label(best.B.el).slice(0, 40) + '"');
    if (bestUp.B && bestUp.d < (isHead(bestUp.B.el) ? lim.headBox : lim.box)) say('box too close to what is above it', A.el, Math.max(0, Math.round(bestUp.d)) + 'px to "' + label(bestUp.B.el).slice(0, 40) + '"');
  }

  // 2b. A set of choices (three or more buttons or tiles in a row or grid) is its own group: it needs a
  // clear gap from the text above it, unless that text is the heading that asks the question
  const heading = el => !!el.closest('h1, h2, h3, h4, h5, h6, legend, caption');
  for (const c of document.querySelectorAll('main *')) {
    if (!shown(c) || !/^(grid|flex)$/.test(getComputedStyle(c).display)) continue;
    const opts = [...c.children].filter(k => shown(k) && k.matches('label, button, a, [role="radio"], [role="button"], li') && (k.matches('label, button, a, [role="radio"], [role="button"]') || k.querySelector('label, button, a')) && boxes.some(b => b.el === k || k.contains(b.el)));
    if (opts.length < 3) continue;
    const g = c.getBoundingClientRect(), top = Math.min(...opts.map(k => k.getBoundingClientRect().top));
    let near = { d: Infinity };
    for (const B of things) {
      if (c.contains(B.el) || B.el.contains(c)) continue;
      if (Math.min(g.right, B.right) - Math.max(g.left, B.left) < 40) continue;
      const d = top - B.bottom; if (d >= -1 && d < near.d) near = { d, B };
    }
    if (near.B && !heading(near.B.el) && near.d < lim.choices) say('choices too close to the text above them', c, Math.max(0, Math.round(near.d)) + 'px below "' + label(near.B.el).slice(0, 40) + '"');
  }

  // 2c. An open fold: what it shows must not crowd the Show / Hide line that opened it
  const glyphs = (el, first) => {
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, { acceptNode: n => n.data.trim() && n.parentElement && getComputedStyle(n.parentElement).display !== 'none' && n.parentElement.getClientRects().length ? 1 : 3 });
    const ns = []; let n; while ((n = w.nextNode())) ns.push(n);
    const t = first ? ns[0] : ns[ns.length - 1]; if (!t) return null;
    const r = document.createRange(); r.selectNodeContents(t); const rs = [...r.getClientRects()].filter(x => x.height);
    return rs.length ? (first ? rs[0] : rs[rs.length - 1]) : null;
  };
  for (const d of document.querySelectorAll('main details[open], footer details[open]')) {
    const sm = d.querySelector(':scope > summary'); if (!sm || skip(sm) || !shown(sm)) continue;
    let nx = sm.nextElementSibling; while (nx && !shown(nx)) nx = nx.nextElementSibling;
    if (!nx || nx.closest('[data-spacing-ok]')) continue;
    const a = glyphs(sm, false), b = glyphs(nx, true); if (!a || !b) continue;
    const gap = b.top - a.bottom;
    if (gap < lim.fold) say('an open fold crowds the line that opened it', nx, Math.max(0, Math.round(gap)) + 'px below "' + label(sm).slice(0, 40) + '"');
  }

  // 2d. A heading between two heavy lines: one line is enough
  // a bar, not the edge of a box: a box (a line on its left and right too) is not counted
  const heavy = (el, side) => { const cs = getComputedStyle(el); const on = sd => parseFloat(cs['border' + sd + 'Width']) >= 1 && !/none|hidden/.test(cs['border' + sd + 'Style']);
    return parseFloat(cs['border' + side + 'Width']) >= 2 && on(side) && !(on('Left') && on('Right')); };
  const sib = (el, dir) => { let x = el[dir]; while (x && !shown(x)) x = x[dir]; return x; };
  for (const h of document.querySelectorAll('main h1, main h2, main h3, main h4')) {
    if (!shown(h)) continue;
    const r = h.getBoundingClientRect();
    let above = heavy(h, 'Top'), below = heavy(h, 'Bottom');
    if (!above) { const pv = sib(h, 'previousElementSibling'); if (pv && heavy(pv, 'Bottom') && r.top - pv.getBoundingClientRect().bottom < 40) above = true; }
    if (!below) { const nx = sib(h, 'nextElementSibling'); if (nx && heavy(nx, 'Top') && nx.getBoundingClientRect().top - r.bottom < 40) below = true; }
    if (above && below) say('a heading between two heavy lines: keep one', h, '');
  }

  // 3. Two items joined by a bare line break
  for (const br of document.querySelectorAll('main br, footer br')) {
    if (skip(br)) continue;
    let blk = br.parentElement; while (blk && inlineish(getComputedStyle(blk).display)) blk = blk.parentElement;
    if (!blk || /^H[1-6]$/.test(blk.tagName) || blk.closest('address, pre, [data-spacing-ok]') || !shown(blk)) continue;
    const r1 = document.createRange(); r1.setStart(blk, 0); r1.setEndBefore(br);
    const r2 = document.createRange(); r2.setStartAfter(br); r2.setEnd(blk, blk.childNodes.length);
    const before = r1.toString().replace(/\s+/g, ' ').trim(), after = r2.toString().replace(/\s+/g, ' ').trim();
    // a break inside one phrase (a label set on two lines, a byline) is fine; two whole items are not:
    // the text before ends a sentence or ends with a link, and a full item follows
    const prev = br.previousSibling && br.previousSibling.nodeType === 3 && !br.previousSibling.data.trim() ? br.previousSibling.previousSibling : br.previousSibling;
    const endsItem = /[.?!:)]$/.test(before) || (prev && prev.nodeType === 1 && prev.closest && (prev.tagName === 'A' || prev.querySelector && prev.querySelector('a')));
    if (endsItem && before.length >= 20 && after.length >= 20) say('two items joined by a bare line break: give each its own paragraph', blk, 'before "…' + before.slice(-24) + '"');
  }

  // 4. The space above the footer: the footer's own top margin sets it on every page, and nothing at
  // the end of the page (a container's bottom padding, a last paragraph's margin) adds to it
  const foot = [...document.querySelectorAll('footer')].filter(f => !f.closest('main, article, section, aside')).pop();
  if (foot && foot.getClientRects().length) {
    const ft = foot.getBoundingClientRect().top;
    const loose = el => { for (let e = el; e && e !== document.body; e = e.parentElement) { const ps = getComputedStyle(e).position; if (ps === 'fixed' || ps === 'sticky') return true; } return false; };
    const seen = el => el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) && !el.closest('details:not([open]) > :not(summary)') && !loose(el);
    let last = -Infinity, lastEl = null;
    const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n; (n = tw.nextNode());) {
      const el = n.parentElement;
      if (!n.data.trim() || foot.contains(el) || !seen(el)) continue;
      const rg = document.createRange(); rg.selectNodeContents(n);
      for (const rc of rg.getClientRects()) if (rc.width > 2 && rc.height > 2 && rc.bottom <= ft + 1 && rc.bottom > last) { last = rc.bottom; lastEl = el; }
    }
    const bodyBg = getComputedStyle(document.body).backgroundColor;
    for (const el of document.querySelectorAll('body *')) {
      if (foot.contains(el) || el.contains(foot) || el.tagName === 'MAIN' || !seen(el)) continue;
      const cs = getComputedStyle(el), rc = el.getBoundingClientRect();
      if (rc.width < 3 || rc.height < 3 || rc.bottom > ft + 1) continue;
      const drawn = /^(IMG|svg|INPUT|SELECT|BUTTON|HR|CANVAS|VIDEO|IFRAME|TEXTAREA)$/.test(el.tagName) || (parseFloat(cs.borderBottomWidth) > 0 && cs.borderBottomStyle !== 'none') || (cs.backgroundColor !== 'rgba(0, 0, 0, 0)' && cs.backgroundColor !== bodyBg);
      if (drawn && rc.bottom > last) { last = rc.bottom; lastEl = el; }
    }
    const want = parseFloat(getComputedStyle(foot).marginTop), gap = ft - last;
    if (lastEl && gap > want + 16) say('too much space above the footer: the footer sets it alone', lastEl, Math.round(gap) + 'px, not ' + want + 'px');
  }

  // 5. A new-tab link built as a flex or grid box. Safari makes the new-tab arrow a box of its own
  // there, and when the link's words wrap the arrow drifts to the far edge. Get 44px from padding.
  for (const a of document.querySelectorAll('a[target="_blank"]')) {
    if (skip(a) || !a.textContent.trim() || a.matches('.doi-badge, :has(> img:only-child)') || !a.getClientRects().length) continue;
    if (/flex|grid/.test(getComputedStyle(a).display)) say('a new-tab link is a flex box: in Safari its arrow can part from the words', a, getComputedStyle(a).display);
  }
  return out;
}

(async () => {
  const server = http.createServer((req, res) => { const f = fileFor(req.url); if (!f) { res.writeHead(404); return res.end(); } res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch();
  const found = new Map(); let views = 0;
  const lim = { rule: RULE_GAP, headRule: 6, box: BOX_GAP, headBox: 8, choices: CHOICE_GAP, fold: FOLD_GAP };
  const add = (pg, w, where, items) => { for (const it of items) { const k = pg + '|' + it.kind + '|' + it.text; if (!found.has(k)) found.set(k, { pg, kind: it.kind, text: it.text, extra: it.extra, at: [] }); found.get(k).at.push(w + 'px' + (where ? ' ' + where : '')); } };
  for (const pg of PAGES) {
    for (const width of WIDTHS) {
      const ctx = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: 'reduce' });
      await ctx.addInitScript(() => { try { localStorage.setItem('analytics_consent', 'declined'); } catch (e) {} });
      const page = await ctx.newPage();
      await page.goto(base + pg); await page.waitForLoadState('networkidle');
      await page.evaluate(() => { document.querySelectorAll('details').forEach(d => d.open = true); return document.fonts.ready; });
      await page.waitForTimeout(120);
      add(pg, width, '', await page.evaluate(measure, lim)); views++;
      if (width === 390 || width === 1280) {
        const places = await page.evaluate(() => [...document.querySelectorAll('input[name="jx"], input[name="st"]')].map(i => i.id));
        // the step-by-step view shows each step's notes; tiles hide them
        const steps = await page.evaluate(() => { const r = document.getElementById('pv-v-steps'); if (r) { r.checked = true; r.dispatchEvent(new Event('change', { bubbles: true })); return true; } return false; });
        if (steps) { add(pg, width, '(steps)', await page.evaluate(measure, lim)); views++; }
        for (const id of places.slice(1)) {
          await page.evaluate(id => { const i = document.getElementById(id); i.checked = true; i.dispatchEvent(new Event('change', { bubbles: true })); }, id);
          add(pg, width, '(' + id.replace(/^(jx|st)-/, '').toUpperCase() + ')', await page.evaluate(measure, lim)); views++;
        }
      }
      await ctx.close();
    }
  }
  await browser.close(); server.close();
  // where: each width once, with how many of its views (states, step-by-step) show it
  const where = at => { const by = {}; for (const a of at) { const w = a.split(' ')[0]; by[w] = (by[w] || 0) + 1; } return Object.entries(by).map(([w, n]) => n > 1 ? `${w} (${n} views)` : w).join(', '); };
  const problems = [...found.values()].map(f => `${f.pg}: ${f.kind}: "${f.text}"${f.extra ? ' [' + f.extra + ']' : ''} at ${where(f.at)}`);
  if (problems.length) { console.error(`Spacing: ${problems.length} to look at.\n` + problems.map(p => '  ' + p).join('\n')); process.exit(1); }
  console.log(`Spacing passed: ${PAGES.length} pages, ${views} views (three widths, every fold open, every state and territory on the pathway pages). No text sits against a line, no box crowds its neighbour and no two items share a box with only a line break between them.`);
})();
