#!/usr/bin/env node
/*
  Reads the words on every page the way a browser builds them, and prints them as JSON.
  check-vocabulary.py and check-reading.py use it. It is the same file on jayspudvilas.com,
  glasscase.org and lightkey.org.

  Usage:   node scripts/page-text.js            every page in sitemap.xml plus 404.html
           node scripts/page-text.js legal      only pages whose address contains "legal"
  Needs:   Playwright with Chromium (npm i -g playwright && npx playwright install chromium)

  It serves this folder on a free local port and opens each page with scripts running, so it
  reads what the scripts add too: the menu, the footer, the cookie notice and the view switch.
  It reads text whether or not it is showing, so every fold, every state and territory view and
  every screen-reader label is included. For each block of text it records the box it sits in,
  the heading it sits under, the part of the page (main, nav, header, footer or notice) and the
  words, with a second copy that leaves out anything set as code. It also records every
  accessible name (aria-label, alt, title, placeholder) and every link to the glossary.

  On the glossary page it then tests the search for real: it types each term into the search
  box and checks that the term's own entry is showing, and presses each letter that has an entry.

  Last, it types into the same box the words the pages themselves use, and records which entries
  show. Two kinds of word are tried. Every word and phrase vocabulary.json sends to an entry
  (waived -> Fee waiver), where a page uses it. And every other form of a term, or of another
  word for it, that a page uses (appeals, dismissed, filing). check-vocabulary.py fails when the
  entry the reader needs is not among those showing. That an entry exists is not enough.
*/
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  try { ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright'))); }
  catch (e2) { console.error('Playwright is not installed. Run: npm i -g playwright && npx playwright install chromium'); process.exit(2); }
}
const ROOT = path.resolve(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.json': 'application/json', '.xml': 'application/xml', '.pdf': 'application/pdf' };
function fileFor(u) { const p = decodeURIComponent(u.split(/[?#]/)[0]); for (const c of [p, p + '.html', path.join(p, 'index.html')]) { const f = path.join(ROOT, c); if (f.startsWith(ROOT) && fs.existsSync(f) && fs.statSync(f).isFile()) return f; } return null; }
const only = process.argv.slice(2).find(a => !a.startsWith('--')) || '';
const sm = fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8');
const site = (sm.match(/<loc>https?:\/\/[^/]+/) || [''])[0].replace('<loc>', '');
const PAGES = [...sm.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1].replace(site, '') || '/').concat(['/404.html']).filter(p => (!/\.[a-z0-9]{2,5}$/i.test(p) || /\.html$/.test(p)) && p.includes(only));

function read() {
  // A block is the nearest box that starts on its own line: anything that is not laid out inline.
  // Text set side by side in separate boxes (a step number beside its title, a name beside its
  // phone number) must not run together into one word, so each box is read on its own.
  const SKIP = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'NOSCRIPT']);
  const SVGBLOCK = new Set(['text', 'title', 'desc']);
  const CODE = 'code, kbd, samp, pre, var';
  const shape = new WeakMap();
  const kind = el => {            // 'block', 'island' (an inline box that still needs a space round it) or 'inline'
    let k = shape.get(el); if (k) return k;
    if (el.namespaceURI === 'http://www.w3.org/2000/svg') k = SVGBLOCK.has(el.tagName) ? 'block' : el.tagName === 'tspan' ? 'island' : 'inline';
    else { const d = getComputedStyle(el).display; k = d === 'inline' || d === 'contents' ? 'inline' : /^inline-/.test(d) ? 'island' : 'block'; }
    shape.set(el, k); return k;
  };
  const blocks = [], index = new Map();
  let section = '', sectionId = '', h2 = '';
  const region = el => { const r = el.closest('nav, header, footer, main, [role="dialog"], [role="alertdialog"]'); if (!r) return 'page'; if (r.matches('main')) return 'main'; if (r.matches('nav')) return 'nav'; if (r.matches('footer')) return 'footer'; if (r.matches('header')) return r.closest('main') ? 'main' : 'header'; return 'notice'; };
  const record = b => {
    let rec = index.get(b);
    if (!rec) {
      const fold = b.closest('details'); const sum = fold && fold.querySelector('summary');
      rec = { tag: b.tagName.toLowerCase(), id: b.id || '', cls: (b.getAttribute('class') || '').trim(), section, sectionId, h2, region: region(b), fold: sum ? sum.textContent.replace(/\s+/g, ' ').trim() : '', cite: !!b.closest('[data-cite], cite'), text: '', prose: '', last: null };
      index.set(b, rec); blocks.push(rec);
    }
    return rec;
  };
  const home = node => { let b = node, island = null; while (b && b !== document.body) { const k = kind(b); if (k === 'block') break; if (k === 'island' && !island) island = b; b = b.parentElement; } return [b || document.body, island]; };
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
    acceptNode: n => n.nodeType === 1 && SKIP.has(n.tagName) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT });
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (n.nodeType === 1) {
      if (/^H[1-3]$/.test(n.tagName)) { section = n.textContent.replace(/\s+/g, ' ').trim(); sectionId = n.id || (n.closest('section[id]') || {}).id || ''; if (n.tagName !== 'H3') h2 = section; }
      if (n.tagName === 'BR' && n.parentElement) { const rec = index.get(home(n.parentElement)[0]); if (rec) { rec.text += ' '; rec.prose += ' '; } }
      continue;
    }
    const t = n.nodeValue.replace(/\u00ad/g, ''); if (!t.trim()) { const rec = index.get(home(n.parentElement)[0]); if (rec) { rec.text += ' '; rec.prose += ' '; } continue; }
    const [b, island] = home(n.parentElement);
    const rec = record(b);
    const gap = rec.text && island !== rec.last ? ' ' : '';
    rec.last = island;
    rec.text += gap + t;
    rec.prose += gap + (n.parentElement.closest(CODE) ? ' \u2063 ' : t);
  }
  for (const r of blocks) { r.text = r.text.replace(/\s+/g, ' ').trim(); r.prose = r.prose.replace(/\s+/g, ' ').trim(); delete r.last; }
  const names = [];
  for (const el of document.querySelectorAll('[aria-label], [alt], [title], [placeholder]')) {
    for (const a of ['aria-label', 'alt', 'title', 'placeholder']) { const v = el.getAttribute(a); if (v && v.trim()) names.push({ attr: a, tag: el.tagName.toLowerCase(), text: v.replace(/\u00ad/g, '').replace(/\s+/g, ' ').trim() }); }
  }
  const links = [...document.querySelectorAll('a[href]')].map(a => ({ href: a.getAttribute('href'), text: a.textContent.replace(/\s+/g, ' ').trim() })).filter(l => /glossary/.test(l.href) || /^#g-/.test(l.href));
  const abbr = [...document.querySelectorAll('abbr')].map(a => ({ text: a.textContent.trim(), title: a.getAttribute('title') || '' }));
  const ids = [...document.querySelectorAll('[id]')].map(e => e.id);
  return { title: document.title, lang: document.documentElement.lang, blocks: blocks.filter(r => r.text), names, links, abbr, ids };
}

