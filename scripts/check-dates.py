#!/usr/bin/env python3
"""Check that every page's dates keep up with its content.

A page can state when it last changed in three places:

  1. a "Last updated" line, marked in the HTML with data-updated
       data-updated="self"            the date of this page
       data-updated="/other-page"     the date of another page on this site (a card on an index)
  2. "dateModified" in its JSON-LD
  3. <lastmod> for its address in sitemap.xml

For each page the check finds the last commit that changed what a reader sees: the text of
<body>, leaving out scripts, styles, <noscript>, <nav>, <header>, <footer> and the date
lines themselves. Edits you have not committed yet count as today. A stated date earlier than
that change fails. A change counts on the earlier of its date where it was made and its date in
Melbourne, so time zones never ask for a date that had not come yet. A date more than a day in
the future also fails.

A sitemap date must also not run ahead: <lastmod> later than the page's last change of text
fails, because a sitemap date tells search engines the page itself changed.

A page whose text has not changed since its stated date passes, whatever else changed in
it (its <head>, its menus, a stylesheet version). So does a page whose text has not changed
since it was added: its dates may come from where it was first published.

Usage:   python3 scripts/check-dates.py            check every page
         python3 scripts/check-dates.py --list     also print each page's dates
         python3 scripts/check-dates.py --fix      set every stale date the check finds
Fix a failure by setting every date the check names to the date it gives.
"""
import datetime as dt
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
TZ = ZoneInfo('Australia/Melbourne')
TODAY = dt.datetime.now(TZ).date()
SLACK = dt.timedelta(days=1)
SKIP = {'script', 'style', 'noscript', 'nav', 'header', 'footer', 'template', 'svg', 'head'}
MONTHS = {m: i for i, m in enumerate(['january', 'february', 'march', 'april', 'may', 'june', 'july',
                                      'august', 'september', 'october', 'november', 'december'], 1)}
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
TEMPLATES = re.compile(r'(^|/)(template[^/]*|new-page)\.html$')


def git(*args, missing_ok=False):
    """What git answers. A failed command stops the check: an empty answer would read as "nothing changed".
    With missing_ok, a name that does not exist gives an empty answer, which is what the caller asks about."""
    r = subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, text=True)
    if r.returncode and not (missing_ok and r.returncode == 1 and not r.stderr.strip()):
        sys.exit(f"git {' '.join(args)} failed ({r.returncode}): {r.stderr.strip()[:300]}\nNothing was checked.")
    return r.stdout


