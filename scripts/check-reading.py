#!/usr/bin/env python3
"""
Measures how hard each section of each page is to read, and checks that every section above a
lower-secondary reading level has a plain summary beside it (WCAG 2.2 success criterion 3.1.5
Reading Level, Level AAA; technique G86). The same file runs on jayspudvilas.com, glasscase.org
and lightkey.org. Each site records its summaries in vocabulary.json under "reading".

Usage:   python3 scripts/check-reading.py                 check every page
         python3 scripts/check-reading.py --report FILE   also write the table (Markdown)
         python3 scripts/check-reading.py --from FILE     reuse text saved by page-text.js
         python3 scripts/check-reading.py --hard 12       also list the 12 hardest sentences
Needs:   node scripts/page-text.js (Playwright)

WHAT IT MEASURES
  Only running text in the main part of each page: paragraphs, list items, definitions and table
  cells that hold a sentence. Headings, buttons, labels, menus, addresses, code and citations are
  left out. So is a short line that does not end in a full stop: that is a label or a title. Text is grouped by the heading it sits under. A fold inside a section and a table
  inside a section are measured on their own, so a hard table cannot hide behind easy paragraphs.
  A whole-page figure is never used. Names of people, places, organisations and laws are taken
  out first, as the criterion allows ("after removal of proper names and titles").

  For each group it works out three school-grade formulas. Each turns sentence length and word
  length into a school year:
    FK   Flesch-Kincaid grade (words per sentence, syllables per word)
    ARI  Automated Readability Index (words per sentence, letters per word)
    CLI  Coleman-Liau index (letters and sentences per 100 words)
  The site's yardstick is the middle one of the three. Lower secondary school ends with year 9.
  A text written for year 9 scores from 9.0 to 9.9, so a group passes when it scores under 10.0
  and is over the limit at 10.0 or more. Groups under 40 words are reported but not judged: the
  formulas are unreliable on so little text.

  It also counts the specialist terms in each group (glossary terms and the words and phrases in
  vocabulary.json) per 100 words. A section of short sentences can still be hard when it is dense
  with ideas the reader has not met. A formula cannot see that, so the count is shown beside the
  grade for a person to weigh.

WHAT COUNTS AS SUPPORT
  A group over the limit passes only if vocabulary.json names a plain summary for it: the id of a
  block on the same page, with a note ("covers") of what the summary takes in. Someone writes that
  note after reading the summary against the section. The check measures the summary's reading
  level and fails if the note is missing. It cannot tell whether the summary says what the section
  says. That is a text summary under technique G86. Nothing is removed from the full text.

THE METHOD, AND ITS LIMITS
  - The pass mark is this site's own method, not a W3C figure: the middle of three formulas, under
    10.0. The criterion itself names no formula.
  - Parts under 40 words are judged together with the other small parts under the same heading.
    A group still under 40 words is not judged. Any such group that scores at year 10 or above is
    listed at the end of every run, so a person reads it.
  - A formula rewards short words and short sentences. A short sentence built on an idea the
    reader has not met scores as easy. The count of specialist terms is shown to help a person
    spot that, and it does not change the result.

WHAT IT CANNOT TELL
  Whether a real reader in year 8 or 9 understands the section. A formula counts letters and
  full stops. It does not know which ideas are new to the reader. That judgement belongs to a
  person, ideally a teacher or a test reader.
"""
import collections, json, re, statistics, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
args = sys.argv[1:]
def opt(name):
    if name in args:
        i = args.index(name); v = args[i + 1] if i + 1 < len(args) else ''; del args[i:i + 2]; return v
    return None
src, report, hard = opt('--from'), opt('--report'), int(opt('--hard') or 0)
if src: data = json.loads(Path(src).read_text(encoding='utf-8'))
else:
    run = subprocess.run(['node', str(ROOT / 'scripts' / 'page-text.js')], capture_output=True, text=True)
    if run.returncode: sys.exit(run.stderr or 'page-text.js failed')
    data = json.loads(run.stdout)
regf = ROOT / 'vocabulary.json'
reg = json.loads(regf.read_text(encoding='utf-8')) if regf.exists() else {}
R = reg.get('reading', {}); YEAR = int(R.get('limit', 9)); LIMIT = YEAR + 0.999; SUPPORT = R.get('summaries', {}); SMALL = 40

