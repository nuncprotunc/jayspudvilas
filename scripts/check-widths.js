#!/usr/bin/env node
/*
  Checks that every table, list and grid fills the width of the box it sits in
  (WORKFLOW.md, "Tables, lists and grids").

  Usage:   node scripts/check-widths.js
  Needs:   Playwright with Chromium (npm i -g playwright && npx playwright install chromium)

  It serves this folder on a free local port, opens every page in sitemap.xml
  plus 404.html at desktop (1280px) and phone (390px) widths, opens every fold,
  and reports any list, table, figure or grid that ends short of the right
  edge of its column (the widest thing beside it), any ruled row inside one
  that is narrower than the list, and any ruled list, table or text box whose
  text stops well short of its right edge. Lists set in two columns on
  purpose are allowed, and so are pictures (role="img"). To leave anything
  else out on purpose, give it data-width-ignore.
*/
const http = require('http');
const fs = require('fs');
const path = require('path');

let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  try { ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright'))); }
  catch (e2) { console.error('Playwright is not installed. Run: npm i -g playwright && npx playwright install chromium'); process.exit(2); }
}

const ROOT = path.resolve(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.gif': 'image/gif',
  '.woff2': 'font/woff2', '.woff': 'font/woff', '.json': 'application/json', '.xml': 'application/xml', '.ico': 'image/x-icon', '.csv': 'text/csv' };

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
  const sm = path.join(ROOT, 'sitemap.xml');
  if (fs.existsSync(sm)) {
    for (const m of fs.readFileSync(sm, 'utf8').matchAll(/<loc>\s*([^<\s]+)\s*<\/loc>/g)) {
      const u = new URL(m[1]);
      if (!/\.(pdf|png|jpe?g|csv|zip)$/i.test(u.pathname)) list.add(u.pathname);
    }
  }
  if (fs.existsSync(path.join(ROOT, '404.html'))) list.add('/404.html');
  if (!list.size) list.add('/');
  return [...list];
}

