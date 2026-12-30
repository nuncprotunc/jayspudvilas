#!/usr/bin/env python3
"""Show that check-jump-links.py rejects the mistakes it is there to catch, and accepts the page as it is.

Each case takes the real legal page, makes one wrong change in memory, and expects the check to fail.
Nothing is written to disk.

Usage:   python3 scripts/test-jump-links.py
"""
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('jump', HERE / 'check-jump-links.py')
jump = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jump)
SRC = jump.PAGE.read_text(encoding='utf-8')


def swap(pattern, new, src=SRC, count=1):
    out, n = re.subn(pattern, new, src, count=count, flags=re.S)
    assert n, f'the test could not find {pattern!r} on the page, so the test itself needs fixing'
    return out


TOC = r'(<nav class="legal-toc".*?<a href="#s2"><b>2</b><span>)(.*?)(</span>)'
CASES = [
    ('the page as it is passes', SRC, False),
    ('an "On this page" link shortened', swap(TOC, r'\1Short name\3'), True),
    ('an "On this page" link pointing at a part that does not exist', swap(r'(<nav class="legal-toc".*?)<a href="#s2">', r'\1<a href="#s99">'), True),
    ('"On this page" numbers out of order', swap(r'(<nav class="legal-toc".*?<a href="#s2">)<b>2</b>', r'\1<b>7</b>'), True),
    ('a heading changed and its link left behind', swap(r'(<h2 id="s2">)(.*?)(</h2>)', r'\1A new heading\3'), True),
    ('an "At a glance" link with the wrong section number', swap(r'(<section class="legal-glance".*?<a href="#s1">)Section 1', r'\1Section 4'), True),
    ('an "At a glance" link to a numbered section with no heading in it', swap(r'(<section class="legal-glance".*?<a href="#s1">Section 1)<span class="visually-hidden">.*?</span>', r'\1'), True),
    ('an "At a glance" link shortened', swap(r'(<section class="legal-glance".*?<a href="#complaints">)(.*?)(</a>)', r'\1Complain\3'), True),
    ('the table caption changed and its link left behind', swap(r'(id="data".*?<(?:caption|h3)\b[^>]*>)(.*?)(</(?:caption|h3)>)', r'\1What is collected\3'), True),
    ('the "On this page" list removed', swap(r'<nav class="legal-toc".*?</nav>', ''), True),
    ('the "At a glance" section removed', swap(r'<section class="legal-glance".*?</section>', ''), True),
]

wrong = 0
for name, src, should_fail in CASES:
    failed = bool(jump.check(src))
    ok = failed == should_fail
    wrong += not ok
    print(('ok   ' if ok else 'WRONG') + f' {name}: ' + ('rejected' if failed else 'accepted'))
print(f'\n{len(CASES) - wrong} of {len(CASES)} cases behaved as they should.')
sys.exit(1 if wrong else 0)
