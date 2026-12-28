#!/usr/bin/env python3
"""Permanent redirects for old page addresses, and a check that no page we want found shuts search engines out.

Cloudflare serves each page at its clean address (/about, /legal/) and sends
the old forms (/about.html, /legal/index.html, /legal) there with a temporary
307 redirect. Search engines treat 307 as "keep the old address", so _redirects
lists a permanent 301 for every page instead. Cloudflare applies _redirects
before it looks for a file.

  python3 scripts/redirects.py          rebuild _redirects
  python3 scripts/redirects.py --check  fail if _redirects is out of date

Both also fail if a page in sitemap.xml, or a rule in _headers, tells search engines to leave it
out ("noindex"), or if nobody can tell because the file behind an address was not found. The files
here are not the whole story: Cloudflare could add a header of its own. The weekly search watch in
the glasscase repository reads the live pages of all three sites for that.
Tested by scripts/test-redirects.py.

Run the plain command after adding, moving or deleting a page, then commit.
"""
import glob, os, re, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {'404.html'}
# The page-not-found page has an address of its own. Opened directly, it answered 200, like an
# ordinary page, and it says "noindex". Search engines should get a real 404 there, not a trip to
# the home page (Google calls that a soft 404). Cloudflare has no setting for it. So these addresses
# are passed on, unseen by the visitor, to one that does not exist, and the answer is the same page
# with a 404. NOWHERE must never become a page.
NOWHERE = '/page-not-found'
NOT_FOUND = [(a, NOWHERE, 200) for a in ('/404', '/404/', '/404.html')]


class Robots(HTMLParser):
    """Every robots tag on a page, however it is written: spaces, no quotes, capitals or a crawler's own name."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.said = []

    def handle_starttag(self, tag, attrs):
        if tag != 'meta':
            return
        a = {}
        for k, v in attrs:
            a.setdefault(k, v or '')            # browsers keep the first of a repeated attribute
        name = a.get('name', '').strip().lower()
        if name == 'robots' or re.fullmatch(r'[a-z-]*bot(-[a-z]+)?', name):
            self.said.append((name, a.get('content', '')))


def stay_out(words):
    """Do these words, from a robots tag or an X-Robots-Tag header, tell a search engine to leave a page out?"""
    return bool({'noindex', 'none', 'unavailable_after'} & set(re.split(r'[\s,:]+', words.lower())))


def tags_that_shut(text):
    """The robots tags in a page's code that tell a search engine to leave it out."""
    p = Robots()
    p.feed(text)
    p.close()
    return ['%s: %s' % t for t in p.said if stay_out(t[1])]


def read(*name):
    with open(os.path.join(ROOT, *name), encoding='utf-8') as f:
        return f.read()


def pages():
    for p in sorted(glob.glob(os.path.join(ROOT, '**', '*.html'), recursive=True)):
        rel = os.path.relpath(p, ROOT).replace(os.sep, '/')
        if rel in SKIP or rel.startswith(('.', 'node_modules/', 'vendor/', 'src/', 'scripts/')):
            continue
        if any(part.startswith(('_', '.')) for part in rel.split('/')):
            continue
        if tags_that_shut(read(rel)):
            continue  # not for readers or search engines (404 page, authoring templates)
        yield rel


def build():
    rules = []
    for rel in pages():
        if rel == 'index.html':
            rules.append(('/index.html', '/', 301))
        elif rel.endswith('/index.html'):
            d = '/' + rel[:-len('index.html')]
            rules.append(('/' + rel, d, 301))
            rules.append((d.rstrip('/'), d, 301))
        else:
            rules.append(('/' + rel, '/' + rel[:-len('.html')], 301))
    lines = ['# Built by scripts/redirects.py; do not edit by hand.',
             '# Old page addresses go permanently (301) to the clean address.']
    lines += ['%s %s %d' % r for r in rules]
    if os.path.exists(os.path.join(ROOT, '404.html')):
        lines += ["# The page-not-found page's own addresses answer with that page and a real 404."]
        lines += ['%s %s %d' % r for r in NOT_FOUND]
    return '\n'.join(lines) + '\n'


def shut_out():
    """What tells search engines to leave us out, and every address nobody could check."""
    out = []
    listed = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', read('sitemap.xml'))
    if not listed:
        out.append('sitemap.xml lists no addresses, so nothing could be checked')
    for loc in listed:
        path = re.sub(r'^https?://[^/]+/?', '', loc)
        tries = [f for f in (path, path + '.html', path + 'index.html', path.rstrip('/') + '/index.html') if f]
        f = next((f for f in tries if os.path.isfile(os.path.join(ROOT, f))), None)
        if not f:
            out.append('%s is in sitemap.xml, but the file behind it was not found, so nobody can say what it tells search engines' % loc)
        elif f.endswith('.html'):
            out += ['%s is in sitemap.xml, but %s says "%s"' % (loc, f, t) for t in tags_that_shut(read(f))]
    where = ''
    for line in read('_headers').splitlines():
        if line[:1] not in ('', ' ', '\t', '#'):
            where = line.strip()
        else:
            m = re.match(r'\s+X-Robots-Tag\s*:(.*)$', line, re.I)
            if m and stay_out(m.group(1)) and '.workers.dev/' not in where:      # only the workers.dev copies may
                out.append('_headers says "%s" for %s' % (m.group(1).strip(), where))
    for f in (NOWHERE[1:], NOWHERE[1:] + '.html', NOWHERE[1:] + '/index.html'):
        if os.path.exists(os.path.join(ROOT, f)):
            out.append('%s exists, so the page-not-found addresses would open it as an ordinary page' % f)
    return out


def main():
    bad = shut_out()
    if bad:
        print('Something we want found is shut out of search engines, or could not be checked:')
        print('\n'.join('  ' + b for b in bad))
        sys.exit(1)
    want = build()
    out = os.path.join(ROOT, '_redirects')
    have = read('_redirects') if os.path.exists(out) else ''
    if '--check' in sys.argv:
        if want != have:
            print('_redirects is out of date.\n\nRun python3 scripts/redirects.py to rebuild it, then commit.')
            sys.exit(1)
        print('Redirects: _redirects is up to date, and nothing in the sitemap tells search engines to stay away.')
    elif want != have:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(want)
        print('updated _redirects')


if __name__ == '__main__':
    main()