class Reader(HTMLParser):
    """Collects the text a reader sees, and the page's own date lines."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []        # (tag, skipped, updated-target)
        self.text = []
        self.updated = []      # (target, text)
        self._upd = None

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        a = dict(attrs)
        # The law-watch light changes when a register changes, not when the page does
        skipped = tag in SKIP or 'law-watch' in (a.get('class') or '').split() or bool(self.stack and self.stack[-1][1])
        target = a.get('data-updated')
        if target is not None:
            self._upd = [target, '']
        self.stack.append((tag, skipped, target))

    def handle_endtag(self, tag):
        while self.stack:
            t, _, target = self.stack.pop()
            if target is not None and self._upd:
                self.updated.append(tuple(self._upd))
                self._upd = None
            if t == tag:
                break

    def handle_data(self, data):
        if self._upd is not None:
            self._upd[1] += data
            return
        if not (self.stack and self.stack[-1][1]):
            self.text.append(data)


def read(html):
    r = Reader()
    r.feed(html)
    text = re.sub(r'\s+', ' ', ' '.join(r.text)).strip()
    # A "Last updated" line is a date, not content, whether or not it is marked yet
    text = re.sub(r'Last updated:?\s*(\d{1,2} [A-Z][a-z]+ \d{4}( \([^)]*\))?\.?)?', ' ', text)
    # The date of the last accessibility tests is written by the test run, not by an edit: like the
    # law-watch light, it changes when a machine runs, so it must not move "Last updated"
    text = re.sub(r'(The automated tests were last run on every page on)\s\d{1,2}\s[A-Z][a-z]+\s\d{4}', r'\1', text)
    return re.sub(r'\s+', ' ', text).strip(), r.updated


def parse_date(s):
    s = s.strip()
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', s)
    if m:
        return dt.date(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r'(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})', s)
    if m and m[2].lower() in MONTHS:
        return dt.date(int(m[3]), MONTHS[m[2].lower()], int(m[1]))
    return None


def modified_dates(html):
    out = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        for m in re.finditer(r'"dateModified"\s*:\s*"([^"]+)"', block):
            d = parse_date(m[1])
            if d:
                out.append(d)
    return out


_TEXT = {}


def text_of(spec):
    """The visible text of a file at a commit, read once per version of the file."""
    blob = git('rev-parse', '-q', '--verify', spec, missing_ok=True).strip()
    if not blob:
        return None
    if blob not in _TEXT:
        _TEXT[blob] = read(git('cat-file', 'blob', blob))[0]
    return _TEXT[blob]


def change_after(rel, after):
    """The newest change to the page's visible text made after the given date (Melbourne time),
    as (date, commit), or None. Uncommitted edits count as today."""
    path = ROOT / rel
    if TODAY > after and text_of(f'HEAD:{rel}') not in (None, read(path.read_text(encoding='utf-8'))[0]):
        return (TODAY, 'uncommitted edits')
    since = dt.datetime.combine(after - dt.timedelta(days=1), dt.time(), TZ).isoformat()
    # Follow the main line only, and compare each commit with its first parent, so a merge
    # counts on the day it reached the site. A page that was moved keeps its history.
    for line in git('log', '--first-parent', f'--since={since}', '--format=%H|%cI', '--', rel).splitlines():
        sha, stamp = line.split('|', 1)
        # The earlier of the commit's own date and its date in Melbourne, so a change made late
        # at night somewhere else never asks for a date that had not come yet where it was made
        stamp = dt.datetime.fromisoformat(stamp)
        when = min(stamp.date(), stamp.astimezone(TZ).date())
        if when <= after:
            continue
        older = text_of(f'{sha}^1:{rel}')
        if older is None:
            for row in git('diff', '-M', '--name-status', f'{sha}^1', sha).splitlines():
                bits = row.split('\t')
                if bits[0].startswith('R') and len(bits) == 3 and bits[2] == rel:
                    older = text_of(f'{sha}^1:{bits[1]}')
        if older is None:
            return None  # the page was created here: its dates may come from where it was first published
        if older != text_of(f'{sha}:{rel}'):
            return (when, sha[:7])
    return None


def page_for_href(href):
    """The file behind a site path such as /consideration-matrix or /pathways/x/."""
    href = href.split('#')[0].split('?')[0].strip('/')
    for cand in ([f'{href}.html', f'{href}/index.html'] if href else ['index.html']):
        if (ROOT / cand).is_file():
            return cand
    return None


def sitemap_dates():
    sm = ROOT / 'sitemap.xml'
    if not sm.is_file():
        return {}
    out = {}
    for loc, mod in re.findall(r'<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>', sm.read_text()):
        path = re.sub(r'^https?://[^/]+', '', loc)
        rel = page_for_href(path)
        d = parse_date(mod)
        if rel and d:
            out[rel] = d
    return out


def apply(fixes):
    """Set each stale date to the date of the page's last change of text."""
    for rel, kind, target, old, new in fixes:
        if kind == 'sitemap':
            p = ROOT / 'sitemap.xml'
            t = p.read_text()
            url = rel[:-len('index.html')] if rel.endswith('index.html') else rel[:-len('.html')]
            # the host, one slash, then this page's own path: the home page's path is empty, and must not match every folder
            t = re.sub(r'(<loc>https?://[^/<]+/' + re.escape(url) + r'</loc>\s*<lastmod>)[^<]+(</lastmod>)',
                       lambda m: m[1] + new.isoformat() + m[2], t)
            p.write_text(t)
            continue
        p = ROOT / rel
        t = p.read_text(encoding='utf-8')
        if kind == 'jsonld':
            t = re.sub(r'("dateModified"\s*:\s*")' + re.escape(old.isoformat()) + '"', lambda m: m[1] + new.isoformat() + '"', t)
        else:
            i = t.index(f'data-updated="{target}"')
            j = t.index('<', t.index('>', i))
            seg = re.sub(r'\d{1,2} [A-Z][a-z]+ \d{4}', fmt(new), t[i:j], count=1)
            t = t[:i] + seg + t[j:]
        p.write_text(t, encoding='utf-8')


def fmt(d):
    return f'{d.day} {d.strftime("%B %Y")}'


A11Y_STAMP = ROOT / 'scripts' / 'a11y-last-run.json'
A11Y_SAID = re.compile(r'(The automated tests were last run on every page on )(\d{1,2})(&nbsp;|\s)([A-Z][a-z]+ \d{4})')


