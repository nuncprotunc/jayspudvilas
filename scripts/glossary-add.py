#!/usr/bin/env python3
"""
Adds, replaces or removes glossary entries and keeps the rest of the glossary page in step.
The same file runs on jayspudvilas.com, glasscase.org and lightkey.org.

Usage:   python3 scripts/glossary-add.py changes.json          make the changes
         python3 scripts/glossary-add.py changes.json --check  say what would change, write nothing
         python3 scripts/glossary-add.py --sync                only rebuild the list and the count

changes.json is a list. Each item is one of:
  {"section": "abbreviations" or "words", "term": "Referrer", "html": "The address of ..."}
      Adds the entry in alphabetical order. The id is made from the term (g-referrer) unless
      "id" is given. If an entry with that id is already there, its term and definition are
      replaced where it stands.
  {"remove": "g-ip"}
      Takes the entry out.
"{site}" in a definition becomes this site's address, such as lightkey.org.

After the changes it rebuilds the list that search engines read (JSON-LD) from the page, puts
the right number in "Showing all N terms", and adds a letter to the A to Z row when a new entry
starts with a letter the row did not have. Then run check-vocabulary.py, which tests the result.

It also writes each entry's other search words (data-also on the term) from vocabulary.json: every
word and phrase the register sends to that entry, with its "also" forms. The glossary search reads
them, so a reader who types "waived" finds Fee waiver. They are never typed into the page by hand:
change vocabulary.json and run this tool (--sync is enough). A word sent to a list of entries has
more than one meaning: the first entry shows first, and the others carry the word in data-after.
"""
import html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = next((f for f in (ROOT / 'glossary' / 'index.html', ROOT / 'glossary.html') if f.exists()), None)
if not PAGE: sys.exit('No glossary page found.')
args = [a for a in sys.argv[1:] if not a.startswith('--')]
CHECK, SYNC = '--check' in sys.argv, '--sync' in sys.argv
SITE = (ROOT / 'CNAME').read_text().strip() if (ROOT / 'CNAME').exists() else ROOT.name
src = PAGE.read_text(encoding='utf-8')
ENTRY = re.compile(r'<div data-letter="([^"]*)"><dt id="([^"]+)"[^>]*>(.*?)</dt><dd[^>]*>(.*?)</dd></div>', re.S)
plain = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))).strip()
key = lambda term: re.sub(r'[^a-z0-9 ]', '', plain(term).casefold())
letter = lambda term: next((c for c in plain(term) if c.isalnum()), '').upper()
slug = lambda term: 'g-' + re.sub(r'[^a-z0-9]+', '-', plain(term).lower()).strip('-')
def line(term, gid, body): return f'<div data-letter="{letter(term)}"><dt id="{gid}">{term}</dt><dd>{body}</dd></div>'

done = []
for ch in (json.loads(Path(args[0]).read_text(encoding='utf-8')) if args and not SYNC else []):
    if 'remove' in ch:
        m = re.search(r'<div data-letter="[^"]*"><dt id="' + re.escape(ch['remove']) + r'"[^>]*>.*?</dd></div>\n?', src, re.S)
        if not m: sys.exit(f'Cannot remove {ch["remove"]}: it is not on the page.')
        src = src[:m.start()] + src[m.end():]; done.append('removed ' + ch['remove']); continue
    term, body = ch['term'], ch['html'].replace('{site}', SITE); gid = ch.get('id') or slug(term)
    m = re.search(r'<div data-letter="[^"]*"><dt id="' + re.escape(gid) + r'"[^>]*>.*?</dd></div>', src, re.S)
    if m: src = src[:m.start()] + line(term, gid, body) + src[m.end():]; done.append('replaced ' + gid); continue
    sec = re.search(r'<section class="[^"]*gloss-section[^"]*" id="' + re.escape(ch['section']) + r'".*?</dl>', src, re.S)
    if not sec: sys.exit(f'No glossary section called {ch["section"]}.')
    at = None
    for e in ENTRY.finditer(src, sec.start(), sec.end()):
        if key(e.group(3)) > key(term): at = e.start(); break
    if at is None: at = src.rindex('</dl>', sec.start(), sec.end())
    src = src[:at] + line(term, gid, body) + '\n' + src[at:]; done.append('added ' + gid)

