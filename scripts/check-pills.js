#!/usr/bin/env node
/*
  Checks that the text in every pill sits in its optical centre.

  Usage:   node scripts/check-pills.js            (fails above 0.25px)
           node scripts/check-pills.js --max 0.5
  Needs:   Playwright with Chromium (npm i -g playwright && npx playwright install chromium)

  It serves this folder on a free local port, opens every page in sitemap.xml
  plus 404.html at desktop (1440px) and phone (390px) widths, and measures each
  pill: any element or ::before/::after whose corners are all fully rounded,
  with a background or border and one line of text. The capitals of the label
  should sit midway between the pill's top and bottom inner edges.

  To leave an element out on purpose, give it data-pill-ignore.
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
const MAX = (() => { const i = process.argv.indexOf('--max'); return i > -1 ? parseFloat(process.argv[i + 1]) : 0.25; })();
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

/* Runs in the page. Returns one row per pill. */
function measure() {
  const px = v => parseFloat(v) || 0;
  const isPill = (cs, r) => {
    if (cs.display === 'none' || cs.visibility === 'hidden' || r.height < 12 || r.height > 60 || r.width < 12) return false;
    const rad = Math.min(px(cs.borderTopLeftRadius), px(cs.borderTopRightRadius), px(cs.borderBottomLeftRadius), px(cs.borderBottomRightRadius));
    if (rad < r.height / 2 - 0.5 && !(cs.borderTopLeftRadius.endsWith('%') && px(cs.borderTopLeftRadius) >= 50)) return false;
    return cs.backgroundColor !== 'rgba(0, 0, 0, 0)' || px(cs.borderTopWidth) > 0;
  };
  const label = el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + [...el.classList].map(c => '.' + c).join('');
  /* Measures the label and its pill together, while the probe is in place */
  const measureLabel = (box, cs, textNode) => {
    const wrap = document.createElement('span');
    textNode.parentNode.insertBefore(wrap, textNode); wrap.appendChild(textNode);
    const lines = wrap.getClientRects().length;
    const mk = document.createElement('i');
    mk.style.cssText = 'display:inline-block;width:0;height:0;vertical-align:baseline;margin:0;padding:0;border:0';
    wrap.insertBefore(mk, wrap.firstChild);
    const base = mk.getBoundingClientRect().bottom;
    const r = box.getBoundingClientRect();
    const top = r.top + px(cs.borderTopWidth), bottom = r.bottom - px(cs.borderBottomWidth);
    mk.style.height = '1cap';                       /* the font's cap height, as text-box uses it */
    const cap = mk.getBoundingClientRect().height;
    mk.remove(); wrap.parentNode.insertBefore(textNode, wrap); wrap.remove();
    return { base, cap, lines, top, bottom };
  };
  const out = [];
  const check = (box, cs, textNode, name) => {
    const m = measureLabel(box, cs, textNode);
    if (m.lines !== 1) return;
    out.push({ name, text: textNode.textContent.trim().slice(0, 30), off: (m.base - m.cap / 2) - (m.top + m.bottom) / 2 });
  };
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('[data-pill-ignore]')) continue;
    const cs = getComputedStyle(el);
    if (isPill(cs, el.getBoundingClientRect())) {
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const n = walker.currentNode;
        if (!n.textContent.trim() || !n.parentElement.getClientRects().length) continue;
        /* A label that is visually hidden (an icon-only button on a phone) is not a pill label */
        const pr = n.parentElement.getBoundingClientRect();
        if (pr.width < 4 || pr.height < 4) continue;
        let p = n.parentElement, nested = false;
        while (p && p !== el) { if (isPill(getComputedStyle(p), p.getBoundingClientRect())) { nested = true; break; } p = p.parentElement; }
        if (!nested) check(el, cs, n, label(el));
        break;
      }
    }
    for (const pseudo of ['::before', '::after']) {
      const ps = getComputedStyle(el, pseudo);
      if (!ps.content || ps.content === 'none' || ps.content === 'normal') continue;
      let text = ps.content.replace(/\s*\/\s*".*"$/, '');
      const attr = text.match(/^attr\(([\w-]+)\)/);
      text = attr ? (el.getAttribute(attr[1]) || '') : /counter/.test(text) ? '1' : text.replace(/^"|"$/g, '');
      if (!text.trim()) continue;
      const copy = document.createElement('span');
      for (let i = 0; i < ps.length; i++) if (ps[i] !== 'content') copy.style.setProperty(ps[i], ps.getPropertyValue(ps[i]));
      copy.textContent = text;
      el.insertBefore(copy, el.firstChild);
      const ccs = getComputedStyle(copy);
      if (isPill(ccs, copy.getBoundingClientRect())) check(copy, ccs, copy.firstChild, label(el) + pseudo);
      copy.remove();
    }
  }
  return out;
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
  const bad = new Map(); let count = 0;
  for (const width of [1440, 390]) {
    const ctx = await browser.newContext({ viewport: { width, height: 900 } });
    await ctx.addInitScript(() => { try { localStorage.setItem('analytics_consent', 'declined'); } catch (e) {} });
    await ctx.route(/^https?:\/\/(?!127\.0\.0\.1)/, route => route.abort());
    const page = await ctx.newPage();
    for (const p of pages()) {
      await page.goto(base + p, { waitUntil: 'load' });
      await page.evaluate(() => document.fonts.ready);
      for (const row of await page.evaluate(measure)) {
        count++;
        if (Math.abs(row.off) > MAX) {
          const key = `${row.name} "${row.text}"`;
          const prev = bad.get(key);
          if (!prev || Math.abs(row.off) > Math.abs(prev.off)) bad.set(key, { ...row, where: `${p} @${width}px` });
        }
      }
    }
    await ctx.close();
  }
  await browser.close(); server.close();
  if (!bad.size) { console.log(`All ${count} pill labels are centred (within ${MAX}px).`); return; }
  console.log(`${bad.size} pill label(s) off centre by more than ${MAX}px (+ is low, - is high):`);
  for (const [key, r] of bad) console.log(`  ${r.off > 0 ? '+' : ''}${r.off.toFixed(2)}px  ${key}  ${r.where}`);
  console.log('Fix: add the class to the "Pill labels: optical centring" section of css/style.css.');
  process.exitCode = 1;
})();
