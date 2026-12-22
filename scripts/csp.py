#!/usr/bin/env python3
"""Content security policy for every page.

The policy is set in two places, and browsers apply both:
  - each page carries its own policy in a <meta http-equiv="Content-Security-Policy">
    near the top of <head>, allowing only that page's inline scripts;
  - _headers sends one policy for the whole site from Cloudflare, allowing
    every page's inline scripts and adding frame-ancestors, which only works
    as a header. PDFs are left out of it so browser PDF viewers keep working.
Both start from default-src 'none' and allow only what the site uses.
Inline scripts are allowed only by their SHA-256 hash, so a changed inline
script stops running until the policies are rebuilt.

  python3 scripts/csp.py          rebuild the policy on every page and in _headers
  python3 scripts/csp.py --check  fail if any policy is out of date

Run the plain command after editing any inline <script>, then commit.
Inline onclick="…" handlers and javascript: links are blocked: give the
element data-on-click="functionName" instead (js/components.js runs it).
"""
import base64, glob, hashlib, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = open(os.path.join(ROOT, 'CNAME')).read().strip()

GA = {
    'script': ['https://www.googletagmanager.com'],
    'img': ['https://*.google-analytics.com', 'https://*.googletagmanager.com'],
    'connect': ['https://*.google-analytics.com', 'https://*.analytics.google.com',
                'https://*.googletagmanager.com'],
}
COMMENTS = SITE == 'glasscase.org'  # giscus comments, loaded only on request

def policy(hashes, header=False):
    script = ["'self'"] + ["'sha256-%s'" % h for h in hashes] + GA['script']
    frame = ["'self'"]
    if COMMENTS:
        script.append('https://giscus.app')
        frame = ["'self'", 'https://giscus.app']
    return '; '.join([
        "default-src 'none'",
        'script-src ' + ' '.join(script),
        "style-src 'self' 'unsafe-inline'",
        'img-src ' + ' '.join(["'self'", 'data:'] + GA['img']),
        "font-src 'self'",
        'connect-src ' + ' '.join(["'self'"] + GA['connect']),
        'frame-src ' + ' '.join(frame),
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "manifest-src 'self'",
    ] + (["frame-ancestors 'self'"] if header else []) + [
        'upgrade-insecure-requests',
    ])

INLINE = re.compile(r'<script(?![^>]*\ssrc=)([^>]*)>(.*?)</script>', re.S)
DATA_TYPES = ('application/ld+json', 'application/json', 'text/template', 'text/plain')
META_RX = re.compile(r'\n?[ \t]*<meta http-equiv="Content-Security-Policy" content="[^"]*">\n?'
                     r'(?:[ \t]*<meta name="referrer" content="[^"]*">\n?)*')

def inline_hashes(html):
    out = []
    for m in INLINE.finditer(html):
        attrs = m.group(1)
        t = re.search(r'\stype="([^"]+)"', attrs)
        if t and t.group(1) in DATA_TYPES:
            continue
        if 'data-giscus-src' in attrs:  # inert holder; never runs
            continue
        h = base64.b64encode(hashlib.sha256(m.group(2).encode('utf-8')).digest()).decode()
        if h not in out:
            out.append(h)
    return out

def pages():
    for p in sorted(glob.glob(os.path.join(ROOT, '**', '*.html'), recursive=True)):
        rel = os.path.relpath(p, ROOT)
        if rel.startswith(('.', 'node_modules')) or any(part.startswith('_') for part in rel.split(os.sep)):
            continue
        yield p, rel

def build(html):
    clean = META_RX.sub('\n', html, count=1)
    # One referrer instruction for each page. A page about a sensitive subject
    # (<html data-lk-no-analytics>, or data-gc- or data-js- on the sister sites)
    # sends no referrer at all, as the privacy notice says.
    sensitive = re.search(r'<html\b[^>]*\bdata-\w+-no-analytics\b', clean)
    want = ('<meta http-equiv="Content-Security-Policy" content="%s">\n'
            '<meta name="referrer" content="%s">\n') % (policy(inline_hashes(clean)),
                                                        'no-referrer' if sensitive else 'strict-origin-when-cross-origin')
    head = re.search(r'<head[^>]*>\n?', clean)
    if not head:
        return None
    # After <meta charset> when that comes before any inline script, so the
    # charset stays in the first bytes of the page; otherwise straight after <head>.
    charset = re.search(r'<meta charset="[^"]*">\n?', clean)
    first_inline = INLINE.search(clean)
    pos = charset.end() if charset and (not first_inline or charset.start() < first_inline.start()) else head.end()
    if not clean[pos - 1:pos] == '\n':
        want = '\n' + want
    return clean[:pos] + want + clean[pos:]

HEADERS = os.path.join(ROOT, '_headers')
HEADER_RX = re.compile(r'^  Content-Security-Policy: .*\n', re.M)
PDF_BLOCK = '/*.pdf\n  ! Content-Security-Policy\n'

def build_headers(text, hashes):
    """Put the site-wide policy in the /* block of _headers, and keep it off PDFs."""
    text = HEADER_RX.sub('', text)
    text = text.replace('\n' + PDF_BLOCK, '\n').replace(PDF_BLOCK, '')
    line = '  Content-Security-Policy: %s\n' % policy(hashes, header=True)
    m = re.search(r'^/\*\n(?:  .*\n)*', text, re.M)
    if not m:
        return None
    text = text[:m.end()] + line + text[m.end():]
    return text.rstrip('\n') + '\n' + PDF_BLOCK

def visualiser_ok():
    src = os.path.join(ROOT, 'src/redaction-logic-visualiser.jsx')
    if not os.path.exists(src):
        return True
    sha = hashlib.sha256(open(src, 'rb').read()).hexdigest()
    built = open(os.path.join(ROOT, 'js/redaction-logic-visualiser.js')).read(400)
    return ('source-sha256: ' + sha) in built

def main():
    check = '--check' in sys.argv
    stale = []
    site_hashes = []
    for p, rel in pages():
        html = open(p, encoding='utf-8').read()
        new = build(html)
        if new is None:
            continue
        for h in inline_hashes(new):
            if h not in site_hashes:
                site_hashes.append(h)
        if new != html:
            if check:
                stale.append(rel)
            else:
                open(p, 'w', encoding='utf-8').write(new)
                print('updated', rel)
    old = open(HEADERS, encoding='utf-8').read()
    new = build_headers(old, sorted(site_hashes))
    if new is None:
        stale.append('_headers has no /* block')
    elif new != old:
        if check:
            stale.append('_headers')
        else:
            open(HEADERS, 'w', encoding='utf-8').write(new)
            print('updated _headers')
    if not visualiser_ok():
        stale.append('js/redaction-logic-visualiser.js is older than src/redaction-logic-visualiser.jsx: run node scripts/build-visualiser.js')
    if check:
        if stale:
            for s in stale:
                print('Content security policy out of date: ' + s)
            print('\nRun python3 scripts/csp.py to rebuild the policies, then commit.')
            sys.exit(1)
        print('Content security policy: every page and _headers are up to date.')

if __name__ == '__main__':
    main()