entries = [(m.group(1), m.group(2), plain(m.group(3)), plain(m.group(4))) for m in ENTRY.finditer(src)]
if len(entries) != len(re.findall(r'<dt[\s>]', src)): sys.exit('Some entries are not written in the usual one-line form, so this tool cannot read them safely.')
ids = [e[1] for e in entries]
dupes = sorted({i for i in ids if ids.count(i) > 1})
if dupes: sys.exit('Two entries share an id: ' + ', '.join(dupes))
for m in re.finditer(r'href="#(g-[\w-]+)"', src):
    if m.group(1) not in ids: sys.exit(f'A definition links to #{m.group(1)}, which is not an entry.')

# The list search engines read: the same terms as the page, each with its whole definition. A shorter
# description was once kept when it was the start of the definition. That dropped conditions added later
# (the NSW Christmas closedown in "Business days", for one), so the two are now always the same words.
jm = re.search(r'("hasDefinedTerm"\s*:\s*)(\[.*?\])(\s*\})', src, re.S)
if jm:
    old = {plain(t['name']): t.get('description', '') for t in json.loads(jm.group(2))}
    new = []
    for _, _, term, text in entries:
        d = old.get(term, '')
        new.append({'@type': 'DefinedTerm', 'name': term, 'description': text})
    indent = re.search(r'\n(\s*)"hasDefinedTerm"', src).group(1)
    body = json.dumps(new, indent=2, ensure_ascii=False).replace('\n', '\n' + indent)
    src = src[:jm.start(2)] + body + src[jm.end(2):]
src = re.sub(r'(Showing all )\d+( terms)', lambda m: f'{m.group(1)}{len(entries)}{m.group(2)}', src)

# A to Z row: one button for each letter in use, in order
row = re.search(r'(<button type="button" data-letter="" aria-pressed="true">All</button>\n)((?:\s*<button type="button" data-letter="[A-Z0-9]" aria-pressed="false">[A-Z0-9]</button>\n)+)', src)
if row:
    pad = re.match(r'\s*', row.group(2)).group(0)
    have = re.findall(r'data-letter="([A-Z0-9])"', row.group(2)); need = sorted({e[0] for e in entries if e[0]})
    if have != need:
        src = src[:row.start(2)] + ''.join(f'{pad}<button type="button" data-letter="{c}" aria-pressed="false">{c}</button>\n' for c in need) + src[row.end(2):]
        done.append('A to Z row now ' + ''.join(need))

# Other search words: from the register, so the search and the word check read one list
def also_from_register():
    """id -> the words and phrases vocabulary.json sends to that entry, in the order they are listed.
    Where a word goes to more than one entry it has more than one meaning (correction, consent, serve).
    The first entry listed is the meaning most readers of this site need. Every later entry gets the
    word in `after` as well, and the search shows it below the first."""
    reg_file = ROOT / 'vocabulary.json'
    reg = json.loads(reg_file.read_text(encoding='utf-8')) if reg_file.exists() else {}
    out, after = {}, {}
    for group in ('words', 'phrases'):
        for name, spec in reg.get(group, {}).items():
            if spec.get('class') != 'B': continue
            to = spec.get('entry'); to = to if isinstance(to, list) else [to]
            for n, gid in enumerate(to):
                for w in [name] + spec.get('also', []):
                    if w not in out.setdefault(gid, []): out[gid].append(w)
                    if n and w not in after.setdefault(gid, []): after[gid].append(w)
    return out, after
ALSO, AFTER = also_from_register()
def with_also(m):
    gid = m.group(2); words = [w for w in ALSO.get(gid, []) if w.casefold() != plain(m.group(4)).casefold()]
    attr = f' data-also="{html.escape("|".join(words), quote=True)}"' if words else ''
    if AFTER.get(gid): attr += f' data-after="{html.escape("|".join(AFTER[gid]), quote=True)}"'
    return f'{m.group(1)}<dt id="{gid}"{attr}>{m.group(4)}</dt>'
before_also = src
src = re.sub(r'(<div data-letter="[^"]*">)<dt id="([^"]+)"([^>]*)>(.*?)</dt>', with_also, src, flags=re.S)
if src != before_also: done.append('search words rewritten from vocabulary.json')
for gid in ALSO:
    if gid not in ids: sys.exit(f'vocabulary.json sends a word to {gid}, which is not an entry.')

print(f'{PAGE.relative_to(ROOT)}: {len(entries)} entries. ' + ('; '.join(done) if done else 'list and count rebuilt'))
if not CHECK: PAGE.write_text(src, encoding='utf-8')
