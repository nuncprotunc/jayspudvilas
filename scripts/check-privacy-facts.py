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

5. Protected pages. Every page in privacy-protected.json carries the mark that switches analytics off
   and tells the browser not to pass its address on, before any script loads. A page with the mark
   that is not in the list fails too, and so does a page that was in the list on the main branch and
   has gone from it without a dated reason. The notice must name each protected page.

6. No promise the browser can break. A page must not say that something saved in the browser stays
   until the reader clears or deletes it, unless the same sentence says the browser can remove it too.
   Entries already published in the history are left as they were written.

7. The yearly complaints report. Where the notice promises a report each January on complaints from the
   year before, each year that has ended, from 2026, has its own line under that promise, marked
   data-complaints-year, newest first. The line for the year just ended may wait until 31 January. A line
   for a year that has not ended fails. The check cannot tell whether a count is right: a person supplies it.

It reads files only. It does not open a browser or touch anyone's saved data.
scripts/check-protected-pages.js opens each protected page in a browser and watches what it sends.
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
# 5. Protected pages. The list is privacy-protected.json. A page does not decide for itself whether it is protected.
import json, subprocess
MARK_RX = r'<html\b[^>]*\b(data-\w+-no-analytics)\b'
reg_file = ROOT/'privacy-protected.json'
if not reg_file.is_file():
    problems.append('privacy-protected.json is missing. It lists the pages that must never load analytics.')
else:
    reg = json.loads(reg_file.read_text(encoding='utf-8')); mark = reg.get('mark', ''); protected = reg.get('pages', {}); removed = reg.get('removed', {})
    notice_plain = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', LEGAL.read_text(errors='ignore'))).replace('&nbsp;', ' ')
    if not protected: problems.append('privacy-protected.json lists no page. The page-not-found page, at least, must never load analytics.')
    for rel, entry in protected.items():
        q = ROOT/rel
        if not isinstance(entry, dict) or not str(entry.get('why', '')).strip():
            problems.append(f'privacy-protected.json: {rel} needs "why", the reason it is protected.'); entry = entry if isinstance(entry, dict) else {}
        if not q.is_file():
            problems.append(f'{rel} is in privacy-protected.json but is not on the site. If the page moved, list its new address. A protected page is not dropped by deleting it from the list.'); continue
        h = q.read_text(errors='ignore')
        if not re.search(r'<html\b[^>]*\b' + re.escape(mark) + r'\b', h):
            problems.append(f'{rel} must never load analytics, and its <html> does not carry {mark}, the mark that switches analytics off. Put the mark back.')
        r, first = re.search(r'<meta name="referrer" content="no-referrer">', h), re.search(r'<script\b', h)
        if not r: problems.append(f'{rel} must carry <meta name="referrer" content="no-referrer">: the notice says it does not pass its address on. Run python3 scripts/csp.py.')
        elif first and first.start() < r.start(): problems.append(f'{rel}: a script loads before the no-referrer instruction. Move the script below it.')
        says = str(entry.get('notice', '')).strip()
        if not says: problems.append(f'privacy-protected.json: {rel} needs "notice", the words the privacy notice uses for this page.')
        elif says not in notice_plain: problems.append(f'{rel} is protected, but the privacy notice does not say so: "{says}" is not in it. Say so in the notice, or correct "notice" in privacy-protected.json.')
    for q in sorted(ROOT.rglob('*.html')):
        rel = q.relative_to(ROOT).as_posix()
        if 'node_modules' in q.parts or rel in protected: continue
        if re.search(MARK_RX, q.read_text(errors='ignore')):
            problems.append(f'{rel} carries the no-analytics mark but is not in privacy-protected.json. Add it there with the reason, so the checks keep watching it.')
    for rel, gone in removed.items():
        if not isinstance(gone, dict) or not str(gone.get('date', '')).strip() or not str(gone.get('reason', '')).strip():
            problems.append(f'privacy-protected.json: the removed page {rel} needs a date and a reason.')
    # The floor: a page that was protected on the main branch is still protected, or is in "removed" with its reason
    base = None
    if '--base-register' in sys.argv:
        base = json.loads(pathlib.Path(sys.argv[sys.argv.index('--base-register') + 1]).read_text(encoding='utf-8'))
    else:
        git = lambda *a: subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True)
        head = git('rev-parse', 'HEAD').stdout.strip()
        mb = next((m for m in (git('merge-base', 'HEAD', ref).stdout.strip() for ref in ('origin/main', 'main')) if m), '')
        if mb and mb == head: mb = git('rev-parse', '-q', '--verify', 'HEAD^1').stdout.strip()
        shown = git('show', f'{mb}:privacy-protected.json') if mb else None
        if shown is not None and shown.returncode == 0: base = json.loads(shown.stdout)
        elif not mb: problems.append('The main branch could not be found, so nothing checked that every page protected there is still protected. Fetch it (git fetch origin main) and run again.')
    for rel in (base or {}).get('pages', {}):
        if rel not in protected and rel not in removed:
            problems.append(f'{rel} was protected on the main branch and is not in privacy-protected.json now. Put it back, or move it to "removed" with a date and a reason.')
