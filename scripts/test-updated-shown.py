#!/usr/bin/env python3
"""Tests for check-updated-shown.py: each case is a page the check must fail, or one it must pass.

  python3 scripts/test-updated-shown.py

The pages are made here, so the test does not depend on what the site says today. A case counts as
caught only when the check gives the reason the case was written for.
"""
import importlib.util, re, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location('c', Path(__file__).resolve().parent / 'check-updated-shown.py')
c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
read = lambda t: c.words(re.sub(r'<[^>]*data-updated="[^"]*"[^>]*>.*?</\w+>', ' ', t, flags=re.S))
TODAY = (2027, 1, 20)

def legal(top, rows, body='We keep no account details.'):
    rows = ''.join(f'<tr><th><b>{d}</b><span>{what}</span></th><td>Nothing changed for you.</td></tr>' for d, what in rows)
    return (f'<main><p data-updated="self">Last updated: {top}. <a href="#history">What changed</a></p><p>{body}</p>'
            f'<details id="history"><summary>History</summary><table>{rows}</table></details></main>')

def guide(top, notes, body='Ask within 30 days.'):
    notes = ''.join(f'<h3>{head}</h3><ul><li>{what}</li></ul>' for head, what in notes)
    return f'<main><p>{body}</p><dl><dt>Last updated</dt><dd data-updated="self">{top}</dd><dt>What changed</dt><dd data-version-history>{notes}</dd></dl></main>'

OLD = [('24 December 2026', 'Analytics is switched off on the new page.')]
BASE = legal('24 December 2026', OLD)
G_OLD = [('Alpha 0.2, 21 December 2026', 'First version of the guide for every state.')]
G_BASE = guide('21 December 2026', G_OLD)
cases = [
    # (name, page, base, words the reason must hold, or None for a page that must pass)
    ('the screenshot of 29 December: date moved, newest entry a week older', legal('29 December 2026', OLD), BASE, 'Say what changed on 29 December 2026'),
    ('an entry newer than the date at the top', legal('24 December 2026', [('5 January 2027', 'The footer link was renamed for every page.')] + OLD), BASE, 'Move the date'),
    ('a date with no history at all', '<main><p data-updated="self">Last updated: 5 January 2027</p><p>Text.</p></main>', None, 'has no list of changes'),
    ('a link to a history that is not on the page', '<main><p data-updated="self">Last updated: 5 January 2027 <a href="#gone">What changed</a></p></main>', None, 'which is not on the page'),
    ('a history with no dated entry', legal('5 January 2027', []), None, 'holds no dated change'),
    ('a date inside a sentence is not an entry', legal('5 January 2027', [('24 December 2026', 'The new rule starts on 5 January 2027 for everyone here.')]), BASE, 'Say what changed on 5 January 2027'),
    ('a date in the future', legal('3 March 2027', [('3 March 2027', 'The footer link was renamed for every page.')] + OLD), BASE, 'has not come yet'),
    ('an entry that says nothing', guide('5 January 2027', [('5 January 2027', 'Updated.')] + G_OLD), G_BASE, 'does not say what changed'),
    ('today\u2019s entry reworded instead of added to',
     legal('5 January 2027', [('5 January 2027', 'Nothing of note happened on this page today.')] + OLD),
     legal('5 January 2027', [('5 January 2027', 'The footer link was renamed for every page.')] + OLD), 'changed or removed after it was published'),
    ('an entry copied from the one before', legal('5 January 2027', [('5 January 2027', 'Analytics is switched off on the new page.')] + OLD), BASE, 'repeats another entry'),
    ('an old entry reworded', legal('5 January 2027', [('5 January 2027', 'The footer link was renamed for every page.'), ('24 December 2026', 'Analytics was never on.')]), BASE, 'changed or removed after it was published'),
    ('an old entry removed', legal('5 January 2027', [('5 January 2027', 'The footer link was renamed for every page.')]), BASE, 'changed or removed after it was published'),
    ('the text changed and the history did not', legal('24 December 2026', OLD, body='We keep your account details for ten years.'), BASE, 'its text changed'),
    ('a second change on the same day with no new words in the history',
     legal('5 January 2027', [('5 January 2027', 'The footer link was renamed for every page.')] + OLD, body='We now sell your details.'),
     legal('5 January 2027', [('5 January 2027', 'The footer link was renamed for every page.')] + OLD), 'its text changed'),
    ('a month-only history after the check began', guide('5 January 2027', [('v0.6 (January 2027)', 'New worked example for the second stage.')]), None, 'gives only the month'),
    ('a month-only history naming the wrong month', guide('27 December 2026', [('v0.5 (November 2026)', 'New worked example for the second stage.')]), None, 'newest change'),
    ('a guide whose deadline changed with no note', guide('21 December 2026', G_OLD, body='Ask within 60 days.'), G_BASE, 'its text changed'),
    ('a date shown in the text without the mark', '<main><p>Last updated: 5 January 2027</p></main>', None, 'without the data-updated'),
    ('a page that drops its date line and its history to get out of the check', '<main><p>We now sell your details.</p></main>', BASE, 'shows no date now'),
    ('a page that keeps its history and drops only the date line', BASE.replace(' data-updated="self"', '').replace('Last updated: 24 December 2026. ', ''), BASE, 'shows no date now'),
    # pages that must pass
    ('an unchanged page', BASE, BASE, None),
    ('a new dated entry for a change of text', legal('5 January 2027', [('5 January 2027', 'The footer link was renamed for every page.')] + OLD, body='New text.'), BASE, None),
    ('a second change on the same day, added to that day\u2019s entry',
     legal('5 January 2027', [('5 January 2027', 'The footer link was renamed for every page. The contact address changed too.')] + OLD, body='Write to the new address.'),
     legal('5 January 2027', [('5 January 2027', 'The footer link was renamed for every page.')] + OLD), None),
    ('a change between releases, noted without a new version', guide('5 January 2027', [('5 January 2027', 'A link in step 2 was replaced with the new address.')] + G_OLD, body='Ask within 30 days. See the form.'), G_BASE, None),
    ('a dated change added above versions that give only their month',
     guide('5 January 2027', [('5 January 2027', 'The page now says a browser can remove saved notes.'), ('v0.5 (December 2026)', 'New worked example for the second stage.')], body='Print what you want to keep.'),
     guide('27 December 2026', [('v0.5 (December 2026)', 'New worked example for the second stage.')]), None),
    ('a version that gives only its month, reworded after it was published',
     guide('5 January 2027', [('5 January 2027', 'The page now says a browser can remove saved notes.'), ('v0.5 (December 2026)', 'Nothing much.')]),
     guide('27 December 2026', [('v0.5 (December 2026)', 'New worked example for the second stage.')]), 'changed or removed after it was published'),
    ('a month-only history from before the check began', guide('27 December 2026', [('v0.5 (December 2026)', 'New worked example for the second stage.')]), None, None),
    ('a page with no date of its own', '<main><p>Text only.</p></main>', None, None),
    ('a card that shows another page\u2019s date', '<main><p data-updated="/legal/">Last updated: 5 January 2027</p></main>', None, None),
]
ok = 0
for name, page, base, want in cases:
    got = c.check_page('page.html', page, read, base, [], TODAY)
    good = (not got) if want is None else any(want in g for g in got)
    ok += good
    print(('ok   ' if good else 'WRONG'), name, '' if good else f'-> {got}')
print(f'\n{ok} of {len(cases)} cases as expected.')
sys.exit(0 if ok == len(cases) else 1)
