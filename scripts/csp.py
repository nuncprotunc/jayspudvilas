#!/usr/bin/env python3
"""Content security policy for every page.

GitHub Pages cannot send response headers, so each page carries its policy
in a <meta http-equiv="Content-Security-Policy"> near the top of <head>,
with a referrer policy beside it. Inline scripts are allowed only by their
SHA-256 hash, so a changed inline script stops running until its page's
policy is rebuilt.

  python3 scripts/csp.py          rebuild the policy on every page
  python3 scripts/csp.py --check  fail if any page's policy is out of date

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

def policy(hashes):
    script = ["'self'"] + ["'sha256-%s'" % h for h in hashes] + GA['script']
    frame = ["'self'"]
    if COMMENTS:
        script.append('https://giscus.app')
        frame = ["'self'", 'https://giscus.app']
    return '; '.join([
        "default-src 'self'",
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
        'upgrade-insecure-requests',
    ])

INLINE = re.compile(r'<script(?![^>]*\ssrc=)([^>]*)>(.*?)</script>', re.S)
DATA_TYPES = ('application/ld+json', 'application/json', 'text/template', 'text/plain')
META_RX = re.compile(r'\n?[ \t]*<meta http-equiv="Content-Security-Policy" content="[^"]*">\n?'
                     r'(?:[ \t]*<meta name="referrer" content="[^"]*">\n?)?')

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
    want = ('<meta http-equiv="Content-Security-Policy" content="%s">\n'
            '<meta name="referrer" content="strict-origin-when-cross-origin">\n') % policy(inline_hashes(clean))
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
    for p, rel in pages():
        html = open(p, encoding='utf-8').read()
        new = build(html)
        if new is None:
            continue
        if new != html:
            if check:
                stale.append(rel)
            else:
                open(p, 'w', encoding='utf-8').write(new)
                print('updated', rel)
    if not visualiser_ok():
        stale.append('js/redaction-logic-visualiser.js is older than src/redaction-logic-visualiser.jsx: run node scripts/build-visualiser.js')
    if check:
        if stale:
            for s in stale:
                print('Content security policy out of date: ' + s)
            print('\nRun python3 scripts/csp.py to rebuild the policies, then commit.')
            sys.exit(1)
        print('Content security policy: every page is up to date.')

if __name__ == '__main__':
    main()