/* Runs in the page. Returns one line per block that stops short. */
function measure() {
  const out = [];
  const main = document.querySelector('main') || document.body;
  const inner = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) - parseFloat(s.borderLeftWidth) - parseFloat(s.borderRightWidth); };
  // The reading width (--measure): text blocks may stop there on purpose
  const probe = document.createElement('div');
  probe.style.cssText = 'width: var(--measure, 0px); height: 0; visibility: hidden';
  main.appendChild(probe);
  const measure = probe.getBoundingClientRect().width;
  probe.remove();
  const atMeasure = w => measure > 0 && Math.abs(w - measure) <= 4;
  const name = e => (e.tagName.toLowerCase() + (e.classList.length ? '.' + [...e.classList].join('.') : '')).slice(0, 60);
  for (const el of main.querySelectorAll('ul, ol, dl, table, figure, [class*="grid"], [class*="table"], [class*="cards"], [class*="list"], .cite__body')) {
    if (el.closest('nav, header, footer, .site-footer, svg, form, [role="img"], [aria-hidden="true"], [data-width-ignore]')) continue;
    const s = getComputedStyle(el);
    if (s.display === 'none' || !el.offsetParent || s.display.startsWith('inline')) continue;
    if (s.display.includes('flex') && s.flexWrap === 'wrap') continue;          // rows of tags and pills
    const ps = getComputedStyle(el.parentElement);
    if (ps.display.includes('grid') || ps.display.includes('flex')) continue;  // the layout sets its width
    // The column is as wide as the widest thing beside it (or the parent, if alone)
    const sibs = [...el.parentElement.children].filter(c => c !== el && getComputedStyle(c).display !== 'none' && c.getBoundingClientRect().width > 0);
    const room = sibs.length ? Math.max(...sibs.map(c => c.getBoundingClientRect().right)) - el.parentElement.getBoundingClientRect().left - parseFloat(ps.paddingLeft) - parseFloat(ps.borderLeftWidth) : inner(el.parentElement);
    const w = el.getBoundingClientRect().right - el.parentElement.getBoundingClientRect().left - parseFloat(ps.paddingLeft) - parseFloat(ps.borderLeftWidth);
    const ruled = [...el.children].some(c => parseFloat(getComputedStyle(c).borderBottomWidth) || parseFloat(getComputedStyle(c).borderTopWidth)) || parseFloat(s.borderTopWidth) > 0;
    // A bulleted list may be indented; it is measured to its right edge, so the indent does not count
    if (room >= 200 && room - w > 4) out.push(`${name(el)}${ruled ? '' : ' (unruled)'}: ends ${Math.round(room - w)}px short of its column`);
    if (s.columnCount !== 'auto' || s.columnWidth !== 'auto' || s.display.includes('grid') || s.display.includes('flex')) continue;
    const own = inner(el);
    for (const row of el.children) {
      const rs = getComputedStyle(row);
      if (rs.display === 'none' || !(parseFloat(rs.borderBottomWidth) || parseFloat(rs.borderTopWidth))) continue;
      const rw = row.getBoundingClientRect().width;
      if (own - rw > 4) out.push(`ruled row ${name(row)} in ${name(el)}: ${Math.round(rw)}px of ${Math.round(own)}px`);
    }
  }
  // Boxes (a fill or a border on two or more sides) narrower than their column
  for (const el of main.querySelectorAll('p, div, aside, section, blockquote')) {
    if (el.closest('nav, header, footer, .site-footer, svg, form, [role="img"], [aria-hidden="true"], [data-width-ignore]')) continue;
    const s = getComputedStyle(el);
    if (s.display === 'none' || !el.offsetParent || s.display.startsWith('inline') || s.position === 'absolute' || s.position === 'fixed') continue;
    const ps = getComputedStyle(el.parentElement);
    if (ps.display.includes('grid') || ps.display.includes('flex')) continue;
    const filled = s.backgroundColor !== 'rgba(0, 0, 0, 0)' && s.backgroundColor !== ps.backgroundColor;
    const sides = ['Top', 'Right', 'Bottom', 'Left'].filter(k => parseFloat(s['border' + k + 'Width']) > 0).length;
    if (!filled && sides < 2) continue;
    const w = el.getBoundingClientRect().width;
    if (w < 40) continue;   // a rule or a connector, not a box
    const sibs = [...el.parentElement.children].filter(c => c !== el && getComputedStyle(c).display !== 'none' && c.getBoundingClientRect().width > 0);
    const left = el.parentElement.getBoundingClientRect().left + parseFloat(ps.paddingLeft) + parseFloat(ps.borderLeftWidth);
    const room = sibs.length ? Math.max(...sibs.map(c => c.getBoundingClientRect().right)) - left : inner(el.parentElement);
    const reach = el.getBoundingClientRect().right - left;
    if (room >= 300 && room - reach > 40) out.push(`box ${name(el)}: ends ${Math.round(room - reach)}px short of its column`);
  }

  // Rules that run past their text: a ruled list or table much wider than the
  // reading width whose text all stops well short of its right edge
  const textRight = el => {
    let right = 0;
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, { acceptNode: n =>
      !n.textContent.trim() || n.parentElement.closest('summary, .visually-hidden, [hidden], svg') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
    const range = document.createRange(); let n;
    while ((n = walk.nextNode())) { range.selectNodeContents(n); for (const r of range.getClientRects()) if (r.width > 0) right = Math.max(right, r.right); }
    return right;
  };
  // Section folds are page sections: their dividers span the page on purpose
  for (const el of main.querySelectorAll('ul, ol, dl, table, details:not(.fold, .legal-fold), div, section, aside')) {
    if (el.closest('nav, header, footer, .site-footer, svg, form, [role="img"], [aria-hidden="true"], [data-width-ignore]')) continue;
    if (/^(DIV|SECTION|ASIDE)$/.test(el.tagName)) {
      // boxes only: a border on all four sides, holding text rather than a figure or grid
      const b = getComputedStyle(el);
      if (!['Top', 'Right', 'Bottom', 'Left'].every(k => parseFloat(b['border' + k + 'Width']) > 0)) continue;
      if (el.querySelector('figure, svg, img, table, [class*="grid"], .cot-cards')) continue;
    }
    const s = getComputedStyle(el);
    if (s.display === 'none' || !el.offsetParent) continue;
    if (s.display.includes('grid') && s.gridTemplateColumns.trim().split(/\s+/).length > 2) continue;   // side-by-side layouts
    if (s.display.includes('flex') && s.flexWrap === 'wrap') continue;   // rows of tags
    const ruled = parseFloat(s.borderTopWidth) || parseFloat(s.borderBottomWidth) ||
      [...el.children].some(c => parseFloat(getComputedStyle(c).borderBottomWidth) || parseFloat(getComputedStyle(c).borderTopWidth));
    if (!ruled) continue;
    const box = el.getBoundingClientRect();
    if (measure && box.width <= measure + 40) continue;
    // Text held back inside it: a paragraph, item or value given its own
    // max-width or a wide right padding, so it stops short of its cell
    for (const t of el.querySelectorAll('p, li, dd, dt, td, th, blockquote')) {
      if (t.closest('summary, [hidden], svg') || !t.offsetParent) continue;
      const ts = getComputedStyle(t);
      const cell = t.parentElement.closest('dd, td, th, li, div, section, details, figure') || el;
      const room = cell.getBoundingClientRect().width;
      const capped = (ts.maxWidth !== 'none' && parseFloat(ts.maxWidth) < room - 40 && t.getBoundingClientRect().width < room - 40) || parseFloat(ts.paddingRight) > 40;
      if (capped) { out.push(`${name(el)}: text held back inside it (${name(t)}: ${ts.maxWidth !== 'none' ? 'max-width ' + ts.maxWidth : 'padding-right ' + ts.paddingRight})`); break; }
    }
  }
  // Squeezed text: a sentence held in a sliver with nothing beside it, while the
  // page has room (a phone layout that keeps a desktop grid column does this).
  // Side-by-side layouts are fine: there, something else shares the row.
  const mainW = main.getBoundingClientRect().width;
  const blocks = [...main.querySelectorAll('p, li, dd, dt, h1, h2, h3, h4, img, svg, figure, table, button, input, textarea')]
    .filter(e => e.offsetParent).map(e => [e, e.getBoundingClientRect()]);
  for (const [t, r] of blocks) {
    if (!t.matches('p, li, dd') || t.closest('[data-width-ignore], [role="img"], table')) continue;
    if (t.textContent.trim().length <= 60 || r.width >= 200 || r.width >= mainW * 0.45) continue;
    const beside = blocks.some(([e, q]) => e !== t && !e.contains(t) && !t.contains(e) && q.width > 0 &&
      Math.min(q.bottom, r.bottom) - Math.max(q.top, r.top) > 4 && (q.left >= r.right - 1 || q.right <= r.left + 1));
    if (!beside) out.push(`${name(t)} is squeezed to ${Math.round(r.width)}px of ${Math.round(mainW)}px with nothing beside it: "${t.textContent.trim().slice(0, 40)}"`);
  }
  // Running text cut short: a sentence that wraps because of its own max-width or text-wrap: balance, with
  // empty page beside it. And a heavy bar above an ordinary section heading (a bar only opens a list or table).
  // Neither can be switched off with data-width-ignore. The short line under a page title is display copy.
  if (window.innerWidth >= 1024) {
    for (const t of main.querySelectorAll('p, li, dd, blockquote, figcaption')) {
      if (!t.offsetParent || t.closest('.page-head, .home-hero, .hero, .nf-main, .visually-hidden, [role="img"]')) continue;
      const words = t.textContent.replace(/\s+/g, ' ').trim(); if (words.length < 70) continue;
      const cs = getComputedStyle(t), par = t.parentElement, ps = getComputedStyle(par);
      const room = par.getBoundingClientRect().right - parseFloat(ps.paddingRight) - t.getBoundingClientRect().left;
      const side = /grid|flex/.test(ps.display) && ps.flexDirection !== 'column';
      const wraps = t.getBoundingClientRect().height > parseFloat(cs.lineHeight) * 1.6; if (!wraps) continue;
      const held = !side && cs.maxWidth !== 'none' && t.getBoundingClientRect().width < room * 0.85;
      if (held) out.push(`${name(t)}: running text cut short at ${Math.round(t.getBoundingClientRect().width)}px of ${Math.round(room)}px (max-width ${cs.maxWidth}): "${words.slice(0, 40)}"`);
      else if (cs.textWrapStyle === 'balance' || /balance/.test(cs.textWrap || '')) out.push(`${name(t)}: running text balanced into short lines (text-wrap: balance): "${words.slice(0, 40)}"`);
    }
    for (const h of main.querySelectorAll('h2, h3')) {
      // a heading at the top of one column in a row opens that column's list
      let inRow = false; for (let x = h; x !== main && x.parentElement; x = x.parentElement) if (/grid|flex/.test(getComputedStyle(x.parentElement).display) && x.parentElement.children.length > 1 && x.getBoundingClientRect().width < main.getBoundingClientRect().width * 0.6) inRow = true;
      if (!inRow && h.offsetParent && parseFloat(getComputedStyle(h).borderTopWidth) >= 2) out.push(`${name(h)}: a heavy bar above a section heading: "${h.textContent.trim().slice(0, 40)}"`);
    }
  }
  return [...new Set(out)];
}

