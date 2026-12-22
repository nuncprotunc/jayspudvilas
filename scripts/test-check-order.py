#!/usr/bin/env python3
"""check-order.py must fail on each kind of disorder, and pass the site as it stands.

Each case copies the site's pages, breaks one thing, and expects a message about that thing.
  python3 scripts/test-check-order.py
"""
import importlib.util, json, re, shutil, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
spec = importlib.util.spec_from_file_location('check_order', HERE / 'check-order.py')
order = importlib.util.module_from_spec(spec); spec.loader.exec_module(order)
host = (ROOT / 'CNAME').read_text().strip()
menu = json.loads((ROOT / 'site-order.json').read_text(encoding='utf-8'))['sites'][host]
SKIP = shutil.ignore_patterns('.git', 'node_modules', 'print', 'fonts', '*.png', '*.pdf', '*.jpg', '*.svg', '*.woff2', 'release', 'vendor')
results = []


def case(name, change, expect):
    with tempfile.TemporaryDirectory() as d:
        site = Path(d) / 'site'
        shutil.copytree(ROOT, site, ignore=SKIP)
        if change: change(site)
        bad, _ = order.check(site)
    ok = not bad if expect is None else any(re.search(expect, b) for b in bad)
    results.append(ok)
    print(('ok    ' if ok else 'WRONG ') + name + ('' if ok else f'\n        said: {bad[:3] or "nothing wrong"}'))


def edit(rel, f):
    def go(site):
        p = site / rel; s = p.read_text(encoding='utf-8'); t = f(s)
        if s == t: sys.exit(f'The test could not make its change in {rel}: the page has been written differently since. Update this test.')
        p.write_text(t, encoding='utf-8')
    return go


def swap(a, b):
    """Swap two pieces of text wherever they first appear, a before b."""
    def go(s):
        x, y = re.search(a, s, re.S), re.search(b, s, re.S)
        if not x or not y or x.end() > y.start(): return s
        return s[:x.start()] + y[0] + s[x.end():y.start()] + x[0] + s[y.end():]
    return go


js = 'js/components.js'
one, two = menu['menu'][0][0], menu['menu'][1][0]
A = lambda t: r'<a\b[^>]*>' + re.escape(t) + '</a>'
page = next(str(p.relative_to(ROOT)) for p in sorted(ROOT.rglob('*.html')) if 'nav-fallback' in p.read_text(encoding='utf-8') and p.name != '404.html' and 'template' not in str(p) and not p.relative_to(ROOT).parts[0].startswith('_'))

case('the site as it stands', None, None)
case('two header menu items swapped', edit(js, swap(A(one), A(two))), 'header menu is out of order')
case('a footer item under another name', edit(js, lambda s: s[:s.find('site-footer__cols')] + s[s.find('site-footer__cols'):].replace(f'>{two}<', '>Something else<', 1)), 'Everywhere else it is')
case('a footer item missing', edit(js, lambda s: s[:s.find('<h2>Site</h2>')] + re.sub(A(one), '', s[s.find('<h2>Site</h2>'):], count=1)), 'is missing')
case('two footer columns swapped', edit(js, lambda s: s.replace('<h2>Site</h2>', '<h2>#</h2>').replace('<h2>More</h2>', '<h2>Site</h2>').replace('<h2>#</h2>', '<h2>More</h2>')), 'footer columns is out of order')
case('the three sites in another order', edit(js, swap(r'<span>Jay Spudvilas</span>', r'<span>LightKey</span>')), 'three-sites strip')
case('the backup menu in another order', edit(page, swap(A(one), A(two))), 'backup menu is out of order')
case('no backup menu', edit(page, lambda s: re.sub(r'<noscript>\s*<nav.*?</noscript>', '', s, count=1, flags=re.S)), 'no backup menu')
case('the page-not-found list missing a page', edit('404.html', lambda s: s[:s.rfind('nf-links')] + re.sub(r'<li>\s*' + A(one) + r'\s*</li>|' + A(one), '', s[s.rfind('nf-links'):], count=1)), 'page-not-found list is missing')
legal = 'legal.html' if (ROOT / 'legal.html').exists() else 'legal/index.html'


def last_first(s):
    """Move the last link of the legal notice's jump menu to the front."""
    i = s.find('class="legal-toc'); i = i if i >= 0 else s.find('legal-toc"')
    j = min(k for k in (s.find('</nav>', i), s.find('</ol>', i), s.find('</ul>', i)) if k > 0)
    ids = re.findall(r'href="(#[^"]+)"', s[i:j]); turn = iter([ids[-1], *ids[:-1]])
    return s[:i] + re.sub(r'href="#[^"]+"', lambda m: f'href="{next(turn)}"', s[i:j]) + s[j:]


case('the legal notice\'s jump menu in another order', edit(legal, last_first), 'another order from the page')
if host == 'lightkey.org':
    card = lambda x: r'<a class="index__item" href="/pathways/' + x + r'/">.*?</a>'
    case('two guides swapped on the Pathways page', edit('pathways/index.html', swap(card('after-a-data-breach'), card('going-to-a-tribunal'))), 'list of guides is out of order')
    case('two guides swapped on the home page', edit('index.html', swap(card('making-an-foi-request'), card('challenging-an-foi-decision'))), 'list of guides is out of order')
    case('two guides swapped in the footer', edit(js, swap(A('After a Data Breach'), A('Going to a Tribunal'))), 'Pathways column is out of order')
    case('two guides swapped for search engines', edit('pathways/index.html', swap(r'"https://lightkey.org/pathways/making-an-foi-request/"', r'"https://lightkey.org/pathways/going-to-a-tribunal/"')), 'for search engines is out of order')
    case('a guide left off the home page', edit('index.html', lambda s: re.sub(card('after-a-data-breach'), '', s, count=1, flags=re.S)), 'no list here shows all')

    def new(site): (site / 'pathways/a-new-guide').mkdir(); (site / 'pathways/a-new-guide/index.html').write_text((site / 'pathways/index.html').read_text(encoding='utf-8'), encoding='utf-8')
    case('a new guide nobody put in the order', new, 'does not say where this guide goes')
if host == 'glasscase.org':
    tool = lambda x: r'<a class="index__item[^"]*" href="/' + x + r'">.*?</a>'
    case('two tools swapped on the Tools page', edit('tools.html', swap(tool('consideration-matrix'), tool('stress-mapper'))), 'list of tools is out of order')
if host != 'jayspudvilas.com':
    log = 'corrections.html' if host == 'glasscase.org' else 'corrections/index.html'
    case('an older correction moved to the top', edit(log, lambda s: s[:s.find('corr-log')] + re.sub(r'\d{1,2} December 2026', '1 January 2020', s[s.find('corr-log'):], count=1)), 'newest first')
else:
    case('an older work moved to the top', edit('work/index.html', lambda s: s[:s.find('"work-index')] + re.sub(r'datetime="[^"]*"', 'datetime="2020-01-01"', s[s.find('"work-index'):], count=1)), 'newest first')

if not all(results): sys.exit(f'{results.count(False)} of {len(results)} cases went wrong.')
print(f'All {len(results)} cases right.')
