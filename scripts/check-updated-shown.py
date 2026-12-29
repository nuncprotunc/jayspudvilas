#!/usr/bin/env python3
"""A page that says "Last updated: X" must show, on the page, what changed on X.

  python3 scripts/check-updated-shown.py

Written on 30 December 2026. The legal pages of all three sites said "Last updated: 29 December 2026" and
linked to a list whose newest entry was a week older. check-dates.py had moved the date because the text
changed, and nothing made anyone say what changed.

Every page with its own "Last updated" line (marked data-updated="self") has one history: the list the
line links to, or else its corrections list, or else its "What changed" notes. This check holds each page
to these rules.

  1. The date is not in the future (Melbourne time).
  2. The page has a history, and the history has dated entries. Only a date that opens an entry counts:
     a date inside a sentence ("from 1 January 2027") is not the date of a change.
  3. The newest entry has the same date as "Last updated". Older: the change was never written down.
     Newer: the date at the top was not moved.
  4. The newest entry says something, and does not repeat another entry word for word.
  5. Against the main branch: an entry that was already published is still there, word for word.
     To correct one, name it in scripts/history-edits.json with the reason.
  6. Against the main branch: if the page's text changed, the history has a new or longer entry with
     the "Last updated" date. This holds even for a second change on the same day.
  7. A page that shows "Last updated" in its text without the mark fails, so a new page cannot skip this.
  8. Against the main branch: a page that showed its date there still shows it. A page cannot leave this
     check by dropping its date line.

A history that gives only the month ("v0.5 (December 2026)") is accepted for pages last updated on or
before 30 December 2026, when this check began. After that, each change needs its day.

What counts as the page's text is decided by check-dates.py: it leaves out dates that machines write
(the law-watch light, the date of the last accessibility tests), so those never ask for an entry.
This check reads pages. It does not judge whether an entry is a fair account of the change.
"""
import datetime as dt
import html as htmlmod
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
TODAY = dt.datetime.now(ZoneInfo('Australia/Melbourne')).date()
BEGAN = (2026, 12, 30)
MONTHS = {m: i + 1 for i, m in enumerate('January February March April May June July August September October November December'.split())}
NAMES = {v: k for k, v in MONTHS.items()}
DATE = re.compile(r'(\d{1,2})(?:&nbsp;|\s)(' + '|'.join(MONTHS) + r')(?:&nbsp;|\s)(\d{4})')
MONTH = re.compile(r'\((' + '|'.join(MONTHS) + r') (\d{4})\)')
LINE = re.compile(r'<(\w+)[^>]*data-updated="self"[^>]*>(.*?)</\1>', re.S)
START = re.compile(r'>(?:\s|<(?:b|strong)>)*(?:Alpha [\d.]+,\s*)?$')     # the date opens an entry: '<li>30 December 2026: ...'
SKIP = ('print/', 'node_modules/', '.git/', 'release/')
TEMPLATE = re.compile(r'(^|/)(template[^/]*|new-page)\.html$')
CARD = re.compile(r'<(\w+)[^>]*data-updated="[^"]*"[^>]*>.*?</\1>', re.S)
UNMARKED = re.compile(r'Last updated:?\s*\d{1,2}\s+(?:' + '|'.join(MONTHS) + r')\s+\d{4}')