async function glossary(page) {
  // Is each entry reachable through the search box and through its letter?
  return page.evaluate(async () => {
    const input = document.getElementById('gloss-q'); const out = { search: !!input, entries: [], unreachable: [], letters: [], notFirst: [] };
    const top = () => [...document.querySelectorAll('.gloss > div')].find(d => !d.hidden && !d.closest('[hidden]'));
    const name = d => d ? ((d.querySelector('dt') || {}).textContent || '').replace(/\s+/g, ' ').trim() : 'nothing';
    const entries = [...document.querySelectorAll('.gloss > div')];
    const fire = v => { input.value = v; input.dispatchEvent(new Event('input', { bubbles: true })); };
    const buttons = new Map([...document.querySelectorAll('.gloss-az button[data-letter]')].map(b => [b.getAttribute('data-letter'), b]));
    for (const e of entries) {
      const dt = e.querySelector('dt'), dd = e.querySelector('dd'); if (!dt) continue;
      const term = dt.textContent.replace(/\s+/g, ' ').trim(), letter = e.getAttribute('data-letter') || '';
      const rec = { id: dt.id || '', term, letter, also: (dt.getAttribute('data-also') || '').split('|').filter(Boolean), after: (dt.getAttribute('data-after') || '').split('|').filter(Boolean), section: (e.closest('section') || {}).id || '', text: dd ? dd.textContent.replace(/\s+/g, ' ').trim() : '', links: dd ? [...dd.querySelectorAll('a[href^="#"]')].map(a => a.getAttribute('href').slice(1)) : [] };
      out.entries.push(rec);
      if (input) {
        fire(term); if (e.hidden) out.unreachable.push({ term, how: 'typing its name in the search box' });
        else if (top() !== e) out.notFirst.push({ q: term, term, got: name(top()) });   // the heading a reader typed leads the results
        // and so does a word or phrase copied with the full stop that ended its sentence
        fire(term + '.'); if (top() !== e) out.notFirst.push({ q: term + '.', term, got: name(top()) });
        fire('');
        const b = buttons.get(letter);
        if (!b) out.unreachable.push({ term, how: 'the A to Z row has no button for ' + (letter || 'its letter') });
        else { b.click(); if (e.hidden) out.unreachable.push({ term, how: 'pressing the letter ' + letter }); (buttons.get('') || b).click(); }
      }
    }
    out.letters = [...buttons.keys()].filter(Boolean);
    // A search moves its results into one list. Cleared, every entry must be back where it was
    const now = [...document.querySelectorAll('.gloss > div')];
    out.order = now.length === entries.length && now.every((d, i) => d === entries[i]) ? 'kept' : 'changed';
    return out;
  });
}

