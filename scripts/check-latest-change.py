#!/usr/bin/env python3
"""The legal page shows the newest change to what the site does above the folded history.

That line (marked data-latest-change) is a copy of the newest entry in "History of privacy
changes" whose tag says what we DO changed, so a reader sees the latest real change without
opening the history. This keeps the copy in step with the history.

  python3 scripts/check-latest-change.py          fail if the line does not match the history
  python3 scripts/check-latest-change.py --write  rewrite the line from the history
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = next(p for p in (ROOT / 'legal' / 'index.html', ROOT / 'legal.html') if p.is_file())


def newest(html):
    i = html.index('id="privacy-history"')
    hist = html[i:html.index('</details>', i)]
    # a table row (GlassCase, LightKey) or a list item (jayspudvilas.com)
    rows = re.findall(r'<tr role="row"><th[^>]*><b>([^<]+)</b><span class="legal-tag">(What (?:we|I) do changed)</span>'
                      r'<span class="legal-what">(.*?)</span></th><td[^>]*>(.*?)</td></tr>', hist, re.S)
    if not rows:
        rows = [(d.strip(), tag, change, means) for d, tag, change, means in re.findall(
            r'<h4>([^<]+)<span class="legal-tag">(What (?:we|I) do changed)</span></h4>\s*<dl>\s*<dt>Change</dt><dd>(.*?)</dd>\s*'
            r'<dt>What it means for you</dt><dd>(.*?)</dd>', hist, re.S)]
    if not rows:
        sys.exit(f'{PAGE.name}: no "do changed" entry in the history of privacy changes')
    date, tag, change, means = rows[0]
    who = 'I do' if ' I ' in tag else 'we do'
    return (f'<p class="legal-latest" data-latest-change><b>Latest change to what {who} ({date.strip()}).</b> '
            f'{change.strip()} {means.strip()}</p>')


def main():
    html = PAGE.read_text(encoding='utf-8')
    want = newest(html)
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
        sys.exit(f'{PAGE.relative_to(ROOT)}: the "Latest change" line does not match the newest "do changed" entry in the history. '
                 'Run: python3 scripts/check-latest-change.py --write')
    print('Latest change passed: the line above the history matches its newest "do changed" entry.')


if __name__ == '__main__':
    main()
