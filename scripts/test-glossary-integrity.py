#!/usr/bin/env python3
"""Breaks the glossary on purpose, on a copy of the site, and expects each check to fail.

  python3 scripts/test-glossary-integrity.py

The glossary has two promises. The list search engines read (JSON-LD) says exactly what the page says for
every term. And the page shows when it last changed, with an entry for each change. An outside review on
30 December 2026 found definitions whose search-engine copy had lost a later condition, and no date or
history on any glossary. A case counts as caught only when the check gives the reason it was written for.
Nothing here changes the site: every case runs on a copy in a temporary folder or on the page's text.

A third promise was added on 2 January 2027, after an outside review typed 132 words the pages use into
the search and 34 found nothing. The search must bring up the entry for the word a reader met (waived,
served, appeals), and the entry's other search words must be the ones vocabulary.json lists.

A fourth followed the same day, after the same reviewer found that the right entry could sit sixth on
the screen and that a word with two meanings (correction, consent, serve) showed only one. The heading
a reader typed must come first, with or without the full stop that ended its sentence, and the cases in
glossary-cases.json, a table kept by hand and apart from vocabulary.json, must each lead with their entry.
"""
import importlib.util, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
REL = next(f for f in ('glossary/index.html', 'glossary.html') if (ROOT / f).exists())
tmp = Path(tempfile.mkdtemp(prefix='glossary-test-')); SITE = tmp / 'site'
shutil.copytree(ROOT, SITE, ignore=shutil.ignore_patterns('.git', 'node_modules', 'print', 'downloads', '__pycache__', '*.pdf'))
PAGE = SITE / REL; ORIGINAL = PAGE.read_text(encoding='utf-8')
def vocabulary():
    r = subprocess.run(['python3', 'scripts/check-vocabulary.py'], cwd=SITE, capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
results = []
def case(name, new_text, want, check=vocabulary):
    PAGE.write_text(new_text, encoding='utf-8')
    try:
        code, out = check(); ok = (code == 0) if want is None else (code != 0 and want in out)
        results.append((ok, name, '' if ok else out.strip()[-300:]))
    finally: PAGE.write_text(ORIGINAL, encoding='utf-8')
m = re.search(r'("hasDefinedTerm"\s*:\s*)(\[.*?\])(\s*\})', ORIGINAL, re.S); terms = json.loads(m.group(2))
long = next(t for t in terms if t['description'].count('. ') >= 1)                      # a definition with more than one sentence
def with_terms(ts): return ORIGINAL[:m.start(2)] + json.dumps(ts, ensure_ascii=False) + ORIGINAL[m.end(2):]
def case_file(name, rel, change, want):
    """Change another file of the copy, run the check, expect it to fail for `want`, then put the file back."""
    f = SITE / rel; keep = f.read_text(encoding='utf-8'); new = change(keep)
    assert new != keep, f'the test could not change {rel}'
    f.write_text(new, encoding='utf-8')
    try:
        code, out = vocabulary(); ok = code != 0 and want in out
        results.append((ok, name, '' if ok else out.strip()[-300:]))
    finally: f.write_text(keep, encoding='utf-8')
case('the glossary as it is', ORIGINAL, None)
# the search: found by the word a reader met, not only by the letters of the term
case('the other search words are taken off one entry', re.sub(r' data-also="[^"]*"', '', ORIGINAL, count=1), 'other search words for')
case_file('the search goes back to matching letters only', 'js/glossary.js',
          lambda t: t.replace('function rank(x, Q) {', 'function rank(x, Q) { return x.text.indexOf(Q.q) !== -1 ? 1 : 0;', 1), 'glossary search: typing')
case_file('the search stops reading the other words for a term', 'js/glossary.js',
          lambda t: t.replace("list(dt, 'data-also')", "list(dt, 'data-none')", 1), 'glossary search: typing')
# the order: the heading a reader typed comes first, and a word with two meanings leads with the one readers here need
case_file('results are left in page order, so a wrong answer can sit above the right one', 'js/glossary.js',
          lambda t: t.replace('picks.sort(function (a, b) { return ranks[b] - ranks[a] || a - b; });', '', 1), 'does not come first')
case_file('a phrase copied with its full stop is no longer tidied', 'js/glossary.js',
          lambda t: t.replace('var t = tidy(typed)', 'var t = typed', 1), 'typed with a full stop')
case_file('the search stops reading which meaning comes second', 'js/glossary.js',
          lambda t: t.replace("list(dt, 'data-after')", "list(dt, 'data-none')", 1), 'glossary case: typing')
case_file('a cleared search leaves the entries where the search put them', 'js/glossary.js',
          lambda t: t.replace("index.forEach(function (x) { x.home.appendChild(x.el); });", "", 1), 'are not back in their own order')
case_file('an old link to an entry stays in the address during a search', 'js/glossary.js',
          lambda t: t.replace("var hash = (q || letter) && /^#g-/.test(location.hash) ? '' : location.hash;", "var hash = location.hash;", 1), 'leaves that link in the address')
case('the second-meaning marks are taken off the page', re.sub(r' data-after="[^"]*"', '', ORIGINAL), 'is marked as a second meaning')
case_file('the hand-kept table names an entry that is not there', 'glossary-cases.json',
          lambda t: t.replace('"first": "g-', '"first": "g-not-an-entry-', 1), 'which does not exist')
case(f'the search-engine copy of "{long["name"]}" loses its last sentence', with_terms([dict(t, description=t['description'].split('. ')[0] + '.') if t is long else t for t in terms]), 'one way on the page and another way')
case('a term is left out of the search-engine copy', with_terms(terms[1:]), 'is on the page but not in the list')
case('the search-engine copy lists a term the page does not have', with_terms(terms + [{'@type': 'DefinedTerm', 'name': 'Zzz made-up term', 'description': 'Nothing.'}]), 'but not on the page')
# the date and history: the same rules as any dated page, tried on the real glossary
spec = importlib.util.spec_from_file_location('c', ROOT / 'scripts' / 'check-updated-shown.py'); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
read = c.page_text(); top = c.own_date(ORIGINAL)[0]
def shown(new_text):
    def run():
        got = c.check_page(REL, new_text, read, ORIGINAL, [], (top[0], top[1], top[2]))
        return (1 if got else 0), '\n'.join(got)
    return run
dd = re.search(r'(<dt id="g-[^"]+">[^<]+</dt>\s*<dd>)([^<]{30,}?)(</dd>)', ORIGINAL)
changed = ORIGINAL[:dd.start(2)] + 'It means something else now, and nobody was told.' + ORIGINAL[dd.end(2):]
for name, text, want in (
    ('the glossary page as it is, against itself', ORIGINAL, None),
    ('a definition is changed and the history says nothing', changed, 'its text changed'),
    ('the date line is taken off the glossary', re.sub(r'<p class="gloss__updated"[^>]*>.*?</p>', '', ORIGINAL, flags=re.S), 'shows no date now'),
    ('the history is emptied', re.sub(r'(<details class="gloss-changes"[^>]*>.*?<ul>).*?(</ul>)', r'\1\2', ORIGINAL, flags=re.S), 'holds no dated change'),
    ('a published history entry is reworded', re.sub(r'(<details class="gloss-changes"[^>]*>.*?<li>\d+ \w+ \d{4}: )[^<]{20}', r'\1Nothing worth noting was ', ORIGINAL, count=1, flags=re.S), 'changed or removed after it was published'),
):
    code, out = shown(text)(); ok = (code == 0) if want is None else (code != 0 and want in out)
    results.append((ok, name, '' if ok else out[-300:]))
shutil.rmtree(tmp, ignore_errors=True)
for ok, name, out in results: print(('ok   ' if ok else 'WRONG'), name, '' if ok else f'\n      {out}')
good = sum(1 for ok, _, _ in results if ok)
print(f'\n{good} of {len(results)} cases as expected.')
sys.exit(0 if good == len(results) else 1)