// The other forms an English word is written in: appeal -> appeals, appealed, appealing
function endings(w) {
  const out = new Set([w + 's', w + 'ed', w + 'ing']);
  if (/(s|x|z|ch|sh)$/.test(w)) out.add(w + 'es');
  if (/[^aeiou]y$/.test(w)) { out.add(w.slice(0, -1) + 'ies'); out.add(w.slice(0, -1) + 'ied'); }
  if (/e$/.test(w)) { out.add(w + 'd'); out.add(w.slice(0, -1) + 'ing'); }
  return [...out];
}

async function searches(ctx, base, out) {
  // What a reader would type, taken from the pages, and the entry each should bring up
  const regFile = path.join(ROOT, 'vocabulary.json');
  const reg = fs.existsSync(regFile) ? JSON.parse(fs.readFileSync(regFile, 'utf8')) : {};
  const gp = out.glossary.page;
  const corpus = Object.entries(out.pages).filter(([p]) => p !== gp)
    .map(([, v]) => v.blocks.map(b => b.text).join(' \n ') + ' \n ' + v.names.map(n => n.text).join(' \n ')).join(' \n ');
  const used = (x, exact) => new RegExp('(?<![A-Za-z0-9])' + x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+') + '(?![A-Za-z0-9])', exact ? '' : 'i').test(corpus);
  const tests = new Map();
  const add = (q, id, why) => { if (!tests.has(q)) tests.set(q, { q, want: [], why }); const t = tests.get(q); if (!t.want.includes(id)) t.want.push(id); };
  for (const group of ['words', 'phrases']) for (const [name, spec] of Object.entries(reg[group] || {})) {
    if (spec.class !== 'B' || !spec.entry) continue;
    for (const gid of [].concat(spec.entry)) for (const w of [name].concat(spec.also || [])) if (used(w)) add(w, gid, 'vocabulary.json sends it to this entry');
  }
  for (const e of out.glossary.entries) {
    for (const name of [e.term.replace(/\s*\([^)]*\)/g, '').trim()].concat(e.also || [])) {
      if (!name || /,| and /.test(name)) continue;            // "A, AA and AAA" is a list, not one word with endings
      const caps = /^[A-Z0-9&.\-]+$/.test(name), words = name.split(/\s+/), last = words[words.length - 1];
      for (const v of (caps ? [last + 's'] : endings(last))) {
        const q = words.slice(0, -1).concat(v).join(' ');
        if (used(q, caps)) add(q, e.id, 'a page uses this form of the term');
      }
    }
  }
  const page = await ctx.newPage();
  await page.goto(base + gp, { waitUntil: 'load' });
  await page.waitForTimeout(250);
  const results = [];
  for (const t of tests.values()) {
    await page.fill('#gloss-q', t.q);                           // typed into the real box, as a reader would
    const shown = await page.evaluate(() => [...document.querySelectorAll('.gloss > div')].filter(d => !d.hidden && !d.closest('[hidden]')).map(d => (d.querySelector('dt') || {}).id || ''));
    results.push({ q: t.q, why: t.why, want: t.want, missing: t.want.filter(id => !shown.includes(id)), shown: shown.slice(0, 6), n: shown.length });
  }
  await page.close();
  return results;
}

