#!/usr/bin/env node
/* Printing leaves the screen alone, and paper is the same from either theme.

     node scripts/check-print-theme.js            every page
     node scripts/check-print-theme.js pathways   only pages whose address holds "pathways"

   Written on 30 December 2026, after Jay found that a page in the dark theme turned light behind
   the print dialog. A script had been switching the theme off for as long as the page printed.
   Looking at all three sites then found the opposite fault too: dark-theme colours left on paper,
   in places as black words on a dark panel.

   For every page, in a real browser (Chromium, as Chrome and Edge are):

   1. The screen. The page is opened in the dark theme. Printing is started the two ways a reader
      can start it: from the browser (the "beforeprint" event) and from each print button on the
      page, with the print dialog itself stubbed out. While the dialog would be open, every part of
      the page that was there before must have the colours it had, and the page must still say it
      is dark. The same again once printing has ended.
   2. Paper. The page is laid out for paper twice, from the dark theme and from the light one, with
      no print event reaching the page, so only the stylesheets can act. Every part of the page
      must come out in the same colours both times, and shown or hidden both times.

   What it cannot see: Safari and the browsers on iPhone and iPad (WebKit).

   Served from this folder; nothing is fetched from the network. Needs Playwright. */
'use strict';
const fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright')));
}
const root = path.join(__dirname, '..');
const ORIGIN = 'https://jayspudvilas.com';            // served from this folder
const THEME_KEY = 'js-theme';            // where the site keeps the reader's choice of theme
/* Pages let off the paper test, each with its reason. Keep this short. */
const PAPER_EXCEPT = {};
const only = process.argv[2] || '';
const types = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript', '.svg': 'image/svg+xml',
  '.woff2': 'font/woff2', '.woff': 'font/woff', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp',
  '.ico': 'image/x-icon', '.pdf': 'application/pdf', '.xml': 'application/xml', '.txt': 'text/plain', '.webmanifest': 'application/manifest+json' };

function pages() {
  const out = [];
  (function walk(dir) {
    for (const name of fs.readdirSync(path.join(root, dir))) {
      if (/^(\.|_|node_modules$|print$|scripts$|tests?$|templates?$)/.test(name)) continue;
      const rel = dir ? dir + '/' + name : name, full = path.join(root, rel);
      if (fs.statSync(full).isDirectory()) walk(rel);
      else if (name.endsWith('.html')) out.push(rel === 'index.html' ? '/' : rel.endsWith('/index.html') ? '/' + rel.slice(0, -10) : '/' + rel);
    }
  })('');
  return out.sort().filter(p => p.includes(only));
}
async function serve(ctx) {
  await ctx.route('**/*', route => {
    const u = new URL(route.request().url());
    if (u.origin !== ORIGIN) return route.abort();
    const p = decodeURIComponent(u.pathname);
    let file = path.join(root, p);
    if (p.endsWith('/')) file = path.join(file, 'index.html');
    else if (!path.extname(p) && fs.existsSync(file + '.html')) file += '.html';
    if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return route.fulfill({ status: 404, body: 'not found' });
    route.fulfill({ status: 200, contentType: types[path.extname(file)] || 'application/octet-stream', body: fs.readFileSync(file) });
  });
}
/* In the page: the colours of every part, as a reader would see them. */
function colours() {
  const name = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.getAttribute('class') ? '.' + String(e.getAttribute('class')).trim().split(/\s+/).slice(0, 3).join('.') : '');
  const svg = e => e instanceof SVGElement;
  const one = e => {
    const cs = getComputedStyle(e), r = e.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0) || cs.display === 'none' || cs.visibility === 'hidden') return null;
    const o = { ink: cs.color, ground: cs.backgroundColor, picture: cs.backgroundImage === 'none' ? '' : cs.backgroundImage, shadow: cs.boxShadow === 'none' ? '' : cs.boxShadow };
    for (const side of ['Top', 'Right', 'Bottom', 'Left']) if (parseFloat(cs['border' + side + 'Width']) > 0 && cs['border' + side + 'Style'] !== 'none') o['edge' + side] = cs['border' + side + 'Color'];
    if (parseFloat(cs.outlineWidth) > 0 && cs.outlineStyle !== 'none') o.outline = cs.outlineColor;
    if (cs.textDecorationLine !== 'none') o.underline = cs.textDecorationColor;
    if (svg(e)) { o.fill = cs.fill; o.stroke = cs.stroke; }
    for (const ps of ['::before', '::after']) {
      const c = getComputedStyle(e, ps);
      if (c.content && c.content !== 'none' && c.display !== 'none') o[ps] = c.color + ' on ' + c.backgroundColor + (c.borderTopStyle !== 'none' && parseFloat(c.borderTopWidth) > 0 ? ' edge ' + c.borderTopColor : '');
    }
    return o;
  };
  const all = [...document.querySelectorAll('*')].filter(e => !/^(script|style|meta|link|title|head|template|noscript)$/i.test(e.tagName));
  return { scheme: getComputedStyle(document.documentElement).colorScheme, parts: all.map(e => ({ name: name(e), parent: e.parentElement ? name(e.parentElement) : '', seen: one(e) })) };
}
function compare(a, b, sayA, sayB) {
  const out = [];
  if (a.scheme !== b.scheme) out.push(`the page's colour scheme is "${a.scheme}" ${sayA} and "${b.scheme}" ${sayB}`);
  if (a.parts.length !== b.parts.length) { out.push(`the page has ${a.parts.length} parts ${sayA} and ${b.parts.length} ${sayB}`); return out; }
  let n = 0; const seen = new Set();
  for (let i = 0; i < a.parts.length; i++) {
    const x = a.parts[i].seen, y = b.parts[i].seen;
    if (JSON.stringify(x) === JSON.stringify(y)) continue;
    n++;
    let what;
    if (!x || !y) what = x ? `shown ${sayA}, hidden ${sayB}` : `hidden ${sayA}, shown ${sayB}`;
    else what = Object.keys({ ...x, ...y }).filter(k => x[k] !== y[k]).map(k => `${k}: ${x[k] || 'none'} ${sayA}, ${y[k] || 'none'} ${sayB}`).join('; ');
    const key = a.parts[i].name + what;
    if (!seen.has(key) && seen.size < 6) { seen.add(key); out.push(`${a.parts[i].name} (in ${a.parts[i].parent}): ${what}`); }
  }
  if (n > seen.size) out.push(`and ${n - seen.size} more part(s)`);
  return out;
}

