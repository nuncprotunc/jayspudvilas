#!/usr/bin/env python3
"""Permanent redirects for old page addresses.

Cloudflare serves each page at its clean address (/about, /legal/) and sends
the old forms (/about.html, /legal/index.html, /legal) there with a temporary
307 redirect. Search engines treat 307 as "keep the old address", so _redirects
lists a permanent 301 for every page instead. Cloudflare applies _redirects
before it looks for a file.

  python3 scripts/redirects.py          rebuild _redirects
  python3 scripts/redirects.py --check  fail if _redirects is out of date

Both also fail if a page we want found tells search engines to leave it out ("noindex").

Run the plain command after adding, moving or deleting a page, then commit.
"""
import glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, '_redirects')
SKIP = {'404.html'}
NOINDEX = re.compile(r'<meta name="robots" content="[^"]*noindex')
# The page-not-found page has an address of its own. Opened directly, it answered as an ordinary page
# that says "noindex", and Google emailed about it as if a page had been shut out (27 December 2026).
# Nobody needs that address, so it goes home. A wrong address still gets the page, with a 404.
NOT_FOUND = [(a, '/') for a in ('/404', '/404/', '/404.html')]
SHUT = re.compile(r'<meta\b(?=[^>]*\bname=["\'](?:robots|googlebot)["\'])[^>]*\bcontent=["\'][^"\']*\b(?:noindex|none)\b', re.I)

def pages():
    for p in sorted(glob.glob(os.path.join(ROOT, '**', '*.html'), recursive=True)):
        rel = os.path.relpath(p, ROOT).replace(os.sep, '/')
        if rel in SKIP or rel.startswith(('.', 'node_modules/', 'vendor/', 'src/', 'scripts/')):
            continue
        if any(part.startswith(('_', '.')) for part in rel.split('/')):
            continue
        if NOINDEX.search(open(p, encoding='utf-8').read(4000)):
            continue  # not for readers or search engines (404 page, authoring templates)
        yield rel

def build():
    rules = []
    for rel in pages():
        if rel == 'index.html':
            rules.append(('/index.html', '/'))
        elif rel.endswith('/index.html'):
            d = '/' + rel[:-len('index.html')]
            rules.append(('/' + rel, d))
            rules.append((d.rstrip('/'), d))
        else:
            rules.append(('/' + rel, '/' + rel[:-len('.html')]))
    if os.path.exists(os.path.join(ROOT, '404.html')):
        rules += NOT_FOUND
    lines = ['# Built by scripts/redirects.py; do not edit by hand.',
             '# Old page addresses go permanently (301) to the clean address.']
    lines += ['%s %s 301' % r for r in rules]
    return '\n'.join(lines) + '\n'

def shut_out():
    """Pages in sitemap.xml, and rules in _headers, that tell search engines to leave us out."""
    read = lambda name: open(os.path.join(ROOT, name), encoding='utf-8').read()
    out = []
    for loc in re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', read('sitemap.xml')):
        path = re.sub(r'^https?://[^/]+/', '', loc)
        for f in (path + '.html', path + 'index.html', path.rstrip('/') + '/index.html'):
            if os.path.isfile(os.path.join(ROOT, f)):
                if SHUT.search(read(f)):
                    out.append('%s is in sitemap.xml, but %s says "noindex"' % (loc, f))
                break
    where = ''
    for line in read('_headers').splitlines():
        if line[:1] not in ('', ' ', '\t', '#'):
            where = line.strip()
        elif re.match(r'\s+X-Robots-Tag:.*\b(?:noindex|none)\b', line, re.I) and '.workers.dev/' not in where:
            out.append('_headers says "noindex" for %s' % where)          # only the workers.dev copies may
    return out

def main():
    bad = shut_out()
    if bad:
        print('Search engines are being told to leave out something we want found:')
        print('\n'.join('  ' + b for b in bad))
        sys.exit(1)
    want = build()
    have = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
    if '--check' in sys.argv:
        if want != have:
            print('_redirects is out of date.\n\nRun python3 scripts/redirects.py to rebuild it, then commit.')
            sys.exit(1)
        print('Redirects: _redirects is up to date.')
    elif want != have:
        open(OUT, 'w', encoding='utf-8').write(want)
        print('updated _redirects')

if __name__ == '__main__':
    main()