# 6. A browser can remove what a site saved (a private window, or a browser that clears sites not opened for a while),
#    so no page may promise that it stays until the reader clears it
import html as _html
for q in sorted(ROOT.rglob('*.html')):
    rel = q.relative_to(ROOT).as_posix()
    if any(part in SKIP or part.startswith('_') for part in q.relative_to(ROOT).parts[:-1]): continue
    h = re.sub(r'<(script|style|template)\b.*?</\1>', ' ', q.read_text(errors='ignore'), flags=re.S)
    k = h.find('id="privacy-history"')
    if k >= 0: h = h[:k] + h[(h.find('</details>', k) if h.find('</details>', k) > 0 else len(h)):]
    plain = re.sub(r'\s+', ' ', _html.unescape(re.sub(r'<[^>]+>', ' ', h)))
    for m in re.finditer(r'[^.!?]*\b(?:until you (?:clear|delete|remove) (?:it|them)|stays? until you)\b[^.!?]*[.!?]', plain):
        if not re.search(r'browser (?:can|may|removes?)', m.group(0)):
            problems.append(f'{rel} promises that something saved in the browser stays until the reader clears it: "{m.group(0).strip()[:110]}". A browser can remove it too. Say so in the same sentence.')
# 7. The yearly complaints report the notice promises (2 January 2027). --today YYYY-MM-DD is for the self-test.
import datetime as _dt
from zoneinfo import ZoneInfo as _Zone
_legal = LEGAL.read_text(encoding='utf-8', errors='ignore'); _where = LEGAL.relative_to(ROOT).as_posix()
_promise = _legal.find('data-shared="complaints-record"')
if _promise >= 0:
    _today = (_dt.date.fromisoformat(sys.argv[sys.argv.index('--today') + 1]) if '--today' in sys.argv
              else _dt.datetime.now(_Zone('Australia/Melbourne')).date())
    _shown = [(int(m.group(1)), m.start()) for m in re.finditer(r'data-complaints-year="(\d{4})"', _legal)]
    _years = [y for y, _ in _shown]; _ended = _today.year - 1
    for y in range(2026, _ended + 1):
        if y in _years: continue
        if y == _ended and _today.month == 1:
            print(f'Note: the complaints report for {y} is due by 31 January {_today.year}. The notice promises it.')
        else:
            problems.append(f'{_where}: the notice promises a complaints report each January, and the report for {y} is not there. Add <p data-complaints-year="{y}"> under the promise in "How to complain", saying how many complaints there were, what they concerned and what changed, or that there were none. Leave out names and identifying details.')
    for y, at in _shown:
        if y > _ended: problems.append(f'{_where} reports on complaints for {y}, a year that has not ended. A report covers a whole year, so it waits until January {y + 1}.')
        if at < _promise: problems.append(f'{_where}: the complaints report for {y} sits above the promise it answers. Put it under the paragraph that says a report comes each January.')
    if len(set(_years)) != len(_years): problems.append(f'{_where} has more than one complaints report for the same year.')
    elif _years != sorted(_years, reverse=True): problems.append(f'{_where}: the complaints reports are not newest first.')
if problems:
    print('Privacy facts: %d problem(s).\n' % len(problems) + '\n'.join('  ' + p for p in problems)); sys.exit(1)
print(f'Privacy facts passed: {len(listed)} saved items in the notice match the code ({len([1 for s,_ in listed if s=="cookie"])} cookies, {len([1 for s,_ in listed if s!="cookie"])} storage items), and the cookie lifetime in the notice is the one the consent script sets.')
