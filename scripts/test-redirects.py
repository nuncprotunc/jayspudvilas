#!/usr/bin/env python3
"""Plants each mistake in a copy of a small site and makes sure redirects.py --check fails for that reason.

  python3 scripts/test-redirects.py
"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = '<!doctype html><html lang="en"><head><meta charset="utf-8">%s<title>T</title></head><body><p>noindex is a word on this page.</p></body></html>'
NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
MAP = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset ' + NS + '>%s</urlset>'
FOUR = ''.join('<url><loc>https://example.org%s</loc></url>' % p for p in ('/', '/about', '/legal/', '/paper.pdf'))
HEADERS = '/*\n  X-Content-Type-Options: nosniff\nhttps://:host.example.workers.dev/*\n  X-Robots-Tag: noindex\n'


def site():
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, 'scripts')); os.makedirs(os.path.join(d, 'legal'))
    shutil.copy(os.path.join(HERE, 'redirects.py'), os.path.join(d, 'scripts'))
    put(d, 'index.html', PAGE % ''); put(d, 'about.html', PAGE % '<meta name="robots" content="index, follow, max-image-preview:large">')
    put(d, 'legal/index.html', PAGE % ''); put(d, '404.html', PAGE % '<meta name="robots" content="noindex">'); put(d, 'paper.pdf', '%PDF')
    put(d, 'sitemap.xml', MAP % FOUR); put(d, 'robots.txt', 'User-agent: *\nAllow: /\n\nSitemap: https://example.org/sitemap.xml\n')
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
def robots(t): return lambda d: put(d, 'robots.txt', t)
def listed(t): return lambda d: put(d, 'sitemap.xml', t)
def hidden(t):          # the page is shut, and the sitemap writes its address in a way a simple search misses
    return lambda d: (put(d, 'about.html', PAGE % '<meta name="robots" content="noindex">'), put(d, 'sitemap.xml', t))
ABOUT = '<url><loc>https://example.org/about</loc></url>'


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
    ('a tag with other marks between its words', tag('<meta name="robots" content="nofollow;noindex">'), 'about.html says'),
    ('another page named as the main address', tag('<link rel="canonical" href="https://example.org/">'), 'about.html says "main address: https://example.org/"'),
    ('robots.txt keeping everyone off a page', robots('User-agent: *\nDisallow: /about\n'), 'robots.txt keeps search engines off part of the site: Disallow: /about'),
    ('robots.txt keeping Google off, in a group of two', robots('User-agent: *\nAllow: /\n\nUser-Agent: other\nuser-agent: Googlebot\n disallow : / # all\n'), 'robots.txt keeps'),
    # GPT got the first of these past the check on 28 December 2026
    ('a script in the page that adds the tag', tag('<script>const m = document.createElement("meta"); m.name = "robots"; m.content = "noindex"; document.head.append(m)</script>'), 'about.html says "a script in the page mentions "noindex""'),
    ('a script file that adds the tag', lambda d: put(d, 'site.js', "document.querySelector('meta[name=robots]').content = 'none';"), 'the script site.js mentions "robots"'),
    ('a script inside a tag', tag('<link rel="stylesheet" href="/a.css" onload="this.name=\'googlebot\'">'), 'about.html says "a script in the page mentions "googlebot""'),
    # and the first two of these past an earlier version, the same day
    ('a shut page listed with a prefix', hidden('<sm:urlset xmlns:sm="http://www.sitemaps.org/schemas/sitemap/0.9">%s</sm:urlset>' % FOUR.replace('<', '<sm:').replace('<sm:/', '</sm:')), 'about.html says "robots: noindex"'),
    ('a shut page listed inside CDATA', hidden(MAP % FOUR.replace(ABOUT, '<url><loc><![CDATA[https://example.org/about]]></loc></url>')), 'about.html says "robots: noindex"'),
    ('a shut page listed with letters as codes', hidden(MAP % FOUR.replace(ABOUT, '<url><loc>https://example.org/ab&#111;ut</loc></url>')), 'about.html says "robots: noindex"'),
    ('a shut page listed with a detail in the tag', hidden(MAP % FOUR.replace(ABOUT, '<url><loc xml:space="preserve">https://example.org/about</loc></url>')), 'about.html says "robots: noindex"'),
    ('an address the other checks would miss, on a page that is fine', listed(MAP % FOUR.replace(ABOUT, '<url><loc>\n https://example.org/about\n</loc></url>')), 'the other checks would miss'),
    ('an address in a comment', listed(MAP % (FOUR + '<!-- <loc>https://example.org/old</loc> -->')), 'the other checks would miss'),
    ('an entry with no address', listed(MAP % (FOUR + '<url><lastmod>2026-12-28</lastmod></url>')), 'entry 5 does not give one https address'),
    ('an entry with two', listed(MAP % (FOUR + '<url><loc>https://example.org/a</loc><loc>https://example.org/b</loc></url>')), 'entry 5 does not give one https address'),
    ('an address on another site', listed(MAP % (FOUR + '<url><loc>https://example.com/about</loc></url>')), 'more than one site'),
    ('a sitemap that lists other sitemaps', listed('<sitemapindex ' + NS + '><sitemap><loc>https://example.org/a.xml</loc></sitemap></sitemapindex>'), 'not a sitemap of pages'),
    ('a sitemap cut off half way', listed((MAP % FOUR)[:-30]), 'not sound XML'),
    ('an empty sitemap', lambda d: put(d, 'sitemap.xml', MAP % ''), 'lists no addresses'),
    ('a page at the address that must not exist', lambda d: put(d, 'page-not-found.html', PAGE % ''), 'would open it as an ordinary page'),
    ('a new page with no redirect yet', lambda d: put(d, 'new.html', PAGE % ''), '_redirects is out of date'),
]
FINE = [
    ('the site as it stands', lambda d: None),
    ('the word in a comment', tag('<!-- <meta name="robots" content="noindex"> -->')),
    ('the word in another tag', tag('<meta name="description" content="What noindex means">')),
    ('the workers.dev copies kept out', header('')),
    ('a script that has nothing to do with it', tag('<script>document.title = "Robots at work"; if (false) none();</script>')),
    ('a limit on pictures only', tag('<meta name="robots" content="index, max-image-preview:none">')),
    ('its own address as the main one', tag('<link rel="canonical" href="https://example.org/about">')),
    ('robots.txt keeping out crawlers that are not for search', robots('User-agent: GPTBot\nUser-agent: Google-Extended\nDisallow: /\n\nUser-agent: *\nDisallow:\n')),
    ('a picture listed beside a page', listed(MAP.replace(NS, NS + ' xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"') % (FOUR.replace(ABOUT, ABOUT[:-6] + '<image:image><image:loc>https://example.org/a.png</image:loc></image:image></url>')))),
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