PROSE = {'p', 'li', 'dd', 'td', 'th', 'blockquote', 'div', 'span', 'figcaption'}
URL = re.compile(r"\S*(?:@|://|www\.|\.(?:com|org|au|gov|net|io|uk|eu|edu|html|php|pdf)\b)\S*|\S+/\S+/\S*")
WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[’'\-](?=[^\W\d_]))*")
def syllables(w):
    w = w.lower().strip("'’")
    if len(w) <= 3: return 1
    w = re.sub(r"(?:[^laeiouy]es|[^aeiouytd]ed|[^aeiouyl]e)$", lambda m: m.group(0)[0], w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]+", w)))
def sentences(text):
    text = URL.sub(' ', text.replace('\u2063', ' '))
    parts = re.split(r"(?<=[.!?])[\"”’)]*\s+(?=[\"“‘(]?[A-Z0-9])", text)
    return [p for p in (x.strip() for x in parts) if len(WORD.findall(p)) >= 3]
def plain_words(sentence):
    """The words that count: no names (a capital inside the sentence), no figures."""
    out = []
    for i, m in enumerate(WORD.finditer(sentence)):
        w = m.group(0)
        if i and w[0].isupper(): continue
        out.append(w)
    return out
def grade(sents):
    words = [w for s in sents for w in plain_words(s)]
    if not words or not sents: return None
    n, s = len(words), len(sents)
    letters = sum(len(re.sub(r"[^A-Za-z]", "", w)) for w in words); syl = sum(syllables(w) for w in words)
    fk = 0.39 * n / s + 11.8 * syl / n - 15.59
    ari = 4.71 * letters / n + 0.5 * n / s - 21.43
    cli = 0.0588 * (letters / n * 100) - 0.296 * (s / n * 100) - 15.8
    return {'words': n, 'sentences': s, 'fk': fk, 'ari': ari, 'cli': cli, 'grade': statistics.median([fk, ari, cli]), 'asl': n / s}

terms = set()
for e in (data.get('glossary') or {}).get('entries', []): terms.add(re.sub(r"\s*\(.*?\)", "", e['term']).lower())
terms |= {k.lower() for k, v in reg.get('words', {}).items() if v.get('class') in ('A', 'B')} | {k.lower() for k in reg.get('phrases', {})}
terms = sorted((t for t in terms if len(t) > 2), key=len, reverse=True)
TERM = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(t) for t in terms) + r")s?(?![A-Za-z])", re.I) if terms else None

groups, by_id, allsent, parent = collections.OrderedDict(), {}, [], {}
for page, v in data['pages'].items():
    for b in v['blocks']:
        if b['region'] != 'main' or b.get('cite') or b['tag'] not in PROSE: continue
        ss = sentences(b['prose'])
        if not ss: continue
        # Running text ends in a full stop or is long. A short line with neither is a label or the title of a law.
        if not re.search(r'[.!?:;]["”’)]*$', b['prose']) and len(WORD.findall(b['prose'])) < 10: continue
        if b.get('id'): by_id[(page, b['id'])] = ss
        if 'plain-summary' in b.get('cls', '').split(): continue      # a summary supports a section; it is measured on its own
        part = ' (table)' if b['tag'] in ('td', 'th') else ''
        fold = b.get('fold', '')
        if fold and fold not in (b['section'], b.get('h2', '')): part = f' › {fold}' + part
        key = (page, b.get('sectionId', ''), (b['section'] or '(top of page)') + part)
        groups.setdefault(key, []).extend(ss)
        top = fold if fold and fold not in (b['section'], b.get('h2', '')) else b.get('h2') or b['section'] or '(top of page)'
        parent.setdefault(key, (page, 'short:' + top, top + ' (short parts together)'))
        for s in ss: allsent.append((page, b['section'], s))

# Short parts are too small to judge alone, so parts under the same heading or fold are judged together.
merged = collections.OrderedDict()
for key, ss in groups.items():
    small = sum(len(plain_words(s)) for s in ss) < SMALL
    merged.setdefault(parent[key] if small else key, []).extend(ss)
