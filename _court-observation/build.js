/*
  Builds the Court Observation Tool PDFs from _court-observation/templates.html:
    work/court-observation/court-observation-templates.pdf   both templates, 2 pages
    work/court-observation/observation-template.pdf          page 1
    work/court-observation/single-focus-template.pdf         page 2
  Usage: node _court-observation/build.js
  The underscore keeps the source folder off the published site.
*/
const path = require('path');
const fs = require('fs');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright')));
}

const ROOT = path.resolve(__dirname, '..');
const SRC = path.join(__dirname, 'templates.html');
const OUT = path.join(ROOT, 'work', 'court-observation');

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const jobs = [
    ['court-observation-templates.pdf', null],
    ['observation-template.pdf', 'single-focus'],
    ['single-focus-template.pdf', 'observation'],
  ];
  for (const [file, hide] of jobs) {
    await page.goto('file://' + SRC);
    if (hide) await page.evaluate(id => document.getElementById(id).remove(), hide);
    const title = hide === 'single-focus' ? 'The Observation Template (Court Observation Tool v1.1)'
      : hide === 'observation' ? 'The Single-Focus Template (Court Observation Tool v1.1)' : null;
    if (title) await page.evaluate(t => { document.title = t; }, title);
    await page.pdf({ path: path.join(OUT, file), preferCSSPageSize: true, printBackground: true, tagged: true, outline: true });
    console.log('Wrote work/court-observation/' + file);
  }
  await browser.close();
})();
