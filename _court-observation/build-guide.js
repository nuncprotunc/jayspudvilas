/*
  Prints the Court Observation Tool page (/work/court-observation/) as a guide PDF
  for the Zenodo deposit. The fill-in templates are left out: they are the separate
  template PDFs. Serve the site first (for example on http://localhost:4124).
  Usage: node _court-observation/build-guide.js [output.pdf] [base URL]
*/
const path = require('path');
let chromium;
try { ({ chromium } = require('playwright')); } catch (e) {
  ({ chromium } = require(path.join(require('child_process').execSync('npm root -g').toString().trim(), 'playwright')));
}

const OUT = process.argv[2] || path.resolve('court-observation-guide.pdf');
const BASE = (process.argv[3] || 'http://localhost:4124').replace(/\/$/, '');

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1100, height: 900 } });
  // Decline analytics so the consent banner does not print
  await page.addInitScript(() => { try { localStorage.setItem('analytics_consent', 'declined'); } catch (e) {} });
  await page.goto(BASE + '/work/court-observation/', { waitUntil: 'networkidle' });
  await page.addStyleTag({ content: '@media print { .site-header, .site-footer, #cg-banner, .skip-link { display: none !important; } body { padding: 0 !important; } .page-head { padding-top: 0 !important; } }' });
  await page.evaluate(() => { document.title = 'Court Observation Tool: Guide (v1.1)'; });
  await page.pdf({
    path: OUT,
    format: 'A4',
    margin: { top: '16mm', bottom: '18mm', left: '14mm', right: '14mm' },
    printBackground: true,
    scale: 0.85,
    tagged: true,
    outline: true,
    displayHeaderFooter: true,
    headerTemplate: '<span></span>',
    footerTemplate: '<div style="width:100%;font:8px Arial,sans-serif;color:#444;padding:0 14mm;display:flex;justify-content:space-between"><span>Jay Spudvilas, Court Observation Tool v1.1. CC BY-NC-SA 4.0. DOI 10.5281/zenodo.18659536</span><span><span class="pageNumber"></span> of <span class="totalPages"></span></span></div>',
  });
  console.log('Wrote ' + OUT);
  await browser.close();
})();
