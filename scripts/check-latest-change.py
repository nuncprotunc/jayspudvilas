#!/usr/bin/env python3
"""The legal page gives two dates above the folded history, and both come from the history.

The line marked data-latest-change says when what the site DOES last changed (the newest
entry tagged "do changed") and when the PAGE last changed (the newest entry of any kind).
Those are different dates most of the time. Until 31 December 2026 the line was a full copy
of the newest "do changed" entry, under its own date, and sat directly above a list whose
first entry carried a later date. It read as a mistake, and it repeated the list.

  python3 scripts/check-latest-change.py          fail if the line does not match the history
  python3 scripts/check-latest-change.py --write  rewrite the line from the history
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = next(p for p in (ROOT / 'legal' / 'index.html', ROOT / 'legal.html') if p.is_file())
TAG = r'(What (?:we|I) (?:do|say) changed)'


def entries(html):
    """Every history entry as (date, tag), newest first, as the page lists them."""
    i = html.index('id="privacy-history"')
    hist = html[i:html.index('</details>', i)]
    # a table row (GlassCase, LightKey) or a list item (jayspudvilas.com)
    rows = re.findall(r'<tr role="row"><th[^>]*><b>([^<]+)</b><span class="legal-tag">' + TAG + '</span>', hist)
    if not rows:
        rows = re.findall(r'<h4>([^<]+)<span class="legal-tag">' + TAG + '</span></h4>', hist)
    rows = [(d.strip(), t) for d, t in rows]
    if not rows:
        sys.exit(f'{PAGE.name}: no entry in the history of changes')
    if not any(' do ' in t for _, t in rows):
        sys.exit(f'{PAGE.name}: no "do changed" entry in the history of changes')
    return rows


def line(html):
    rows = entries(html)
    page, tag = rows[0]
    do = next(d for d, t in rows if ' do ' in t)
    who = 'I' if ' I ' in tag else 'we'
    if do == page:
        dates = f'What {who} do and what this page says both last changed on {page}.'
    else:
        dates = f'What {who} do last changed on {do}. What this page says last changed on {page}.'
    return f'<p class="legal-latest" data-latest-change>{dates} Every change is listed below.</p>'


def main():
    html = PAGE.read_text(encoding='utf-8')
    want = line(html)
    m = re.search(r'<p class="legal-latest" data-latest-change>.*?</p>', html, re.S)
    if '--write' in sys.argv:
        if m:
            html = html[:m.start()] + want + html[m.end():]
        else:
            i = html.index('<details class="legal-more" id="privacy-history"')
            html = html[:i] + want + '\n' + html[i:]
        PAGE.write_text(html, encoding='utf-8')
        print(f'Latest change: wrote the line on {PAGE.relative_to(ROOT)}.')
        return
    if not m:
        sys.exit(f'{PAGE.relative_to(ROOT)}: no line marked data-latest-change. Run with --write.')
    if m.group(0) != want:
        sys.exit(f'{PAGE.relative_to(ROOT)}: the line above the history does not give the dates of the newest "do changed" '
                 'entry and of the newest entry. Run: python3 scripts/check-latest-change.py --write')
    print('Latest change passed: the line above the history gives the dates of its newest "do changed" entry and its newest entry.')


if __name__ == '__main__':
    main()