(async () => {
  const server = http.createServer((req, res) => {
    const f = fileFor(req.url);
    if (!f) { res.writeHead(404); res.end('Not found'); return; }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(f).toLowerCase()] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(res);
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch();
  const bad = []; let count = 0;
  for (const width of [1280, 390]) {
    const ctx = await browser.newContext({ viewport: { width, height: 900 } });
    await ctx.addInitScript(() => { try { localStorage.setItem('analytics_consent', 'declined'); } catch (e) {} });
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1)/, route => route.abort());
    const page = await ctx.newPage();
    for (const p of pages()) {
      await page.goto(base + p, { waitUntil: 'load' });
      await page.evaluate(() => {
        document.querySelectorAll('details').forEach(d => { d.open = true; });
        document.querySelectorAll('[role="tabpanel"]').forEach(t => { t.classList.remove('is-inactive'); t.hidden = false; });
      });
      count++;
      for (const line of await page.evaluate(measure)) bad.push(`${p} at ${width}px: ${line}`);
    }
    await ctx.close();
  }
  await browser.close(); server.close();
  if (bad.length) { console.log(`Widths failed: ${bad.length} block(s) stop short of their column.\n  ` + bad.join('\n  ')); process.exit(1); }
  console.log(`Widths passed on ${count / 2} pages: every table, list and grid fills its column.`);
})();