groups = merged
rows, problems, short = [], [], 0
for (page, sid, name), ss in groups.items():
    g = grade(ss)
    if not g: continue
    text = ' '.join(ss); hits = TERM.findall(text) if TERM else []
    g['density'] = 100 * len(hits) / max(1, g['words']); g['terms'] = [t for t, _ in collections.Counter(h.lower() for h in hits).most_common(4)]
    key = f'{page}#{sid}' + (name[name.index(' › '):] if ' › ' in name else '') + (' (table)' if name.endswith('(table)') and ' › ' not in name else '')
    state = 'ok'
    if g['words'] < SMALL: state = 'short'; short += 1
    elif g['grade'] > LIMIT:
        sup = SUPPORT.get(key)
        if sup and not str(sup.get('covers', '')).strip(): state = 'over'; problems.append(f'{key}: a plain summary is recorded with no note of what it covers. Read it against the section and write the note ("covers")'); sup = None; rows.append((page, name, g, state, key)); continue
        if not sup: state = 'over'; problems.append(f'{key} "{name}": year {g["grade"]:.1f} ({g["words"]} words), over year {YEAR}, and no plain summary is recorded for it')
        else:
            ss2 = by_id.get((page, sup.get('by', '')))
            g2 = grade(ss2) if ss2 else None
            if not g2: state = 'over'; problems.append(f'{key}: its plain summary #{sup.get("by")} is not on the page')
            elif g2['grade'] > LIMIT: state = 'over'; problems.append(f'{key}: its plain summary #{sup["by"]} reads at year {g2["grade"]:.1f}, over year {YEAR}')
            else: state = f'summary (year {g2["grade"]:.1f})'
    rows.append((page, name, g, state, key))
for key in SUPPORT:
    if not any(r[4] == key for r in rows): print(f'note: vocabulary.json records a plain summary for {key}, which is no longer a measured section')

if report:
    L = ['# Reading level by section: ' + (data.get('site') or ROOT.name), '',
         f'Yardstick: the middle of three school-grade formulas (FK, ARI, CLI), names removed. Pass at year {YEAR} or under. Groups under {SMALL} words are not judged. "Terms" is specialist terms per 100 words.', '',
         '| Page | Section | Words | Words a sentence | FK | ARI | CLI | Year | Terms | Result |', '|---|---|---|---|---|---|---|---|---|---|']
    for page, name, g, state, key in rows:
        L.append(f'| {page} | {name} | {g["words"]} | {g["asl"]:.0f} | {g["fk"]:.1f} | {g["ari"]:.1f} | {g["cli"]:.1f} | **{g["grade"]:.1f}** | {g["density"]:.1f} | {state} |')
    Path(report).write_text('\n'.join(L) + '\n', encoding='utf-8')
if hard:
    scored = []
    for page, sec, s in allsent:
        g = grade([s])
        if g and g['words'] >= 12: scored.append((g['grade'], page, sec, s))
    for gr, page, sec, s in sorted(scored, reverse=True)[:hard]: print(f'  year {gr:4.1f}  {page} › {sec[:40]}: {s[:230]}')

for page, name, g, state, key in rows:
    if state == 'short' and g['grade'] >= YEAR + 1: print(f'read by hand: {page} "{name}" is too short to judge ({g["words"]} words) and scores year {g["grade"]:.1f}')
judged = [r for r in rows if r[3] != 'short']
over = [r for r in judged if r[2]['grade'] > LIMIT]
if '--list' in args:
    for page, name, g, state, key in rows:
        if g['grade'] > LIMIT - 1.0: print(f'  {g["grade"]:5.1f} fk{g["fk"]:5.1f} ari{g["ari"]:5.1f} cli{g["cli"]:5.1f} w{g["words"]:5d} asl{g["asl"]:5.1f} terms{g["density"]:5.1f} {state:8s} {key}  {name[:60]}')
if problems:
    print(f'Reading level check failed: {len(problems)} section{"s" if len(problems) != 1 else ""} over year {YEAR} with no plain summary.')
    for p in problems: print('  - ' + p)
    sys.exit(1)
print(f'Reading level check passed: {len(judged)} sections measured on {len(data["pages"])} pages ({short} more were too short to judge). '
      f'{len(judged) - len(over)} read at year {YEAR} or under on the middle of three formulas. {len(over)} read above it and each has a plain summary at year {YEAR} or under. '
      'These are formula results. They do not show that a reader understands the ideas, or that a summary says what its section says: a person judges both.')
