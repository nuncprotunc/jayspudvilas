#!/usr/bin/env python3
"""Plants each mistake in a copy of a small site and makes sure redirects.py --check fails for that reason.

  python3 scripts/test-redirects.py
"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = '<!doctype html><html lang="en"><head><meta charset="utf-8">%s<title>T</title></head><body><p>noindex is a word on this page.</p></body></html>'
MAP = '<urlset>%s</urlset>'
HEADERS = '/*\n  X-Content-Type-Options: nosniff\nhttps://:host.example.workers.dev/*\n  X-Robots-Tag: noindex\n'


def site():
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'scripts')); os.makedirs(os.path.join(d, 'legal'))
    shutil.copy(os.path.join(HERE, 'redirects.py'), os.path.join(d, 'scripts'))
    put(d, 'index.html', PAGE % ''); put(d, 'about.html', PAGE % '<meta name="robots" content="index, follow, max-image-preview:large">')
    put(d, 'legal/index.html', PAGE % ''); put(d, '404.html', PAGE % '<meta name="robots" content="noindex">'); put(d, 'paper.pdf', '%PDF')
    put(d, 'sitemap.xml', MAP % ''.join('<url><loc>https://example.org%s</loc></url>' % p for p in ('/', '/about', '/legal/', '/paper.pdf')))
    put(d, '_headers', HEADERS)
    run(d)
    return d


def put(d, name, text):
    with open(os.path.join(d, name), 'w', encoding='utf-8') as f:
        f.write(text)


def run(d, *a):
    r = subprocess.run([sys.executable, os.path.join(d, 'scripts', 'redirects.py'), *a], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def tag(t): return lambda d: put(d, 'about.html', PAGE % t)
def header(t): return lambda d: put(d, '_headers', HEADERS + t)


BREAK = [  # what is planted, and the words the check must give
    ('a plain noindex tag', tag('<meta name="robots" content="noindex">'), 'about.html says "robots: noindex"'),
    ('spaces around the equals signs', tag('<meta name = "robots" content = "noindex">'), 'about.html says'),
    ('no quotation marks', tag('<meta name=robots content=noindex>'), 'about.html says'),
    ('capitals, single quotes and the content first', tag("<META CONTENT='NOINDEX, NOFOLLOW' NAME='ROBOTS'>"), 'about.html says'),
    ('a line break inside the tag', tag('<meta\n  name="robots"\n  content="nofollow,\n  noindex">'), 'about.html says'),
    ('letters written as codes', tag('<meta name="robots" content="no&#105;ndex">'), 'about.html says'),
    ("Google's crawler by name", tag('<meta name="googlebot" content="noindex">'), 'about.html says "googlebot: noindex"'),
    ('"none", which means the same', tag('<meta name="robots" content="none">'), 'about.html says "robots: none"'),
    ('a date to drop out on', tag('<meta name="robots" content="unavailable_after: 2027-01-01">'), 'about.html says'),
    ('a header for every page', header('/legal/*\n  X-Robots-Tag: noindex\n'), '_headers says "noindex" for /legal/*'),
    ('a header for one crawler, oddly spaced', header('/about\n\tx-robots-tag :  googlebot: noindex\n'), '_headers says'),
    ('an address with no file behind it', lambda d: os.remove(os.path.join(d, 'about.html')), 'the file behind it was not found'),
    ('an empty sitemap', lambda d: put(d, 'sitemap.xml', MAP % ''), 'lists no addresses'),
    ('a page at the address that must not exist', lambda d: put(d, 'page-not-found.html', PAGE % ''), 'would open it as an ordinary page'),
    ('a new page with no redirect yet', lambda d: put(d, 'new.html', PAGE % ''), '_redirects is out of date'),
]
FINE = [
    ('the site as it stands', lambda d: None),
    ('the word in a comment', tag('<!-- <meta name="robots" content="noindex"> -->')),
    ('the word in another tag', tag('<meta name="description" content="What noindex means">')),
    ('the workers.dev copies kept out', header('')),
]

fails = 0
for name, plant, want in BREAK:
    d = site(); plant(d); code, out = run(d, '--check'); ok = code == 1 and want in out
    print(('ok     caught: ' if ok else 'FAILED not caught: ') + name + ('' if ok else '\n' + out)); fails += not ok; shutil.rmtree(d)
for name, change in FINE:
    d = site(); change(d); code, out = run(d, '--check'); ok = code == 0
    print(('ok     left alone: ' if ok else 'FAILED wrongly stopped: ') + name + ('' if ok else '\n' + out)); fails += not ok; shutil.rmtree(d)
d = site(); r = open(os.path.join(d, '_redirects'), encoding='utf-8').read(); shutil.rmtree(d)
ok = all(l in r for l in ('/404 /page-not-found 200\n', '/404/ /page-not-found 200\n', '/404.html /page-not-found 200\n', '/about.html /about 301\n', '/legal /legal/ 301\n')) and ' / 301' in r and '/404 / 301' not in r
print(('ok     ' if ok else 'FAILED ') + 'the page-not-found addresses are not sent to the home page'); fails += not ok
if fails:
    sys.exit('\n%d test(s) failed.' % fails)
print('\nRedirect tests passed: %d mistakes caught, %d ordinary pages left alone.' % (len(BREAK), len(FINE)))
