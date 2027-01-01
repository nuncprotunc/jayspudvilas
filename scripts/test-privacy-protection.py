#!/usr/bin/env python3
"""Breaks the protection of a private page on purpose, on a copy of the site, and expects each check to fail.

  python3 scripts/test-privacy-protection.py             the file checks
  python3 scripts/test-privacy-protection.py --browser   also the case that needs a browser

Written on 30 December 2026. An outside review took the no-analytics mark off Making a Privacy Complaint,
rebuilt the security policy with the site's own script, and both checks passed while the browser tried to
load Google Analytics. They passed because each read the mark from the page it was checking. The list of
protected pages is now privacy-protected.json, and this test keeps that fixed.

A case counts as caught only when the check gives the reason the case was written for. Nothing here
changes the site: every case runs on a copy in a temporary folder.
"""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / 'privacy-protected.json').read_text(encoding='utf-8'))
MARK = REG['mark']; PAGES = list(REG['pages'])
TARGET = next((p for p in PAGES if 'privacy-complaint' in p), PAGES[-1])          # the page the review used, where the site has it
OTHER = next(p.relative_to(ROOT).as_posix() for p in sorted(ROOT.rglob('*.html'))
             if p.relative_to(ROOT).as_posix() not in PAGES and not {'node_modules', 'print', '.git'} & set(p.relative_to(ROOT).parts) and '<html' in p.read_text(errors='ignore'))
tmp = Path(tempfile.mkdtemp(prefix='privacy-test-')); SITE = tmp / 'site'
shutil.copytree(ROOT, SITE, ignore=shutil.ignore_patterns('.git', 'node_modules', 'print', 'downloads', '__pycache__', '*.pdf'))
BASE = tmp / 'base-register.json'; shutil.copy(ROOT / 'privacy-protected.json', BASE)

