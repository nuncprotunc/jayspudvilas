#!/usr/bin/env python3
"""The author check fails on each thing it is there to stop, and passes the right form.

It makes a small throwaway repository and runs scripts/check-authors.py in it.
"""
import os, subprocess, sys, tempfile
from pathlib import Path

CHECK = Path(__file__).resolve().parent / 'check-authors.py'
JAY = ('Jayden Spudvilas-Powell', 'jay@glasscase.org')
CLAUDE = ('Claude', 'noreply@anthropic.com')
CASES = [
    ('Jay is the author and Claude pushed it', JAY, CLAUDE, 'Fix a date\n\nAssisted-by: Claude (Anthropic)', 0),
    ('a daily job keeps its own name', ('Law watch', '41898282+github-actions[bot]@users.noreply.github.com'), JAY, 'Law watch: a day', 0),
    ('Claude is the author', CLAUDE, CLAUDE, 'Fix a date', 1),
    ('Claude is a co-author', JAY, CLAUDE, 'Fix a date\n\nCo-Authored-By: Claude <noreply@anthropic.com>', 1),
    ('a private session link', JAY, CLAUDE, 'Fix a date\n\nClaude-Session: https://claude.ai/code/session_0123', 1),
]


def run(cwd, *a, env=None, ok=True):
    r = subprocess.run(a, cwd=cwd, capture_output=True, text=True, env={**os.environ, **(env or {})})
    if ok and r.returncode:
        sys.exit(f'{" ".join(a)}\n{r.stdout}{r.stderr}')
    return r


wrong = 0
for what, author, committer, message, want in CASES:
    with tempfile.TemporaryDirectory() as d:
        names = {'GIT_AUTHOR_NAME': author[0], 'GIT_AUTHOR_EMAIL': author[1], 'GIT_COMMITTER_NAME': committer[0],
                 'GIT_COMMITTER_EMAIL': committer[1], 'GITHUB_BASE_REF': '', 'GITHUB_EVENT_NAME': ''}
        run(d, 'git', 'init', '-q', '-b', 'main')
        for m, tag in (('Start', 'base'), (message, None)):
            run(d, 'git', '-c', 'commit.gpgsign=false', 'commit', '-q', '--allow-empty', '-m', m, env=names)
            if tag:
                run(d, 'git', 'branch', tag)
        got = run(d, sys.executable, str(CHECK), 'base', env=names, ok=False)
        if (got.returncode != 0) != bool(want):
            wrong += 1
            print(f'WRONG  {what}: {got.stdout.strip()[:200]}{got.stderr.strip()[:200]}')
if wrong:
    sys.exit(f'{wrong} of {len(CASES)} cases came out wrong.')
print(f'The author check gets all {len(CASES)} cases right.')
