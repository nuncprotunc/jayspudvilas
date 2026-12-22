#!/usr/bin/env python3
"""Checks that the privacy notice's facts match the code (WORKFLOW.md, "Privacy notice and practice").

Usage:  python3 scripts/check-privacy-facts.py

1. Browser storage. Every item the site's own scripts save in the browser (localStorage or
   sessionStorage setItem, and the Google Analytics cookies the consent script loads) must be
   listed in the notice's "technical details of what is saved" list, and the list must not name
   an item the code does not save. An item is named by data-key on its row.
2. Cookie lifetime. The lifetime the consent script sets (cookie_expires) must be the number of
   days the notice states, and the notice must not give the old "2 months" for cookies.
3. Nothing sensitive in a request. No link on the site may carry a kind of tribunal case in the
   query string (?case=): a browser sends the query string to the host with the page request. It
   goes after the # instead (#case-privacy), which is not sent.
4. No absolute claim the code contradicts. Where a script puts a saved value into the page address
   (the state or territory, as ?s=), the notice must not say that saved settings are never sent or
   never received, or promise what a browser history will hold.

It reads files only. It does not open a browser or touch anyone's saved data.
"""
import re, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
LEGAL = next(p for p in (ROOT/'legal.html', ROOT/'legal'/'index.html') if p.exists())
SKIP = {'.git', 'node_modules', 'scripts', 'vendor', 'downloads', 'print', 'pdf'}
problems = []
saved = {}      # (store, key) -> file
html_all = ''
for p in sorted(ROOT.rglob('*')):
    if p.suffix not in ('.js', '.html') or any(part in SKIP or part.startswith('_') for part in p.relative_to(ROOT).parts[:-1]): continue
    s = p.read_text(errors='ignore')
    if p.suffix == '.html': html_all += s
    consts = dict(re.findall(r"(?:var|const|let)\s+([A-Za-z_$][\w$]*)\s*=\s*'([^']+)'\s*;", s))
    # a name built from a fixed start and a value from the page: 'js-cot-' + name
    prefixes = dict(re.findall(r"(?:var|const|let)\s+([A-Za-z_$][\w$]*)\s*=\s*'([^']+)'\s*\+", s))
    # a small wrapper such as gcStore(key, value) saves under the key it is given
    wrappers = set(re.findall(r"function\s+([A-Za-z_$][\w$]*)\s*\(\s*key\s*,\s*value\s*\)\s*\{[^}]*localStorage\.setItem\(key", s, re.S))
    for w in wrappers:
        for m in re.finditer(re.escape(w) + r"\(\s*'([^']+)'\s*,", s): saved.setdefault(('local', m.group(1)), p.name)
    for m in re.finditer(r"(localStorage|sessionStorage)\.setItem\(\s*([^,]+),", s):
        store = 'local' if m.group(1) == 'localStorage' else 'session'; arg = m.group(2).strip()
        lit = re.fullmatch(r"'([^']*)'|\"([^\"]*)\"", arg)
        if lit: saved.setdefault((store, lit.group(1) or lit.group(2)), p.name)
        elif arg in consts: saved.setdefault((store, consts[arg]), p.name)
        elif arg in prefixes: saved.setdefault((store, prefixes[arg] + '{}'), p.name)
        elif re.match(r"'([^']+)'\s*\+", arg): saved.setdefault((store, re.match(r"'([^']+)'\s*\+", arg).group(1) + '{}'), p.name)
        elif arg == 'key' and wrappers: pass      # the wrapper itself, counted through its callers
        else: problems.append(f'{p.name}: cannot tell which item {m.group(0)[:60]}… saves. Name it in scripts/check-privacy-facts.py.')
expected = set()
probes = set()
for (store, key), where in saved.items():
    if key.endswith('-test'): probes.add(key); continue          # written and removed at once, to test that saving works
    if key.endswith('{}'):
        # the rest of the name comes from an attribute on the page: one saved item for each value in use
        attr = {'js-cot-': 'data-cot', 'js-tab-': 'data-tabs'}.get(key[:-2])
        if not attr: problems.append(f'{where}: saves items named "{key[:-2]}…". Say in scripts/check-privacy-facts.py which page attribute completes the name.'); continue
        expected |= {(store, key[:-2] + v) for v in set(re.findall(attr + r'="([^"]+)"', html_all))}
    else: expected.add((store, key))
