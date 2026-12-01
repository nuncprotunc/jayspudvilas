#!/usr/bin/env node
/*
  Builds /cv/jayden-spudvilas-powell-cv.pdf from _cv/cv.html.

  Usage:  node _cv/build.js
  Needs:  Playwright with Chromium (npm i -g playwright && npx playwright install chromium)

  It serves the repository on a free local port (so the page can load
  /fonts/fonts.css), prints _cv/cv.html to an A4 PDF with Chrome, and
  reports the page count. The CV should stay at two pages.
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
const OUT = path.join(ROOT, 'cv', 'jayden-spudvilas-powell-cv.pdf');
const TYPES = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.woff2': 'font/woff2', '.svg': 'image/svg+xml' };

const server = http.createServer((req, res) => {
  const p = decodeURIComponent(req.url.split(/[?#]/)[0]);
  const f = path.join(ROOT, p);
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || !fs.statSync(f).isFile()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
});

server.listen(0, '127.0.0.1', async () => {
  const port = server.address().port;
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(`http://127.0.0.1:${port}/_cv/cv.html`, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.pdf({ path: OUT, preferCSSPageSize: true, printBackground: true, tagged: true, outline: true });
  await browser.close();
  server.close();
  const pages = (fs.readFileSync(OUT, 'latin1').match(/\/Type\s*\/Page[^s]/g) || []).length;
  console.log(`Wrote ${path.relative(ROOT, OUT)} (${pages} page${pages === 1 ? '' : 's'})`);
  if (pages !== 2) console.log('Note: the CV is designed for two pages.');
});
