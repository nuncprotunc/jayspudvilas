#!/usr/bin/env python3
"""
Checks that a reader can find the meaning of every unusual word and abbreviation on the site
(WCAG 2.2 success criteria 3.1.3 Unusual Words and 3.1.4 Abbreviations, both Level AAA), and that
the glossary itself is sound. The same file runs on jayspudvilas.com, glasscase.org and
lightkey.org. Each site keeps its own decisions in vocabulary.json.

Usage:   python3 scripts/check-vocabulary.py                 check every page
         python3 scripts/check-vocabulary.py --report FILE   also write the full table (Markdown)
         python3 scripts/check-vocabulary.py --draft         print the words still to be decided
         python3 scripts/check-vocabulary.py --from FILE     reuse text saved by page-text.js
Needs:   node scripts/page-text.js (Playwright), and: pip install wordfreq

WHAT IT READS
  page-text.js opens every page in sitemap.xml plus 404.html and returns every word, showing or
  hidden: each fold, each state and territory view, the cookie notice, the menu, and every
  accessible name. Web addresses, email addresses and anything set as code are left out.

WHAT THE MACHINE DECIDES
  A word is ORDINARY when it, or its plain form (walks -> walk), is common in everyday English.
  Everyday means a score of 3.6 or more on the wordfreq scale, about four uses in every
  million words. A word that is nearly always written with a capital in the middle of a
  sentence is treated as a NAME of a person, place or organisation.
  Every other word, and every abbreviation written in capitals, must be one of these:
    in the glossary              a glossary term contains it (redactions -> Redaction)
    B  glossary, by another form  vocabulary.json points it to a glossary entry (waived -> Fee waiver)
    A  explained where it is used vocabulary.json quotes the explaining words, and they must
                                  still be on every page that uses the word
    E  ordinary after all         vocabulary.json says why (a name, a postcode, a plain word)
  Anything else is NEW and fails. Someone has to read it and decide. (C, "needs a definition",
  and D, "needs its meaning pinned down", are not allowed to stay in a passing register.)

  PHRASES made of everyday words ("local storage", "page address") cannot be found by counting,
  so vocabulary.json lists the ones a person has picked out, each with its A or B answer.
  SCOPE: a site that does not claim Level AAA for its language can list the pages whose words
  are checked ("scope": {"words": ["/legal"]}). Abbreviations are still checked on every page.
  SENSES: an abbreviation with two meanings on the site ("IP") must always sit inside one of
  the listed fuller terms ("IP address", "IP Australia"), each with its own glossary entry.

WHAT THE MACHINE CANNOT DECIDE
  Whether a definition is good enough for a reader who has never met the idea. Whether an
  everyday word is being used in a special legal sense. Whether a new phrase is jargon.
  Those are reading judgements. The register records who made them and when.

THE GLOSSARY ITSELF
  Every entry has its own id and its own term. Every entry can be reached by typing its name
  in the search box and by its letter (tested in a real browser). No entry carries two numbered
  meanings. No entry only points to another entry that only points back. Every link to a
  glossary entry, from any page, lands on an entry. The list search engines read (JSON-LD)
  has the same terms as the page.

THE SEARCH
  A definition a reader cannot find is not a mechanism. page-text.js types into the real search
  box every word and phrase this register sends to an entry, and every other form of a term that
  a page uses (appeals, dismissed, filing), and this check fails unless the entry they need is
  showing. The entry's other search words (data-also on the page) must be the ones this register
  lists: scripts/glossary-add.py --sync writes them, so there is one list. An "entry" may be a
  list when one word has two meanings on the site ("serve": a document, and a web page).
"""
import collections, html, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / 'vocabulary.json'
EVERYDAY = 3.6
args = sys.argv[1:]
def opt(name):
    if name in args:
        i = args.index(name); v = args[i + 1] if i + 1 < len(args) else ''; del args[i:i + 2]; return v
    return None
src, report, draft = opt('--from'), opt('--report'), '--draft' in args

try:
    from wordfreq import zipf_frequency
except ImportError:
    sys.exit('This check needs the wordfreq word list. Run: pip install wordfreq')

if src:
    data = json.loads(Path(src).read_text(encoding='utf-8'))