gate = ROOT/'js'/'consent-gate.js'
g = gate.read_text() if gate.exists() else ''
ga = re.search(r"GA_ID\s*=\s*'G-([A-Z0-9]+)'", g)
if ga: expected |= {('cookie', '_ga'), ('cookie', '_ga_' + ga.group(1))}
legal = LEGAL.read_text()
inv = re.search(r'<(table|div)[^>]*data-storage-inventory[^>]*>(.*?)</\1>\s*</(?:div|details)>', legal, re.S)
if not inv: problems.append(f'{LEGAL.name}: no list marked data-storage-inventory.')
listed = set(re.findall(r'data-store="(\w+)" data-key="([^"]+)"', inv.group(0))) if inv else set()
for store, key in sorted(expected - listed): problems.append(f'The code saves "{key}" ({store} storage) but the notice does not list it. Add a row to the storage list in {LEGAL.relative_to(ROOT)}.')
for store, key in sorted(listed - expected): problems.append(f'The notice lists "{key}" ({store}) but no script saves it. Remove the row, or check the script.')
for key in sorted(probes):
    if key not in legal: problems.append(f'The code briefly saves "{key}" but the notice does not mention it.')
m = re.search(r'cookie_expires:\s*([0-9*\s]+)', g)
if m:
    secs = 1
    for part in m.group(1).split('*'): secs *= int(part.strip())
    days = secs // 86400
    text = re.sub(r'<[^>]+>', ' ', legal)
    if not re.search(rf'cookies are set to expire {days} days after your last visit', text, re.I): problems.append(f'The consent script sets cookies to last {days} days, but the notice does not say "cookies are set to expire {days} days after your last visit".')
    if re.search(r'cookies expire 2 months', text): problems.append('The notice still says the cookies expire after 2 months. The script sets a number of days.')
    if len(re.findall(rf'expire {days} days after your last visit', text)) < 2: problems.append(f'The cookie lifetime ({days} days) should appear in the summary list and in the Analytics paragraph.')
# 3. A kind of case must not travel in the query string
for m in re.finditer(r'href="([^"#]*[?&](?:amp;)?case=[^"]*)"', html_all):
    problems.append(f'A link carries a kind of case in the query string, which the host receives: {m.group(1)[:70]}. Put it after the #: …/?s=vic#case-privacy.')
# 4. Claims the code contradicts
js_all = ''.join(q.read_text(errors='ignore') for q in sorted((ROOT/'js').glob('*.js'))) if (ROOT/'js').is_dir() else ''
if "searchParams.set('s'" in js_all:
    plain = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', legal))
    for phrase in ('are not sent to us', 'does not receive them', 'Nothing in local or session storage is sent', 'so it is not in your browser history'):
        if phrase in plain:
            problems.append(f'The notice says "{phrase}", but a saved value (the state or territory) also goes into the page address, which the host receives. Reword it.')
# 5. Pages with no analytics also tell the browser not to pass their address on, before any script loads
for q in sorted(ROOT.rglob('*.html')):
    if 'node_modules' in q.parts: continue
    h = q.read_text(errors='ignore')
    if not re.search(r'<html\b[^>]*\bdata-\w+-no-analytics\b', h): continue
    r, first = re.search(r'<meta name="referrer" content="no-referrer">', h), re.search(r'<script\b', h)
    if not r: problems.append(f'{q.relative_to(ROOT)} must carry <meta name="referrer" content="no-referrer">: the notice says it does not pass its address on. Run python3 scripts/csp.py.')
    elif first and first.start() < r.start(): problems.append(f'{q.relative_to(ROOT)}: a script loads before the no-referrer instruction. Move the script below it.')
if problems:
    print('Privacy facts: %d problem(s).\n' % len(problems) + '\n'.join('  ' + p for p in problems)); sys.exit(1)
print(f'Privacy facts passed: {len(listed)} saved items in the notice match the code ({len([1 for s,_ in listed if s=="cookie"])} cookies, {len([1 for s,_ in listed if s!="cookie"])} storage items), and the cookie lifetime in the notice is the one the consent script sets.')