def day(m): return (int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
def show(d): return f'{d[2]} {NAMES[d[1]]} {d[0]}' if d[2] else f'{NAMES[d[1]]} {d[0]}'
def words(s): return ' '.join(htmlmod.unescape(re.sub(r'<[^>]+>', ' ', s)).split())


def own_date(t):
    """The page's own "Last updated" date and the HTML of that line, or (None, None)."""
    for m in LINE.finditer(t):
        d = DATE.search(m.group(2))
        if d: return day(d), m.group(2)
    return None, None


def block(t, line):
    """Where the page keeps its history: (start, end, name), or (None, None, why not)."""
    href = re.search(r'href="#([^"]+)"', line or '')
    places = [('class="corr-log"', 'its list of corrections', ('</ol>',)),
              ('data-version-history', 'its "What changed" notes', ('</dd>', '</section>'))]
    if href:
        i = t.find(f'id="{href.group(1)}"')
        if i < 0: return None, None, f'links to #{href.group(1)}, which is not on the page'
        places.insert(0, (f'id="{href.group(1)}"', 'the list its "What changed" link opens', ('</details>', '</section>')))
    for mark, name, ends in places:
        i = t.find(mark)
        if i < 0: continue
        stops = [x for x in (t.find(e, i) for e in ends) if x > 0]
        return i, (min(stops) if stops else min(len(t), i + 20000)), name
    return None, None, 'has no list of changes. Link the line to one, or add "What changed" notes'


def entries(b):
    """The entries of a history: [(date, words)]. An entry that gives only its month ("v1.1 (December 2026)") has day 0.
    A history can hold both kinds: older versions by the month, newer changes by the day."""
    at = [(m.start(), day(m)) for m in DATE.finditer(b) if START.search(b[max(0, m.start() - 40):m.start()])]
    at = sorted(at + [(m.start(), (int(m.group(2)), MONTHS[m.group(1)], 0)) for m in MONTH.finditer(b)])
    return [(d, words(b[i:(at[n + 1][0] if n + 1 < len(at) else len(b))])) for n, (i, d) in enumerate(at)]


def outside(t, start, end, read):
    """The page's text with its history taken out."""
    return read(t[:start] + t[end:]) if start is not None else read(t)


def check_page(rel, t, read, base=None, allowed=(), today=None):
    """Problems for one page. base is the same page on the main branch, or None for a new page."""
    today = today or (TODAY.year, TODAY.month, TODAY.day)
    top, line = own_date(t)
    if top is None and base is not None and own_date(base)[0]:
        return [f'{rel}: showed "Last updated: {show(own_date(base)[0])}" on the main branch and shows no date now. A page does not leave this check by dropping its date. Put the line and its history back']
    if top is None:
        # a card that shows another page's date (data-updated="/that-page") is checked by check-dates.py
        rest = words(re.sub(r'<(script|style|template)\b.*?</\1>', ' ', CARD.sub(' ', t), flags=re.S)) if 'Last updated' in t else ''
        if UNMARKED.search(rest): return [f'{rel}: shows a "Last updated" date in its text without the data-updated="self" mark, so nothing checks it']
        return []
    out = []
    if top > today: out.append(f'{rel}: says "Last updated: {show(top)}", which has not come yet')
    i, j, where = block(t, line)
    if i is None: return out + [f'{rel}: says "Last updated: {show(top)}" and {where}']
    es = entries(t[i:j])
    if not es: return out + [f'{rel}: says "Last updated: {show(top)}", and {where} holds no dated change']
    new = max(d for d, _ in es)
    if not new[2]:
        if new[:2] != top[:2]: out.append(f'{rel}: says "Last updated: {show(top)}", but the newest change in {where} is {show(new)}')
        elif top > BEGAN: out.append(f'{rel}: says "Last updated: {show(top)}", but {where} gives only the month. Give the day of the change')
        else: MONTH_ONLY.append(rel)
    elif new < top: out.append(f'{rel}: says "Last updated: {show(top)}", but the newest change in {where} is {show(new)}. Say what changed on {show(top)}')
    elif new > top: out.append(f'{rel}: {where} has a change dated {show(new)}, but the page says "Last updated: {show(top)}". Move the date')
    newest = [w for d, w in es if d == new]
    if new[2]:
        for w in newest:
            said = DATE.sub('', w, count=1).strip(' :.,')
            if len(re.findall(r'[A-Za-z]{2,}', said)) < 4: out.append(f'{rel}: the entry dated {show(new)} in {where} does not say what changed')
            elif sum(1 for d, x in es if DATE.sub('', x, count=1).strip(' :.,') == said) > 1: out.append(f'{rel}: the entry dated {show(new)} in {where} repeats another entry word for word')
    if base is None: return out
    bi, bj, _ = block(base, own_date(base)[1])
    old = entries(base[bi:bj]) if bi is not None else []
    have = {w for _, w in es}
    for d, w in old:
        if w not in have and not any(a.get('page') == rel and a.get('date') == show(d) and a.get('reason') for a in allowed):
            # an entry may grow while its date is still the page's date: every sentence it had must still be there
            grew = d == top and any(all(s in x for s in re.split(r'(?<=[.!?])\s+', w)) for dd, x in es if dd == d)
            if not grew: out.append(f'{rel}: the entry dated {show(d)} in {where} was changed or removed after it was published. Put it back, or name it in scripts/history-edits.json with the reason')
    if outside(t, i, j, read) != outside(base, bi, bj, read) or own_date(base)[0] != top:
        was = {w for _, w in old}
        if not any(d == top and w not in was for d, w in es) and new[2]:
            out.append(f'{rel}: its text changed, and there is no new entry dated {show(top)} in {where} to say what changed')
    return out


MONTH_ONLY = []


def git(*a):
    r = subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def base_commit():
    """The commit on the main branch this work started from, or None when it cannot be found."""
    head = (git('rev-parse', 'HEAD') or '').strip()
    for ref in ('origin/main', 'main'):
        mb = (git('merge-base', 'HEAD', ref) or '').strip()
        if mb: return mb if mb != head else (git('rev-parse', '-q', '--verify', 'HEAD^1') or '').strip() or None
    return None


def page_text():
    """check-dates.py decides what counts as a page's text. Use its reader so both checks agree."""
    spec = importlib.util.spec_from_file_location('check_dates', ROOT / 'scripts' / 'check-dates.py')
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return lambda t: mod.read(t)[0]


def main():
    read = page_text(); base = base_commit(); bad = []; n = 0
    if base is None:
        bad.append('The main branch could not be found, so rules 5 and 6 were not checked. Fetch it (git fetch origin main) and run again.')
    edits = ROOT / 'scripts' / 'history-edits.json'
    allowed = json.loads(edits.read_text(encoding='utf-8')) if edits.is_file() else []
    for p in sorted(ROOT.rglob('*.html')):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith(SKIP) or TEMPLATE.search(rel): continue
        t = p.read_text(encoding='utf-8')
        if own_date(t)[0]: n += 1
        bad += check_page(rel, t, read, git('show', f'{base}:{rel}') if base else None, allowed)
    for b in bad: print(b)
    if MONTH_ONLY: print('Matched by the month only, because the history gives no day. The next change must give its day: ' + ', '.join(sorted(set(MONTH_ONLY))))
    if not n: bad.append('none'); print('No page with a "Last updated" line was found. That cannot be right.')
    print(f'\n{len(bad)} problem(s) with "Last updated" dates and the changes shown for them.' if bad
          else f'Every "Last updated" date has a change with the same date: {n} pages checked against {base[:7]}.')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
