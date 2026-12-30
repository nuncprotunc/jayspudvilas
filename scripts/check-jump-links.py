#!/usr/bin/env python3
"""Check that the jump links at the top of the legal page use the words of the headings they open.

The legal page has two sets of links near the top: "At a glance" and "On this page". Each one opens a
part of the page further down. A reader who taps "Accuracy" and lands under "Accuracy & liability" has
to stop and work out whether they are in the right place. Until 31 December 2026 some of these links
were shortened, and the last one ("Complaints, changes and contact") used different words from its
heading ("Governing law ... & contact") altogether.

For every link in those two blocks:

  - the place it opens must exist on the page;
  - its words must be the heading, or the table caption, that it opens, exactly;
  - an "On this page" link carries its section's number first, and the numbers run from 1 in order;
  - an "At a glance" link to a numbered section reads "Section N: <heading>", with that section's N.
    The heading part may be hidden from sight (class "visually-hidden") as long as it is in the link,
    so a screen reader says where the link goes.

Other links in the body of the page are part of a sentence, not a label, and are not checked.

Usage:   python3 scripts/check-jump-links.py
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = next(p for p in (ROOT / 'legal.html', ROOT / 'legal' / 'index.html') if p.exists())


def words(fragment):
    """The text a reader gets from a piece of HTML: no tags, entities turned into characters, one space."""
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', fragment))).strip()


def target(src, ident):
    """The heading or caption that a link to #ident opens: the element itself, or the first one inside it."""
    m = re.search(r'<(\w+)\b[^>]*\bid="%s"[^>]*>' % re.escape(ident), src)
    if not m:
        return None
    if re.fullmatch(r'h[1-6]', m.group(1)):
        end = src.find('</%s>' % m.group(1), m.end())
        return words(src[m.end():end])
    inner = re.search(r'<(h[1-6]|caption)\b[^>]*>(.*?)</\1>', src[m.end():], re.S)
    nxt = re.search(r'<\w+\b[^>]*\bid="', src[m.end():])
    if inner and (not nxt or inner.start() < nxt.start()):
        return words(inner.group(2))
    return ''


def check(src):
    bad = []
    g = re.search(r'<section class="legal-glance".*?</section>', src, re.S)
    t = re.search(r'<nav class="legal-toc".*?</nav>', src, re.S)
    if not g:
        bad.append('the page has no "At a glance" section (section.legal-glance), so its links were not checked')
    if not t:
        bad.append('the page has no "On this page" list (nav.legal-toc), so its links were not checked')
    numbers = {}
    if t:
        links = re.findall(r'<a href="#([\w-]+)"[^>]*>\s*<b>(.*?)</b>\s*<span>(.*?)</span>\s*</a>', t.group(0), re.S)
        if len(links) != len(re.findall(r'<a\b', t.group(0))):
            bad.append('"On this page" has a link that is not written as a number and a name (<b>N</b><span>Name</span>)')
        for n, (ident, number, label) in enumerate(links, 1):
            head = target(src, ident)
            numbers[ident] = n
            if words(number) != str(n):
                bad.append(f'"On this page" link {n} is numbered {words(number)}. The numbers run from 1 in order')
            if head is None:
                bad.append(f'"On this page" link {n} opens #{ident}, and nothing on the page has that id')
            elif words(label) != head:
                bad.append(f'"On this page" link {n} says "{words(label)}" and opens the heading "{head}". Use the heading\'s words')
    if g:
        for ident, inner in re.findall(r'<a href="#([\w-]+)"[^>]*>(.*?)</a>', g.group(0), re.S):
            head = target(src, ident)
            said = words(inner)
            if head is None:
                bad.append(f'"At a glance" link "{said}" opens #{ident}, and nothing on the page has that id')
                continue
            want = f'Section {numbers[ident]}: {head}' if ident in numbers else head
            if said != want:
                bad.append(f'"At a glance" link says "{said}" and opens "{head}". It should read "{want}"')
    return bad


def main():
    bad = check(PAGE.read_text(encoding='utf-8'))
    for b in bad:
        print('FAIL ' + b)
    if bad:
        print(f'\n{len(bad)} jump link(s) on {PAGE.relative_to(ROOT)} do not match the heading they open.')
        return 1
    print(f'Jump links passed: every link under "At a glance" and "On this page" on {PAGE.relative_to(ROOT)} uses the words of the heading it opens.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
