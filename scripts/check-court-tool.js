#!/usr/bin/env node
/*
  Checks that clearing notes in the Court Observation Tool does what the privacy notice says.

  Usage:   node scripts/check-court-tool.js
  Needs:   Playwright with Chromium (npm i -g playwright && npx playwright install chromium)

  It serves this folder on a free local port, opens the tool in a fresh, empty browser profile
  and types made-up notes. It never reads anyone's real notes. It checks that:
    - typing saves the notes in this browser (localStorage);
    - "Clear this template" removes the saved copy, and offers Undo and "Clear for good";
    - "Clear for good" removes Undo, and nothing is saved again;
    - Undo puts the notes back and saves them again;
    - typing after a clear drops the Undo copy.
*/
const http = require('http'), fs = require('fs'), path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) { ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright'))); }
const ROOT = path.resolve(__dirname, '..');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.png': 'image/png', '.woff2': 'font/woff2', '.json': 'application/json' };
function fileFor(u) { const p = decodeURIComponent(u.split(/[?#]/)[0]); for (const c of [p, p + '.html', path.join(p, 'index.html')]) { const f = path.join(ROOT, c); if (f.startsWith(ROOT) && fs.existsSync(f) && fs.statSync(f).isFile()) return f; } return null; }
(async () => {
  const server = http.createServer((req, res) => { const f = fileFor(req.url); if (!f) { res.writeHead(404); return res.end(); } res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res); });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  const browser = await chromium.launch(); const ctx = await browser.newContext(); const page = await ctx.newPage();
  await ctx.addInitScript(() => { try { localStorage.setItem('analytics_consent', 'declined'); } catch (e) {} });
  await page.goto('http://127.0.0.1:' + server.address().port + '/work/court-observation/'); await page.waitForLoadState('networkidle');
  const fails = []; const ok = (cond, what) => { if (!cond) fails.push(what); };
  const form = page.locator('form[data-cot="observation"]');
  const field = form.locator('textarea, input[type="text"]').first();
  const saved = () => page.evaluate(() => localStorage.getItem('js-cot-observation'));
  const shown = sel => form.locator(sel).isVisible();
  await field.fill('MADE-UP TEST NOTE one'); await page.waitForTimeout(800);
  ok((await saved() || '').includes('MADE-UP TEST NOTE one'), 'typing did not save the notes in this browser');
  await form.locator('[data-cot-clear]').click();
  ok(await saved() === null, 'Clear this template left a saved copy in the browser');
  ok(await field.inputValue() === '', 'Clear this template left words in the field');
  ok(await shown('[data-cot-undo]'), 'Undo was not offered after a clear');
  ok(await shown('[data-cot-forget]'), '"Clear for good" was not offered after a clear');
  await form.locator('[data-cot-forget]').click();
  ok(!(await shown('[data-cot-undo]')), 'Undo is still offered after Clear for good');
  ok(!(await shown('[data-cot-forget]')), '"Clear for good" is still shown after it was used');
  ok(await saved() === null, 'something was saved again after Clear for good');
  await field.fill('MADE-UP TEST NOTE two'); await page.waitForTimeout(800);
  await form.locator('[data-cot-clear]').click();
  await form.locator('[data-cot-undo]').click(); await page.waitForTimeout(200);
  ok(await field.inputValue() === 'MADE-UP TEST NOTE two', 'Undo did not put the notes back');
  ok((await saved() || '').includes('MADE-UP TEST NOTE two'), 'Undo did not save the notes again');
  ok(!(await shown('[data-cot-forget]')), '"Clear for good" is still shown after Undo');
  await form.locator('[data-cot-clear]').click();
  await field.type('x');
  ok(!(await shown('[data-cot-undo]')), 'typing after a clear did not drop Undo');
  await page.reload(); await page.waitForLoadState('networkidle');
  ok(!(await page.locator('form[data-cot="observation"] [data-cot-undo]').isVisible()), 'Undo is offered after the page was reloaded');
  await browser.close(); server.close();
  if (fails.length) { console.error('Court Observation Tool: ' + fails.length + ' problem(s).\n' + fails.map(f => '  ' + f).join('\n')); process.exit(1); }
  console.log('Court Observation Tool passed: clearing removes the saved copy, Undo restores it while the page is open, and Clear for good, typing or a reload remove Undo (made-up notes, empty browser profile).');
})();
