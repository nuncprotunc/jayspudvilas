#!/usr/bin/env python3
"""Checks every case citation on the site against citations.json (WORKFLOW.md, "Citing cases and law").

It fails if a page:
  - cites a case that is not in citations.json;
  - gives a year, volume, report or first page that differs from the register;
  - uses a court's own number, such as [2013] HCA 18, for a case that has a law report citation
    (the authorised report comes first), unless "allowed" says why;
  - names the case differently from the register just before a full citation;
  - gives a paragraph the register does not have, or a report page that differs from the register;
  - gives a paragraph number with no page for a reported case, unless the register records that the
    page is still to be found.

Usage:  python3 scripts/check-citations.py           check, and list what is still to be found
        python3 scripts/check-citations.py --list    also print every citation and where it is

It checks form and consistency only. Passing does not mean that a case says what the page says it
does, that it is still good law, or that anyone has given a legal opinion. For that, read the judgment.
"""
import html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = json.loads((ROOT / 'citations.json').read_text(encoding='utf-8'))
SITE = re.search(r'<loc>https?://(?:www\.)?([^/<]+)', (ROOT / 'sitemap.xml').read_text(encoding='utf-8')).group(1)
SKIP = {'node_modules', 'release', 'scripts', 'src', 'vendor', '_cv', 'templates'}
SERIES = 'CLR|FCR|FLR|ALJR|ALR|ALD|AAR|VR|VAR|NSWLR|SASR|WAR|Tas R|Qd R|QR|ACTLR|NTLR|LGERA|IPR'
COURTS = 'HCATrans|HCA|FCAFC|FCA|FedCFamC\\w*|AICmr|AATA|ARTA|VSCA|VSC|VCAT|VICmr|NSWCA|NSWSC|NSWCATAD|NSWCATAP|QCA|QSC|QCAT|QICmr|SASCA|SASC|SASCFC|WASCA|WASC|WAICmr|TASSC|TASFC|ACTSC|ACTCA|ACAT|NTSC|NTCA'
CITE = re.compile(rf'\((\d{{4}})\) (\d+) ({SERIES}) (\d+)|\[(\d{{4}})\] ({COURTS}) (\d+)')
PIN = re.compile(r',? ?(?:and )?(?:(\d{1,4}(?:–\d{1,4})?)(?= ?\[|[ ,;.)]|$))? ?(\[\d+\](?:–\[\d+\])?)?')
PARA = r'\[\d{1,4}\](?:–\[\d{1,4}\])?'

report, neutral, byKey = {}, {}, {}
for c in REG['cases']:
    byKey[c['key']] = c
    if c.get('volume'): report[(c['year'], c['volume'], c['series'], c['page'])] = c
    if c.get('medium_neutral'): neutral[c['medium_neutral']] = c
allowed = [a for a in REG['allowed'] if a['site'] == SITE]
later = REG['later_references'].get(SITE, {})
bad, open_, seen, used = [], [], [], set()

def plain(raw):
    raw = re.sub(r'<(script|style|template)\b.*?</\1>', ' ', raw, flags=re.S)
    raw = re.sub(r'<(?:/?(?:p|li|td|th|tr|div|dd|dt|h\d|section|br|ul|ol|summary|details|figcaption)\b)[^>]*>', ' ¶ ', raw)
    return re.sub(r'[\s\u00a0]+', ' ', html.unescape(re.sub(r'<[^>]+>', '', raw)))

def tidy(s): return s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"').lower()

def pinpoint(where, case, page, para):
    """page and para as printed; either may be missing"""
    known, pages = case.get('paragraphs', {}), case.get('pages', [])
    name = case['name']
    if para:
        if para not in known:
            bad.append(f'{where}: {name} {para} is not in citations.json. Read it in the judgment, then add it.'); return
        want = known[para]
        if not case.get('volume'): return
        if want is None:
            if page: bad.append(f'{where}: {name} {page} {para} gives a page that the register has not confirmed.')
            else: open_.append(f'{name} {para}: report page not confirmed yet ({where})')
        elif not page: bad.append(f'{where}: {name} {para} needs its report page: {want} {para}.')
        elif page != want: bad.append(f'{where}: {name} {para} is at {want}, not {page}.')
    elif page and page not in pages and page not in [v for v in known.values() if v]:
        bad.append(f'{where}: {name}, page {page} is not in citations.json. Read it in the report, then add it.')