(async () => {
  const browser = await chromium.launch();
  let failed = 0, looked = 0, buttonsPressed = 0;
  for (const p of pages()) {
    const faults = [];
    // --- 1. the screen, while the page prints --------------------------------------------------
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce', colorScheme: 'dark' });
    await ctx.addInitScript(k => {
      try { localStorage.setItem(k, 'dark'); } catch (e) {}
      window.__printed = 0; window.print = function () { window.__printed++; };
    }, THEME_KEY);
    await serve(ctx);
    const page = await ctx.newPage();
    await page.goto(ORIGIN + p, { waitUntil: 'load' });
    await page.waitForTimeout(500);
    await page.evaluate(`window.__colours = ${colours.toString()}`);
    // remember each part as an object, so parts added or moved while printing do not shift the comparison
    const remember = () => page.evaluate(() => { const c = window.__colours(); window.__parts = [...document.querySelectorAll('*')].filter(e => !/^(script|style|meta|link|title|head|template|noscript)$/i.test(e.tagName)); window.__before = c; return { scheme: c.scheme, theme: document.documentElement.getAttribute('data-theme'), ground: getComputedStyle(document.body).backgroundColor }; });
    const changed = () => page.evaluate(() => {
      const c = window.__colours(), now = [...document.querySelectorAll('*')].filter(e => !/^(script|style|meta|link|title|head|template|noscript)$/i.test(e.tagName));
      const at = new Map(now.map((e, i) => [e, i])), out = [];
      if (c.scheme !== window.__before.scheme) out.push(`the page's colour scheme went from "${window.__before.scheme}" to "${c.scheme}"`);
      let n = 0;
      window.__parts.forEach((e, i) => {
        const was = window.__before.parts[i].seen, j = at.get(e), is = j === undefined ? null : c.parts[j].seen;
        if (!was || !is) return;                       // a part that was hidden, or is now: layout, not colour
        const diff = Object.keys({ ...was, ...is }).filter(k => was[k] !== is[k]);
        if (!diff.length) return;
        if (n++ < 4) out.push(`${window.__before.parts[i].name}: ` + diff.map(k => `${k} ${was[k] || 'none'} became ${is[k] || 'none'}`).join('; '));
      });
      if (n > 4) out.push(`and ${n - 4} more part(s)`);
      return { out, theme: document.documentElement.getAttribute('data-theme'), ground: getComputedStyle(document.body).backgroundColor };
    });
    const held = await page.evaluate(() => [...document.querySelectorAll('iframe[src]')].map(f => { try { return new URL(f.getAttribute('src'), location.href).pathname; } catch (e) { return ''; } }).filter(Boolean));
    const start = await remember();
    await page.evaluate(() => window.dispatchEvent(new Event('beforeprint')));
    await page.waitForTimeout(150);
    let now = await changed();
    if (now.out.length || now.theme !== start.theme) faults.push({ when: 'on the screen, when printing starts from the browser', what: (now.theme !== start.theme ? [`the page's theme went from ${start.theme || 'the default'} to ${now.theme || 'the default'}`] : []).concat(now.out) });
    await page.evaluate(() => window.dispatchEvent(new Event('afterprint')));
    await page.waitForTimeout(150);
    now = await changed();
    if (now.out.length || now.theme !== start.theme) faults.push({ when: 'on the screen, after printing has ended', what: (now.theme !== start.theme ? [`the page's theme is ${now.theme || 'the default'}, not ${start.theme || 'the default'}`] : []).concat(now.out) });
    const buttons = await page.evaluate(() => [...document.querySelectorAll('button, [role="button"], [data-lk-print]')]
      .filter(b => /print/i.test(b.textContent + ' ' + (b.getAttribute('title') || '') + ' ' + [...b.attributes].map(a => a.name + '=' + a.value).join(' ')) && b.offsetParent !== null && !b.disabled)
      .map((b, i) => { b.setAttribute('data-print-check', i); return { i, text: b.textContent.trim().replace(/\s+/g, ' ').slice(0, 40) }; }));
    for (const b of buttons) {
      const btn = page.locator(`[data-print-check="${b.i}"]`);
      await btn.focus().catch(() => {});
      await page.waitForTimeout(100);
      const s = await remember();
      const before = await page.evaluate(() => window.__printed);
      await btn.evaluate(el => el.click());
      await page.waitForTimeout(300);
      const printed = await page.evaluate(() => window.__printed > 0 ? window.__printed : 0).catch(() => -1);
      if (printed < 0) break;                           // the button opened another address (Safari's ready-made PDF)
      if (printed <= before) continue;                  // the button did not print (it asked for something first)
      buttonsPressed++;
      now = await changed();
      if (now.out.length || now.theme !== s.theme) faults.push({ when: `on the screen, with the print dialog open after "${b.text}"`, what: (now.theme !== s.theme ? [`the page's theme went from ${s.theme || 'the default'} to ${now.theme || 'the default'}`] : []).concat(now.out) });
      await page.evaluate(() => window.dispatchEvent(new Event('afterprint')));
      await page.waitForTimeout(150);
      now = await changed();
      if (now.theme !== s.theme || now.ground !== s.ground) faults.push({ when: `on the screen, after printing with "${b.text}" has ended`, what: [`the page's theme is ${now.theme || 'the default'} on ${now.ground}; it was ${s.theme || 'the default'} on ${s.ground}`] });
    }
    await ctx.close();
    // --- 2. paper, by the stylesheets alone: the dark theme against the light one ---------------
    const except = PAPER_EXCEPT[p];
    if (!except) {
      const paper = {};
      for (const theme of ['dark', 'light']) {
        const c2 = await browser.newContext({ viewport: { width: 1123, height: 794 }, reducedMotion: 'reduce', colorScheme: theme });
        await c2.addInitScript(([k, t]) => {
          try { localStorage.setItem(k, t); } catch (e) {}
          const add = EventTarget.prototype.addEventListener;
          EventTarget.prototype.addEventListener = function (type, fn, o) { if (type === 'beforeprint' || type === 'afterprint') return; return add.call(this, type, fn, o); };
          const mm = window.matchMedia.bind(window);
          window.matchMedia = function (q) { const m = mm(q); if (/print/.test(q)) { m.addEventListener = function () {}; m.addListener = function () {}; } return m; };
        }, [THEME_KEY, theme]);
        await serve(c2);
        const pg = await c2.newPage();
        await pg.goto(ORIGIN + p, { waitUntil: 'load' });
        await pg.waitForTimeout(400);
        await pg.emulateMedia({ media: 'print' });
        await pg.waitForTimeout(250);
        paper[theme] = await pg.evaluate(`(${colours.toString()})()`);
        await c2.close();
      }
      const d = compare(paper.dark, paper.light, 'from the dark theme', 'from the light theme');
      if (d.length) faults.push({ when: 'on paper', what: d });
    }
    looked++;
    const framed = [...new Set(held.map(h => /\.[a-z0-9]+$|\/$/i.test(h) ? h : h + '.html'))].filter(h => PAPER_EXCEPT[h]);
    if (faults.length) {
      failed++;
      console.log(`FAIL  ${p}`);
      for (const f of faults) { console.log(`      ${f.when}:`); for (const w of f.what) console.log(`        - ${w}`); }
    } else console.log(`ok    ${p}${except ? '   (paper not compared: ' + except + ')' : ''}${framed.length ? '   (it shows ' + framed.join(', ') + ' in a frame: that part is not compared)' : ''}`);
  }
  await browser.close();
  if (!looked) { console.log('No pages looked at.'); process.exit(1); }
  if (failed) { console.log(`\nPrinting changes what the reader sees, or paper depends on the theme, on ${failed} of ${looked} pages.`); process.exit(1); }
  console.log(`\nPrint and theme passed: ${looked} pages keep their screen while printing (${buttonsPressed} print buttons pressed), and print the same from the dark theme as from the light one.`);
})().catch(e => { console.error(e); process.exit(1); });