def a11y_statement(sitemap, fix):
    """The accessibility statement says when the automated tests last ran on every page.
    That date must be the date of the last full pass of scripts/check-a11y.js, and that
    pass must not be older than the newest page. Returns a list of problems."""
    legal = next((p for p in (ROOT / 'legal' / 'index.html', ROOT / 'legal.html') if p.is_file()), None)
    if not legal:
        return []
    html = legal.read_text(encoding='utf-8')
    m = A11Y_SAID.search(html)
    if not m:
        return []
    said = parse_date(m[2] + ' ' + m[4])
    if not A11Y_STAMP.is_file():
        return ['Accessibility statement: no full pass is recorded. Run `node scripts/check-a11y.js` on every page.']
    import json
    ran = parse_date(json.loads(A11Y_STAMP.read_text())['date'])
    out = []
    newest = max(sitemap.values(), default=None)
    if newest and ran < newest:
        out.append(f'Accessibility statement: a page changed on {fmt(newest)}, after the last full pass of the automated tests '
                   f'({fmt(ran)}). Run `node scripts/check-a11y.js` on every page, then run this check again.')
    if said != ran:
        if fix:
            legal.write_text(html[:m.start()] + m[1] + str(ran.day) + m[3] + ran.strftime('%B %Y') + html[m.end():], encoding='utf-8')
            out.append(f'Accessibility statement: set "last run on every page" to {fmt(ran)}, the date of the last full pass.')
        else:
            out.append(f'Accessibility statement: it says the automated tests last ran on {fmt(said)}, but the last full pass '
                       f'recorded is {fmt(ran)}. Set it to {fmt(ran)} (or run with --fix).')
    return out


SHALLOW = git('rev-parse', '--is-shallow-repository').strip() == 'true'


def main():
    listing = '--list' in sys.argv
    if SHALLOW:
        sys.exit('This clone has only part of its history, so page dates cannot be checked against it. Run '
                 '`git fetch --unshallow`, or give the job `fetch-depth: 0`.')
    pages = [p for p in git('ls-files', '*.html').split() if not TEMPLATES.search(p)]
    sitemap = sitemap_dates()
    cache, problems, checked, fixes = {}, [], 0, []
    for rel in pages:
        html = (ROOT / rel).read_text(encoding='utf-8')
        _, updated = read(html)
        mods = modified_dates(html)
        stated = []
        for target, text in updated:
            d = parse_date(text)
            if not d:
                problems.append(f'{rel}: a data-updated line has no date I can read: "{text.strip()}"')
                continue
            ref = rel if target in ('', 'self') else page_for_href(target)
            if not ref:
                problems.append(f'{rel}: data-updated="{target}" does not name a page on this site')
                continue
            stated.append(('"Last updated"' + ('' if ref == rel else f' for {ref}'), d, ref, 'updated', target))
        stated += [('JSON-LD dateModified', d, rel, 'jsonld', None) for d in mods]
        if rel in sitemap:
            stated.append(('sitemap lastmod', sitemap[rel], rel, 'sitemap', None))
        if not stated:
            continue
        for label, d, ref, kind, target in stated:
            checked += 1
            if d > TODAY + SLACK:
                problems.append(f'{rel}: {label} is {fmt(d)}, which is in the future')
                continue
            key = (ref, d)
            if key not in cache:
                cache[key] = change_after(ref, d)
            later = cache[key]
            if listing:
                print(f'{rel}: {label} {d}' + (f' (text changed {later[0]}, {later[1]})' if later else ' (no text change since)'))
            if later:
                problems.append(f'{rel}: {label} says {fmt(d)}, but {ref} changed on {fmt(later[0])} ({later[1]}). Set it to {fmt(later[0])}.')
                fixes.append((rel, kind, target, d, later[0]))
    # A sitemap date is the day the page's text last changed, not the day a menu, a style or a
    # daily automated reading last touched the file: search engines read it as "this page changed"
    for rel, d in sorted(sitemap.items()):
        if (rel, d) in [(f[0], f[4]) for f in fixes if f[1] == 'sitemap'] or any(f[0] == rel and f[1] == 'sitemap' for f in fixes):
            continue
        last = change_after(rel, dt.date(2000, 1, 1))
        if last and d > last[0] + SLACK:
            problems.append(f'{rel}: sitemap lastmod says {fmt(d)}, but the page\'s text last changed on {fmt(last[0])} ({last[1]}). Set it to {fmt(last[0])}.')
            fixes.append((rel, 'sitemap', None, d, last[0]))
    problems += a11y_statement(sitemap, '--fix' in sys.argv)
    if problems and '--fix' in sys.argv:
        apply(fixes)
        print('\n'.join(problems))
        print(f'\nFixed {len(fixes)} date(s). Check the changes with git diff, then commit them.')
        return
    if problems:
        print('\n'.join(problems))
        print(f'\n{len(problems)} date problem(s). A page\'s dates must not be older than its last change of text, and its sitemap date must not be newer.')
        sys.exit(1)
    print(f'Dates passed: {checked} dates on {len(pages)} pages keep up with each page\'s last change of text.')


if __name__ == '__main__':
    main()