for f in sorted(ROOT.rglob('*.html')):
    rel = f.relative_to(ROOT).as_posix()
    if set(rel.split('/')[:-1]) & SKIP or rel.startswith(('template', 'commentary/template')): continue
    t, spans = plain(f.read_text(encoding='utf-8')), []
    ok = lambda cite: next((a for a in allowed if a['page'] == rel and a['cite'] in ('*', cite)), None)
    for m in CITE.finditer(t):
        cite = m.group(0); seen.append((cite, rel))
        case = report.get((int(m[1]), int(m[2]), m[3], int(m[4]))) if m[1] else neutral.get(cite)
        a = ok(cite)
        if a: used.add(id(a)); spans.append(m.span()); continue
        if not case: bad.append(f'{rel}: {cite} is not in citations.json. Check it against the court or the report, then add it.'); continue
        if not m[1] and case.get('volume'):
            bad.append(f"{rel}: cite {case['name']} by its report, ({case['year']}) {case['volume']} {case['series']} {case['page']}, not {cite}.")
        before = tidy(t[max(0, m.start() - 260):m.start()]).rstrip()
        if re.search(r'[a-z)"\']$', before) and ' v ' in before[-200:]:
            names = [tidy(case['name'])] + ([tidy(case['short'])] if case.get('short') else [])
            if not any(before.endswith(n) or before.endswith(n.replace("'", '"')) for n in names):
                bad.append(f"{rel}: the name before {cite} is not “{case['name']}”: “…{t[max(0, m.start() - 70):m.start()].strip()}”")
        i = m.end()
        while True:                       # the pinpoints that follow the citation
            p = re.compile(rf', (?:(\d{{1,4}}(?:–\d{{1,4}})?)(?: ({PARA}))?|({PARA}))(?=[ ,;.):?]|$)').match(t, i)
            if not p: break
            if p[1] and not p[2] and re.match(r'\d{4}$', p[1]): break
            pinpoint(rel, case, p[1], p[2] or p[3]); i = p.end()
        spans.append((m.start(), i))
    for m in re.finditer(rf'\((?:(\d{{1,4}}(?:–\d{{1,4}})?) )?({PARA})((?:, {PARA})*)\)', t):   # later references, such as (598–9 [24])
        if any(a <= m.start() < b for a, b in spans): continue
        paras = [m[2]] + re.findall(PARA, m[3])
        if m[1]:
            hits = [c for c in REG['cases'] if c.get('paragraphs', {}).get(paras[0]) == m[1]]
            if not hits: bad.append(f'{rel}: ({m[1]} {paras[0]}) matches no case in citations.json.')
        elif rel not in later: bad.append(f'{rel}: ({", ".join(paras)}) has no case beside it. Say which case it is under "later_references" in citations.json.')
        elif byKey[later[rel]].get('volume'):
            for p in paras: pinpoint(rel, byKey[later[rel]], None, p)

for a in allowed:
    if id(a) not in used: bad.append(f"citations.json allows {a['cite']} on {a['page']}, but it is not there any more. Remove the exception.")
here = {c for c, _ in seen}
if '--list' in sys.argv:
    for c, p in sorted(set(seen)): print(f'{c}  {p}')
todo = list(dict.fromkeys(open_))
if todo: print('Still to be found, and recorded as such:\n  ' + '\n  '.join(todo))
if bad:
    print('\n'.join(dict.fromkeys(bad))); print(f'\nCitation check failed: {len(set(bad))} problem(s).'); sys.exit(1)
print(f'Citations passed: {len(seen)} citations, {len(here)} different. Every one matches citations.json; {len(todo)} page number(s) still to be found. This checks form, not whether a case supports the point.')