else:
    run = subprocess.run(['node', str(ROOT / 'scripts' / 'page-text.js')], capture_output=True, text=True)
    if run.returncode: sys.exit(run.stderr or 'page-text.js failed')
    data = json.loads(run.stdout)
reg = json.loads(REGISTER.read_text(encoding='utf-8')) if REGISTER.exists() else {}
WORDS = reg.get('words', {}); NAMES = {n.lower() for n in reg.get('names', [])}
PHRASES = reg.get('phrases', {}); SENSES = reg.get('senses', {})
SCOPE = reg.get('scope', {}).get('words')     # a list of pages limits the word check to them; abbreviations are always checked everywhere

URL = re.compile(r"\S*(?:@|://|www\.|\.(?:com|org|au|gov|net|io|uk|eu|edu|html|php|pdf|json|js|css)\b)\S*|\S+/\S+/\S*")
WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[’'\-](?=[^\W\d_]))*")
CAPS = re.compile(r"(?<![A-Za-z0-9])([A-Z][A-Z0-9&]*[A-Z0-9]s?)(?![A-Za-z0-9])")

def forms(w):
    """The word and the plainer forms it may come from."""
    out = [w]
    for end, add in (("ies", "y"), ("ied", "y"), ("es", ""), ("s", ""), ("ed", ""), ("ed", "e"), ("d", ""), ("ing", ""), ("ing", "e"), ("ly", ""), ("ally", "")):
        if w.endswith(end) and len(w) - len(end) >= 3:
            stem = w[:-len(end)] + add; out.append(stem)
            if len(stem) > 3 and stem[-1] == stem[-2]: out.append(stem[:-1])      # mapped -> map
    return out
def everyday(w): return max(zipf_frequency(f, 'en') for f in forms(w)) >= EVERYDAY

G = data.get('glossary') or {'entries': [], 'unreachable': [], 'search': False, 'page': ''}
entries = G['entries']; ids = {e['id'] for e in entries}
gwords, gcaps = set(), set()
for e in entries:
    for w in WORD.findall(e['term']):
        gwords.update(forms(w.lower().replace('’', "'")))
    gcaps.update(CAPS.findall(e['term'])); gcaps.add(e['term'])
def in_glossary(w): return any(f in gwords for f in forms(w))

problems, notes = [], []
use = collections.defaultdict(lambda: {'n': 0, 'pages': set(), 'mid': 0, 'cap': 0, 'eg': ''})
caps = collections.defaultdict(lambda: {'n': 0, 'pages': set(), 'eg': ''})
pagetext = {}
anywhere = {}       # every word on any page, whatever the scope of the word check: word -> the first page that has it
for page, v in data['pages'].items():
    for raw in [b['prose'] for b in v['blocks'] if not b.get('cite')] + [n['text'] for n in v['names']]:
        for m in WORD.finditer(URL.sub(' ', raw)):
            for part in m.group(0).replace('’', "'").split('-'): anywhere.setdefault(part.strip("'").lower(), page)
for page, v in data['pages'].items():
    chunks = [b['prose'] for b in v['blocks'] if not b.get('cite')] + [n['text'] for n in v['names']]
    pagetext[page] = ' \n '.join(b['text'] for b in v['blocks']) + ' \n ' + ' \n '.join(n['text'] for n in v['names'])
    for raw in chunks:
        t = URL.sub(' ', raw)
        shouting = t.upper() == t      # a label set wholly in capitals holds words, not abbreviations
        for m in WORD.finditer(t if not shouting else t.lower()):
            if SCOPE is not None and page not in SCOPE: break
            for part in m.group(0).replace('’', "'").split('-'):
                if part.endswith("'s"): part = part[:-2]
                part = part.strip("'")
                if len(part) < 2 or part.isupper(): continue
                u = use[part.lower()]; u['n'] += 1; u['pages'].add(page)
                first = m.start() == 0 or t[max(0, m.start() - 2):m.start()] in ('. ', '? ', '! ', ': ')
                if not first: u['mid'] += 1; u['cap'] += part[0].isupper()
                if not u['eg']: u['eg'] = t[max(0, m.start() - 50):m.end() + 40].strip()
        for m in CAPS.finditer('' if shouting else t):
            a = m.group(1); c = caps[a]; c['n'] += 1; c['pages'].add(page)
            if not c['eg']: c['eg'] = t[max(0, m.start() - 50):m.end() + 40].strip()

def near_ok(spec, pages, label):
    """An inline explanation must still be on each page that uses the word."""
    wanted = spec.get('near'); wanted = [wanted] if isinstance(wanted, str) else (wanted or [])
    if not wanted: problems.append(f'{label}: marked as explained where it is used, but vocabulary.json quotes no explaining words ("near")'); return
    for p in sorted(pages):
        if spec.get('pages') and p not in spec['pages']: problems.append(f'{label}: used on {p}, which is not one of the pages its explanation is recorded for'); continue
        low = pagetext[p].lower()
        if not any(n.lower() in low for n in wanted): problems.append(f'{label}: the explanation "{wanted[0]}" is no longer on {p}')
def entry_ok(spec, label):
    to = spec.get('entry', ''); to = to if isinstance(to, list) else [to]
    for e in to:
        if e not in ids: problems.append(f'{label}: vocabulary.json sends it to the glossary entry "{e}", which does not exist')
def decided(spec, pages, label):
    c = spec.get('class')
    if c == 'A': near_ok(spec, pages, label)
    elif c == 'B': entry_ok(spec, label)
    elif c == 'E':
        if not spec.get('why'): problems.append(f'{label}: marked as ordinary with no reason')
    else: problems.append(f'{label}: still marked {c or "undecided"} in vocabulary.json. It needs a definition, an explanation in place, or a reason it needs neither')

rows, new = [], []
for w, u in sorted(use.items()):
    if everyday(w): continue
    spec = next((WORDS[f] for f in forms(w) if f in WORDS), None)
    if spec: decided(spec, u['pages'], f'"{w}"'); rows.append((w, spec.get('class', '?'), spec.get('entry') or spec.get('near') or spec.get('why', ''), u)); continue
    if in_glossary(w): rows.append((w, 'B', 'glossary term', u)); continue
    if w in NAMES or (u['mid'] and u['cap'] >= 0.8 * u['mid']): rows.append((w, 'E', 'name', u)); continue
    new.append((w, u)); rows.append((w, 'NEW', '', u))
for a, c in sorted(caps.items()):
    spec = WORDS.get(a) or WORDS.get(a.rstrip('s'))
    if a in SENSES: continue
    if spec: decided(spec, c['pages'], f'"{a}"'); rows.append((a, spec.get('class', '?'), spec.get('entry') or spec.get('near') or spec.get('why', ''), c)); continue
    if a in gcaps or a.rstrip('s') in gcaps: rows.append((a, 'B', 'glossary term', c)); continue
    new.append((a, c)); rows.append((a, 'NEW', '', c))
for w, u in new:
    problems.append(f'new {"abbreviation" if w.isupper() or re.search(r"[A-Z].*[A-Z]", w) else "word"} "{w}" ({u["n"]} on {len(u["pages"])} page{"s" if len(u["pages"]) != 1 else ""}, first on {sorted(u["pages"])[0]}): …{u["eg"]}…')

for phrase, spec in PHRASES.items():
    alts = [phrase] + spec.get('also', [])
    rx = re.compile(r'(?<![A-Za-z])(?:' + '|'.join(re.escape(x) for x in alts) + r')(?![A-Za-z])', re.I)
    pages = {p for p, t in pagetext.items() if rx.search(t)}
    if not pages: notes.append(f'the phrase "{phrase}" is in vocabulary.json but no page uses it now'); continue
    decided(spec, pages, f'the phrase "{phrase}"')
    rows.append((phrase, spec.get('class', '?'), spec.get('entry') or spec.get('near') or spec.get('why', ''), {'n': sum(len(rx.findall(pagetext[p])) for p in pages), 'pages': pages, 'eg': ''}))
for token, spec in SENSES.items():
    allowed = spec.get('only_in', {})
    for e in allowed.values():
        if e and e not in ids: problems.append(f'"{token}": its meaning "{e}" has no glossary entry')
    rx = re.compile(r'(?<![A-Za-z0-9])' + re.escape(token) + r'(?![A-Za-z0-9])')
    pages = set()
    for p, t in pagetext.items():
        low = t.lower()
        spans = [(m.start(), m.end()) for full in allowed for m in re.finditer(re.escape(full.lower()), low)]
        for m in rx.finditer(t):
            pages.add(p)
            if not any(a <= m.start() and m.end() <= b for a, b in spans):
                problems.append(f'"{token}" stands alone on {p}, so a reader cannot tell which meaning applies: …{t[max(0, m.start() - 40):m.end() + 30].strip()}…')
    rows.append((token, 'D', 'always inside: ' + ', '.join(allowed), {'n': caps.get(token, {'n': 0})['n'], 'pages': pages, 'eg': ''}))

# The glossary itself
if not entries: problems.append('no glossary page was found in sitemap.xml')
seen_id, seen_term = {}, {}
plain = lambda s: re.sub(r'\s+', ' ', html.unescape(s)).strip()
for e in entries:
    if not e['id']: problems.append(f'glossary: "{e["term"]}" has no id, so nothing can link to it')
    elif e['id'] in seen_id: problems.append(f'glossary: the id {e["id"]} is used by "{seen_id[e["id"]]}" and "{e["term"]}"')
    seen_id[e['id']] = e['term']
    k = e['term']
    if k in seen_term: problems.append(f'glossary: "{e["term"]}" is defined twice')
    seen_term[k] = e
    lead = next((ch for ch in e['term'] if ch.isalnum()), '').upper()
    if e['letter'] != lead: problems.append(f'glossary: "{e["term"]}" is filed under {e["letter"] or "no letter"}, not {lead}')
    if not e['text'].strip(): problems.append(f'glossary: "{e["term"]}" has no definition')
    if re.search(r'(^|[\s(])1\.\s.+\s2\.\s', e['text']): problems.append(f'glossary: "{e["term"]}" gives two numbered meanings in one entry. Give each meaning its own entry, named in full')
    for l in e['links']:
        if l not in ids: problems.append(f'glossary: "{e["term"]}" links to #{l}, which is not an entry')
by_id = {e['id']: e for e in entries}
def pointer(e):
    """Does this entry do nothing but send the reader somewhere else?"""
    rest = re.sub(r'\bSee( also)?\b[^.]*\.?', ' ', e['text'])
    return bool(e['links']) and len(WORD.findall(rest)) < 3
for e in entries:
    if pointer(e):
        for l in e['links']:
            t = by_id.get(l)
            if t and pointer(t): problems.append(f'glossary: "{e["term"]}" only points to "{t["term"]}", which only points on again. Neither explains the term')
for u in G.get('unreachable', []): problems.append(f'glossary: "{u["term"]}" cannot be reached by {u["how"]}')
# The search, typed with the words the pages use
term_of = {e['id']: e['term'] for e in entries}
tried = G.get('searches')
if entries and G.get('search') and tried is None: notes.append('this text was saved before the search was tested with the words the pages use. Run without --from to test it')
for t in tried or []:
    for gid in t['missing']:
        got = ', '.join(term_of.get(i, i) for i in t['shown']) + (' and more' if t['n'] > len(t['shown']) else '')
        problems.append(f'glossary search: typing "{t["q"]}" does not bring up "{term_of.get(gid, gid)}" ({t["why"]}). It shows {got or "nothing"}. Send the word to the entry in vocabulary.json and run python3 scripts/glossary-add.py --sync')
# The heading a reader typed leads the results, with or without the full stop that ended its sentence
for t in G.get('notFirst', []):
    how = 'typed with a full stop' if t['q'] != t['term'] else 'typed as its heading'
    problems.append(f'glossary search: "{t["term"]}", {how}, does not come first. "{t["got"]}" comes first. Results must show in the order the search scores them (js/glossary.js)')
if G.get('order') == 'changed': problems.append('glossary search: after a search is cleared, the entries are not back in their own order. The two lists must read A to Z again (home() in js/glossary.js)')
fr = G.get('fragment')
if fr:
    if fr['stale']: problems.append(f'glossary search: with the address at {fr["stale"]}, typing a search leaves that link in the address. A copied or reloaded address would jump back to it (apply() in js/glossary.js)')
    if not fr['seen']: problems.append(f'glossary search: during a search, a link to #{fr["b"]} does not show that entry. A link to a definition must clear the search')
# The table kept by hand: what a reader might type and the entry that must lead
tested = G.get('cases')
if tested is None and (ROOT / 'glossary-cases.json').exists() and G.get('search'): notes.append('this text was saved before glossary-cases.json was tested. Run without --from to test it')
for t in tested or []:
    got = ', '.join(term_of.get(i, i) for i in t['shown']) + (' and more' if t['n'] > len(t['shown']) else '')
    for w in t['wrong']:
        if w == 'first': problems.append(f'glossary case: typing "{t["q"]}" must bring up "{term_of.get(t["first"], t["first"])}" first. It shows {got or "nothing"} (glossary-cases.json)')
        elif w.startswith('missing '): problems.append(f'glossary case: typing "{t["q"]}" must also show "{term_of.get(w[8:], w[8:])}". It shows {got or "nothing"} (glossary-cases.json)')
        elif w.startswith('unwanted '): problems.append(f'glossary case: typing "{t["q"]}" must not show "{term_of.get(w[9:], w[9:])}". It shows {got} (glossary-cases.json)')
        elif w == 'only': problems.append(f'glossary case: typing "{t["q"]}" must show only what the table lists. It shows {got} (glossary-cases.json)')
        else: problems.append(f'glossary case: typing "{t["q"]}" should find nothing. It shows {got} (glossary-cases.json)')
    if t['page'] and t['onPage'] is False: problems.append(f'glossary case: {t["page"]} no longer has the words "{t["q"]}". Point the case at a page that has them, or mark it "variant" (glossary-cases.json)')
    for i in [t['first']] + t['also']:
        if i and i not in ids: problems.append(f'glossary case: "{t["q"]}" names the entry {i}, which does not exist (glossary-cases.json)')
# The entry's other search words are the register's, word for word
def register_also():
    out, after = {}, {}
    for group in (WORDS, PHRASES):
        for name, spec in group.items():
            if spec.get('class') != 'B': continue
            to = spec.get('entry'); to = to if isinstance(to, list) else [to]
            for n, gid in enumerate(to):
                for w in [name] + spec.get('also', []):
                    if w not in out.setdefault(gid, []): out[gid].append(w)
                    if n and w not in after.setdefault(gid, []): after[gid].append(w)
    return out, after
if entries and not G.get('search'): notes.append('the glossary page has no search box, so reaching entries by search was not tested')
gfile = next((f for f in (ROOT / 'glossary' / 'index.html', ROOT / 'glossary.html') if f.exists()), None)
if gfile:
    want_also, want_after = register_also()
    for gid, attrs, term in re.findall(r'<dt id="([^"]+)"([^>]*)>(.*?)</dt>', gfile.read_text(encoding='utf-8'), re.S):
        m = re.search(r'data-also="([^"]*)"', attrs); have = html.unescape(m.group(1)).split('|') if m else []
        want = [w for w in want_also.get(gid, []) if w.casefold() != plain(re.sub(r'<[^>]+>', '', term)).casefold()]
        if have != want: problems.append(f'glossary: the other search words for "{plain(re.sub(r"<[^>]+>", "", term))}" are {have or "none"} on the page and {want or "none"} in vocabulary.json. Run python3 scripts/glossary-add.py --sync')
        m = re.search(r'data-after="([^"]*)"', attrs); have = html.unescape(m.group(1)).split('|') if m else []
        if have != want_after.get(gid, []): problems.append(f'glossary: "{plain(re.sub(r"<[^>]+>", "", term))}" is marked as a second meaning of {have or "nothing"} on the page and of {want_after.get(gid) or "nothing"} in vocabulary.json. Run python3 scripts/glossary-add.py --sync')
    m = re.search(r'"hasDefinedTerm"\s*:\s*(\[.*?\])\s*\}', gfile.read_text(encoding='utf-8'), re.S)
    if m:
        try:
            listed = {plain(t['name']): plain(t.get('description', '')) for t in json.loads(m.group(1))}
            on_page = {plain(e['term']): plain(e['text']) for e in entries}
            for t in sorted(set(on_page) - set(listed)): problems.append(f'glossary: "{t}" is on the page but not in the list search engines read (JSON-LD)')
            for t in sorted(set(listed) - set(on_page)): problems.append(f'glossary: "{t}" is in the list search engines read (JSON-LD) but not on the page')
            for t in sorted(set(listed) & set(on_page)):
                # The page may add a closing sentence that sends the reader to another page
                if on_page[t] != listed[t]: problems.append(f'glossary: "{t}" is defined one way on the page and another way in the list search engines read (JSON-LD)')
        except ValueError: problems.append('glossary: the list search engines read (JSON-LD) could not be read')
for page, v in data['pages'].items():
    for l in v['links']:
        m = re.search(r'#(g-[\w-]+)$', l['href'])
        if m and m.group(1) not in ids: problems.append(f'{page}: the link "{l["text"]}" goes to the glossary entry #{m.group(1)}, which does not exist')
    for a in v.get('abbr', []):
        if not a['title']: problems.append(f'{page}: <abbr>{a["text"]}</abbr> has no expansion')
used = set(use) | set(caps)
for w in WORDS:
    if w not in used and not any(f in used for f in forms(w.lower())) and not any(w in forms(x) for x in used):
        # "No page uses it" is only true of the whole site. Where the word check covers some pages (scope), say which is meant
        where = next((anywhere[f] for f in [w.lower()] + forms(w.lower()) if f in anywhere), None) or next((p for x, p in anywhere.items() if w.lower() in forms(x)), None)
        if where: notes.append(f'"{w}" is in vocabulary.json and is still on the site ({where}), outside the pages whose words are checked. Keep it')
        else: notes.append(f'"{w}" is in vocabulary.json but no page uses it now')

if draft:
    out = {w: {'class': 'C', 'n': u['n'], 'pages': sorted(u['pages'])[:4], 'eg': u['eg']} for w, u in new}
    print(json.dumps(out, indent=1, ensure_ascii=False)); sys.exit(0)

if report:
    by = collections.Counter(r[1] for r in rows)
    L = ['# Vocabulary reconciliation: ' + (data.get('site') or ROOT.name), '',
         f'{len(data["pages"])} pages read, {len(use)} different words and {len(caps)} different abbreviations in capitals. {len(entries)} glossary entries.', '',
         'Words that are common in everyday English are not listed. Classes: A explained where it is used. B defined in the glossary. D an abbreviation with more than one meaning, pinned to fuller terms. E ordinary, with the reason. NEW not yet decided.', '',
         '| Class | Count |', '|---|---|'] + [f'| {k} | {n} |' for k, n in sorted(by.items())] + ['',
         '| Word or abbreviation | Class | How a reader finds the meaning | Uses | Pages |', '|---|---|---|---|---|']
    for w, c, how, u in sorted(rows, key=lambda r: (r[1] == 'E', r[0].lower())):
        L.append(f'| {w} | {c} | {str(how).replace("|", "/")} | {u["n"]} | {len(u["pages"])} |')
    L += ['', '## Glossary entries', '', '| Term | Definition |', '|---|---|'] + [f'| {e["term"]} | {e["text"].replace("|", "/")} |' for e in entries]
    Path(report).write_text('\n'.join(L) + '\n', encoding='utf-8')

for n in notes: print('note: ' + n)
if problems:
    print(f'Vocabulary check failed: {len(problems)} problem{"s" if len(problems) != 1 else ""}.')
    for p in problems: print('  - ' + p)
    sys.exit(1)
by = collections.Counter(r[1] for r in rows)
print(f'Vocabulary check passed: {len(data["pages"])} pages, {len(use)} different words, {len(caps)} abbreviations in capitals, {len(entries)} glossary entries. '
      f'Every unusual word and abbreviation is in the glossary ({by["B"]}), explained where it is used ({by["A"]}), pinned to one meaning ({by["D"]}) or recorded as ordinary with a reason ({by["E"]}). '
      'Every glossary entry can be reached by search and by letter, and every glossary link lands on an entry. '
      + (f'Typed into the search box, {len(tried)} words and phrases the pages use each bring up the entry a reader needs. ' if tried else '')
      + (f'Every heading comes first when it is typed, with or without a full stop after it. The {len(tested)} searches kept by hand in glossary-cases.json each lead with their entry. ' if tested else '')
      + (f'Words were checked on {len(SCOPE)} page{"s" if len(SCOPE) != 1 else ""} only ({", ".join(SCOPE)}), as vocabulary.json sets out; abbreviations on every page. ' if SCOPE is not None else '')
      + 'This shows a meaning can be found. It does not show the meaning is easy to understand: a person judges that.')