def run(*cmd):
    r = subprocess.run(list(cmd), cwd=SITE, capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
def facts(): return run('python3', 'scripts/check-privacy-facts.py', '--base-register', str(BASE))
def csp_check(): return run('python3', 'scripts/csp.py', '--check')
def edit(rel, fn):
    p = SITE / rel; t = p.read_text(encoding='utf-8'); n = fn(t); assert n != t, f'the test could not change {rel}'; p.write_text(n, encoding='utf-8')
def unmark(t): return re.sub(r'(<html\b[^>]*?)\s+' + re.escape(MARK) + r'(?:="")?', r'\1', t, count=1)
def unregister(t):
    d = json.loads(t); d['pages'].pop(TARGET); return json.dumps(d, indent=1, ensure_ascii=False) + '\n'
GOOGLE = 'googletagmanager.com'
results = []
def case(name, change, check, want):
    """change the copy, run the check, expect it to fail with `want` (or to pass when want is None), then put the copy back."""
    keep = {p: p.read_bytes() for p in SITE.rglob('*') if p.is_file() and p.suffix in ('.html', '.json') or p.name == '_headers'}
    try:
        extra = change()
        code, out = check()
        ok = (code == 0) if want is None else want(code, out) if callable(want) else (code != 0 and want in out)
        if ok and extra: ok = extra()
        results.append((ok, name, '' if ok else out.strip()[-400:]))
    finally:
        for p, b in keep.items():
            if not p.exists() or p.read_bytes() != b: p.write_bytes(b)

case('the site as it is passes the privacy check', lambda: None, facts, None)
case('the site as it is passes the security-policy check', lambda: None, csp_check, None)

# The yearly complaints report (2 January 2027): the check runs as if on the day given
NOTICE = 'legal.html' if (ROOT / 'legal.html').exists() else 'legal/index.html'
REPORT = re.compile(r'[ \t]*<p data-complaints-year="2026">.*?</p>\n?', re.S)
def facts_on(day): return lambda: run('python3', 'scripts/check-privacy-facts.py', '--base-register', str(BASE), '--today', day)
def no_report(): edit(NOTICE, lambda t: REPORT.sub('', t, count=1))
def next_year_early(): edit(NOTICE, lambda t: t.replace('data-complaints-year="2026"', 'data-complaints-year="2027"', 1))
def oldest_first(): edit(NOTICE, lambda t: REPORT.sub(lambda m: m.group(0) + m.group(0).replace('2026', '2027'), t, count=1))
case('the complaints report for 2026 taken off the notice, the day after it was due', no_report, facts_on('2027-02-01'), 'the report for 2026 is not there')
case('the same on the last day of January, when it is not yet late', no_report, facts_on('2027-01-31'), None)
case('a year on, with no report for 2027', lambda: None, facts_on('2028-02-01'), 'the report for 2027 is not there')
case('a report on a year that has not ended', next_year_early, facts_on('2027-01-02'), 'a year that has not ended')
case('two reports with the older one first', oldest_first, facts_on('2028-03-01'), 'not newest first')
case('the notice as it is, on the day the 2026 report was due', lambda: None, facts_on('2027-01-31'), None)

def review_case():
    edit(TARGET, unmark); run('python3', 'scripts/csp.py')                       # take the mark off, rebuild the policy with the site's own script
    def still_shut():                                                           # the rebuilt page must still shut Google out and send no referrer
        h = (SITE / TARGET).read_text(encoding='utf-8'); csp = re.search(r'Content-Security-Policy" content="([^"]*)"', h).group(1)
        return GOOGLE not in csp and 'google-analytics' not in csp and '<meta name="referrer" content="no-referrer">' in h
    return still_shut
case(f'the review\u2019s case: the mark comes off {TARGET} and the policy is rebuilt', review_case, facts, 'does not carry')
case('the page is also taken off the list', lambda: (edit(TARGET, unmark), edit('privacy-protected.json', unregister), run('python3', 'scripts/csp.py'), None)[-1], facts, 'was protected on the main branch')
case('the no-referrer instruction is loosened by hand (privacy check)', lambda: edit(TARGET, lambda t: t.replace('<meta name="referrer" content="no-referrer">', '<meta name="referrer" content="strict-origin-when-cross-origin">', 1)), facts, 'no-referrer')
case('the no-referrer instruction is loosened by hand (security-policy check)', lambda: edit(TARGET, lambda t: t.replace('<meta name="referrer" content="no-referrer">', '<meta name="referrer" content="strict-origin-when-cross-origin">', 1)), csp_check, TARGET)
case('Google is let back into the page\u2019s own policy by hand', lambda: edit(TARGET, lambda t: t.replace("script-src 'self'", "script-src 'self' https://www.googletagmanager.com", 1)), csp_check, TARGET)
case('a page carries the mark without being on the list', lambda: edit(OTHER, lambda t: re.sub(r'<html\b', f'<html {MARK}', t, count=1)), facts, 'is not in privacy-protected.json')
case('the list names a page that is not on the site', lambda: edit('privacy-protected.json', lambda t: t.replace(f'"{TARGET}"', '"gone/index.html"', 1)), facts, 'is not on the site')
case('a protected page is not named in the privacy notice', lambda: edit('privacy-protected.json', lambda t: re.sub(r'("notice": ")[^"]+', r'\1words the notice does not use', t, count=1)), facts, 'the privacy notice does not say so')
case('a page is removed with no reason', lambda: edit('privacy-protected.json', lambda t: (lambda d: (d['removed'].update({TARGET: {}}), d['pages'].pop(TARGET), json.dumps(d, indent=1) + '\n')[-1])(json.loads(t))), facts, 'needs a date and a reason')

LEGAL = next(f for f in ('legal.html', 'legal/index.html') if (ROOT / f).exists())
case('the notice promises again that saved things stay until the reader clears them',
     lambda: edit(LEGAL, lambda t: t.replace('</main>', '<p>Your settings stay until you clear them.</p></main>', 1)), facts, 'A browser can remove it too')

if '--browser' in sys.argv:
    def browser(): return run('node', 'scripts/check-protected-pages.js')
    case('in a browser, the site as it is', lambda: None, browser, None)
    def wide_open():                                                            # every lock off at once: mark gone, Google allowed, referrer sent
        edit(TARGET, unmark)
        edit(TARGET, lambda t: t.replace("script-src 'self'", "script-src 'self' https://www.googletagmanager.com", 1).replace('<meta name="referrer" content="no-referrer">', '<meta name="referrer" content="unsafe-url">', 1))
    case('in a browser, with every lock taken off the page', wide_open, browser, 'googletagmanager.com')
    # The review's case again, in a browser. The page's script now tries to add Google (the mark is gone), and the
    # page's own policy stops the request before it leaves. The check must still fail, because the script was added.
    case('in a browser, the review\u2019s case: the mark is off and the policy rebuilt', lambda: (edit(TARGET, unmark), run('python3', 'scripts/csp.py'), None)[-1], browser,
         lambda code, out: code != 0 and 'a Google script was added to the page' in out and 'asked www.googletagmanager.com' not in out)
    def referrer_only(): edit(TARGET, lambda t: t.replace('<meta name="referrer" content="no-referrer">', '<meta name="referrer" content="unsafe-url">', 1))
    case('in a browser, with only the referrer instruction loosened', referrer_only, browser, 'where the reader came from')

shutil.rmtree(tmp, ignore_errors=True)
for ok, name, out in results: print(('ok   ' if ok else 'WRONG'), name, '' if ok else f'\n      {out}')
good = sum(1 for ok, _, _ in results if ok)
print(f'\n{good} of {len(results)} cases as expected.')
sys.exit(0 if good == len(results) else 1)
