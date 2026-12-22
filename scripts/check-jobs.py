#!/usr/bin/env python3
"""No automatic job may hide its own failure (WORKFLOW.md, "A check must never pass by hiding its failure").

It reads every file in .github/workflows and fails on a line that lets a step go green when
something went wrong, unless the line above it says why that is right, starting "# may pass:".

It looks for: exit 0, || true, || : and || echo, continue-on-error, set +e and ::warning.

  python3 scripts/check-jobs.py

It finds the words, not the intent. A person still decides whether a reason given is a good one.
Added 22 December 2026, after the sitemap job had shown a green tick 45 times while Google refused it.
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HIDES = [(r'\bexit 0\b', 'ends the step as a success'), (r'\|\|\s*(true|:)(?=\s|$|\)|;)', 'ignores a failed command'),
         (r'\|\|\s*echo\b', 'turns a failed command into a message'), (r'continue-on-error:\s*true', 'lets the job go on after a failure'),
         (r'\bset \+e\b', 'stops the step failing when a command fails'), (r'::warning', 'reports a problem without failing')]
bad, reasons, files = [], 0, sorted((ROOT / '.github' / 'workflows').glob('*.y*ml'))
for f in files:
    lines = f.read_text(encoding='utf-8').split('\n')
    for i, line in enumerate(lines):
        if line.strip().startswith('#'): continue
        for rx, what in HIDES:
            if re.search(rx, line):
                if i and re.match(r'\s*# may pass: \S', lines[i - 1]): reasons += 1
                else: bad.append(f'{f.name}, line {i + 1}: {what}: {line.strip()[:110]}')
if bad:
    print('\n'.join(bad))
    print(f'\n{len(bad)} place(s) where a job can hide a failure. Make it fail, or put "# may pass: <why>" on the line above.')
    sys.exit(1)
print(f'Jobs passed: {len(files)} workflows, nothing hides a failure. {reasons} line(s) end early on purpose, each with its reason.')
