#!/usr/bin/env python3
"""Permanent redirects for old page addresses, and a check that no page we want found shuts search engines out.

Cloudflare serves each page at its clean address (/about, /legal/) and sends
the old forms (/about.html, /legal/index.html, /legal) there with a temporary
307 redirect. Search engines treat 307 as "keep the old address", so _redirects
lists a permanent 301 for every page instead. Cloudflare applies _redirects
before it looks for a file.

  python3 scripts/redirects.py          rebuild _redirects
  python3 scripts/redirects.py --check  fail if _redirects is out of date

Both also fail if anything here tells search engines to leave a page out: a "noindex" tag, a rule in
_headers or robots.txt, a page that names another page as its main address, or a script that so much
as mentions such a tag (Google reads a page after its scripts have run). They fail as well if nobody
can tell: the sitemap cannot be read, or the file behind an address was not found. A script could
still build the word from pieces: check-search-tags.js opens every page in a real browser for that.
The files here are not the whole story: Cloudflare could add a header of its own. The weekly search watch in
the glasscase repository reads the live pages of all three sites for that.
Tested by scripts/test-redirects.py.

Run the plain command after adding, moving or deleting a page, then commit.
"""
import glob, os, re, sys
import xml.etree.ElementTree as ET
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


class Head(HTMLParser):
    """What a page tells search engines, however it is written: spaces, no quotes, capitals or a crawler's own name."""
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.robots, self.main, self.titles, self.code, self.files, self.inside = [], [], 0, [], [], False
        self.feed(text)
        self.close()

    def handle_data(self, data):
        if self.inside:
            self.code.append(data)

    def handle_endtag(self, tag):
        self.inside = self.inside and tag != 'script'

    def handle_starttag(self, tag, attrs):
        a = {}
        for k, v in attrs:
            a.setdefault(k, v or '')            # browsers keep the first of a repeated attribute
        name = a.get('name', '').strip().lower()
        self.code += [v for k, v in a.items() if k.startswith('on')]     # a script can sit in onload="..." too
        if tag == 'title':
            self.titles += 1
        elif tag == 'script':
            self.inside = True
            self.files += [a['src'].strip()] if a.get('src') else []
        elif tag == 'link' and 'canonical' in a.get('rel', '').lower().split():
            self.main.append(a.get('href', '').strip())
        elif tag == 'meta' and (name == 'robots' or re.fullmatch(r'[a-z-]*bot(-[a-z]+)?', name)):
            self.robots.append((name, a.get('content', '')))


def stay_out(words):
    """Do these words, from a robots tag or an X-Robots-Tag header, tell a search engine to leave a page out?"""
    words = re.sub(r'max-image-preview\s*:\s*none', '', words.lower())      # only about pictures
    return bool({'noindex', 'none', 'unavailable_after'} & set(re.split(r'[^a-z_]+', words)))


def code_that_shuts(code):
    """The words in a script that could shut a page once it has loaded. None of our scripts needs any of
    them, so one mention is enough to stop."""
    return sorted({w.lower() for w in re.findall(r'noindex|unavailable_after|x-robots-tag|googlebot|(?<=["\'`=])robots(?=["\'`\]])', code, re.I)})


def tags_that_shut(text, address=None):
    """What a page's code says that keeps it out: a robots tag, another page named as the main one, or a
    script in the page that mentions such a tag."""
    p = Head(text)
    return (['%s: %s' % t for t in p.robots if stay_out(t[1])]
            + ['main address: %s' % m for m in p.main if address and m != address]
            + ['a script in the page mentions "%s"' % w for w in code_that_shuts(' '.join(p.code))])


def is_page(text):
    """Every page has a title. Without one, this is not a page we can read, and its silence means nothing."""
    return Head(text).titles > 0


def addresses(text):
    """Every address in a sitemap. It is read as XML, so it does not matter how an address is written.
    Raises ValueError if anything in the file could hide a page from us."""
    ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ValueError('it is not sound XML (%s)' % e)
    if root.tag != ns + 'urlset':
        raise ValueError('it is not a sitemap of pages, it starts with %s' % root.tag)
    out = []
    for n, entry in enumerate(root, 1):
        found = [''.join(x.itertext()).strip() for x in entry.findall(ns + 'loc')]
        if entry.tag != ns + 'url' or len(found) != 1 or not re.fullmatch(r'https://[^/\s]+/\S*', found[0]):
            raise ValueError('entry %d does not give one https address: %s' % (n, found))
        out += found
    if not out:
        raise ValueError('it lists no addresses')
    if len({u.split('/')[2] for u in out}) > 1:
        raise ValueError('it lists more than one site')
    return out


def kept_off(text):
    """The lines of a robots.txt that keep every crawler, or Google's, off some part of a site."""
    out, names, ruled = [], [], False
    for line in text.splitlines():
        key, _, value = (x.strip() for x in line.split('#')[0].partition(':'))
        key = key.lower()
        if key == 'user-agent':
            names, ruled = ([] if ruled else names) + [value.lower()], False
        elif key in ('allow', 'disallow'):
            ruled = True
            if key == 'disallow' and value and any(n == '*' or n.startswith('googlebot') for n in names):
                out.append('%s for %s' % (line.strip(), ', '.join(names)))
    return out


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
    out, listed = [], []
    try:
        listed = addresses(read('sitemap.xml'))
        # The other checks (accessibility, dates, links, spacing) look for a plain <loc>address</loc>. A page
        # listed in any other way would be left out of every one of them, without a word
        if re.findall(r'<loc>([^<\s]+)</loc>', read('sitemap.xml')) != listed:
            out.append('sitemap.xml has an address the other checks would miss. Write each one plainly: <loc>address</loc>')
    except ValueError as e:
        out.append('sitemap.xml could not be read, so nothing could be checked: %s' % e)
    for loc in listed:
        path = re.sub(r'^https?://[^/]+/?', '', loc)
        tries = [f for f in (path, path + '.html', path + 'index.html', path.rstrip('/') + '/index.html') if f]
        f = next((f for f in tries if os.path.isfile(os.path.join(ROOT, f))), None)
        if not f:
            out.append('%s is in sitemap.xml, but the file behind it was not found, so nobody can say what it tells search engines' % loc)
        elif f.endswith('.html'):
            out += ['%s is in sitemap.xml, but %s says "%s"' % (loc, f, t) for t in tags_that_shut(read(f), loc)]
    for p in sorted(glob.glob(os.path.join(ROOT, '**', '*.js'), recursive=True)):
        rel = os.path.relpath(p, ROOT).replace(os.sep, '/')
        if not rel.startswith(('.', 'node_modules/', 'scripts/')):
            out += ['the script %s mentions "%s", and it runs on pages we want found' % (rel, w) for w in code_that_shuts(read(rel))]
    if os.path.exists(os.path.join(ROOT, 'robots.txt')):
        out += ['robots.txt keeps search engines off part of the site: %s' % x for x in kept_off(read('robots.txt'))]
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