// A table kept by hand, apart from vocabulary.json: what a reader might type, and the entry that must lead.
// The search words come from vocabulary.json, so a test built only from that file cannot see a word it lacks.
async function cases(ctx, base, out) {
  const file = path.join(ROOT, 'glossary-cases.json');
  if (!fs.existsSync(file)) return null;
  const list = JSON.parse(fs.readFileSync(file, 'utf8')).cases || [];
  const text = pg => { const v = out.pages[pg]; return v ? (v.blocks.map(b => b.text).join(' \n ') + ' \n ' + v.names.map(n => n.text).join(' \n ')).replace(/\s+/g, ' ') : null; };
  const page = await ctx.newPage();
  await page.goto(base + out.glossary.page, { waitUntil: 'load' });
  await page.waitForTimeout(250);
  const results = [];
  for (const c of list) {
    await page.fill('#gloss-q', c.q);
    const shown = await page.evaluate(() => [...document.querySelectorAll('.gloss > div')].filter(d => !d.hidden && !d.closest('[hidden]')).map(d => (d.querySelector('dt') || {}).id || ''));
    const wrong = [];
    if (c.none) { if (shown.length) wrong.push('should find nothing'); }
    else {
      if (c.first && shown[0] !== c.first) wrong.push('first');
      for (const id of c.also || []) if (!shown.includes(id)) wrong.push('missing ' + id);
      for (const id of c.not || []) if (shown.includes(id)) wrong.push('unwanted ' + id);
      if (c.only && shown.length !== 1 + (c.also || []).length) wrong.push('only');
    }
    let onPage = null;
    if (c.page) { const t = text(c.page); onPage = t !== null && t.toLowerCase().includes((c.phrase || c.q).toLowerCase()); }
    results.push({ q: c.q, first: c.first || null, also: c.also || [], page: c.page || null, onPage, shown: shown.slice(0, 8), n: shown.length, wrong });
  }
  await page.close();
  return results;
}

// A link to one entry and a search must not fight. Typing a search drops the old link from the address, so a
// copied or reloaded address does not jump back to it. Following a link to an entry the search is hiding shows it.
async function fragment(ctx, base, out) {
  const ids = out.glossary.entries.map(e => e.id).filter(Boolean);
  if (ids.length < 2) return null;
  const a = ids[0], b = ids[ids.length - 1], word = out.glossary.entries[0].term;
  const page = await ctx.newPage();
  await page.goto(base + out.glossary.page + '#' + b, { waitUntil: 'load' });
  await page.waitForTimeout(250);
  await page.fill('#gloss-q', word);
  const stale = await page.evaluate(() => location.hash);
  await page.evaluate(id => { location.hash = '#' + id; }, b);
  await page.waitForTimeout(150);
  const seen = await page.evaluate(id => { const t = document.getElementById(id); return !!t && !t.closest('[hidden]') && !(t.parentNode && t.parentNode.hidden); }, b);
  const typed = await page.evaluate(() => document.getElementById('gloss-q').value);
  await page.close();
  return { word, a, b, stale, seen, typed };
}

(async () => {
  const server = http.createServer((req, res) => { const f = fileFor(req.url); if (!f) { res.writeHead(404); return res.end(); } res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await ctx.route(u => !u.href.startsWith(base), r => r.abort());   // nothing leaves this machine
  const out = { site, pages: {}, glossary: null };
  for (const pg of PAGES) {
    const page = await ctx.newPage();
    await page.goto(base + pg, { waitUntil: 'load' });
    await page.waitForTimeout(250);
    out.pages[pg] = await page.evaluate(read);
    if (/^\/glossary/.test(pg)) out.glossary = Object.assign({ page: pg }, await glossary(page));
    await page.close();
  }
  if (out.glossary && out.glossary.search) out.glossary.searches = await searches(ctx, base, out);
  if (out.glossary && out.glossary.search) out.glossary.cases = await cases(ctx, base, out);
  if (out.glossary && out.glossary.search) out.glossary.fragment = await fragment(ctx, base, out);
  await browser.close(); server.close();
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(2); });
