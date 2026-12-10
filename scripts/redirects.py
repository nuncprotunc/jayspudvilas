#!/usr/bin/env python3
"""Permanent redirects for old page addresses.

Cloudflare serves each page at its clean address (/about, /legal/) and sends
the old forms (/about.html, /legal/index.html, /legal) there with a temporary
307 redirect. Search engines treat 307 as "keep the old address", so _redirects
lists a permanent 301 for every page instead. Cloudflare applies _redirects
before it looks for a file.

  python3 scripts/redirects.py          rebuild _redirects
  python3 scripts/redirects.py --check  fail if _redirects is out of date

Run the plain command after adding, moving or deleting a page, then commit.
"""
import glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, '_redirects')
SKIP = {'404.html'}
NOINDEX = re.compile(r'<meta name="robots" content="[^"]*noindex')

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
    lines = ['# Built by scripts/redirects.py; do not edit by hand.',
             '# Old page addresses go permanently (301) to the clean address.']
    lines += ['%s %s 301' % r for r in rules]
    return '\n'.join(lines) + '\n'

def main():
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
