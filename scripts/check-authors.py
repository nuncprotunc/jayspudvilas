#!/usr/bin/env python3
"""Jay is the author of every new commit (WORKFLOW.md, "Who is the author of a commit").

Git keeps two names on a commit. The author is the person whose work it is. The committer is whoever
pushed it. An AI tool can be the committer. It is never the author.

This check reads the commits that are not on main yet. It fails if one of them names a tool as its
author, credits a tool as a co-author, or carries a link to a private Claude or ChatGPT session.

  python3 scripts/check-authors.py          commits that are not on origin/main
  python3 scripts/check-authors.py <base>   commits that are not on <base>

Commits already on main are left as they are. The daily jobs (github-actions) keep their own names.
Added 24 December 2026.
"""
import os, re, subprocess, sys

TOOL = r'(anthropic|claude|openai|chatgpt|codex|copilot|\bgpt\b)'


def git(*a):
    r = subprocess.run(['git', *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f'Could not read the history, so this check cannot pass: git {" ".join(a)}\n{r.stderr.strip()}')
    return r.stdout


base = sys.argv[1] if len(sys.argv) > 1 else 'origin/' + (os.environ.get('GITHUB_BASE_REF') or 'main')
git('rev-parse', '--verify', base + '^{commit}')
# On a pull request GitHub checks out a test merge of its own. Its second parent is the real last commit.
parents = git('log', '-1', '--format=%P', 'HEAD').split()
tip = 'HEAD^2' if os.environ.get('GITHUB_EVENT_NAME') == 'pull_request' and len(parents) == 2 else 'HEAD'

bad, n = [], 0
for entry in git('log', '--format=%h%x1f%an%x1f%ae%x1f%s%x1f%B%x1e', f'{base}..{tip}').split('\x1e'):
    if not entry.strip():
        continue
    n += 1
    short, name, email, subject, body = entry.strip('\n').split('\x1f', 4)
    where = f'{short} "{subject[:70]}"'
    if re.search(TOOL, f'{name} {email}', re.I):
        bad.append(f'{where}: the author is {name} <{email}>')
    for line in body.split('\n'):
        if re.match(r'\s*co-authored-by:', line, re.I) and re.search(TOOL, line, re.I):
            bad.append(f'{where}: credits a tool as co-author. Use "Assisted-by:"')
        if re.search(r'(claude\.ai|chatgpt\.com|chat\.openai\.com)/\S*(session|chat|share|/c/)', line, re.I):
            bad.append(f'{where}: carries a link to a private session')
if bad:
    print('\n'.join(bad))
    print('\nJay is the author of every commit. Set it once in this copy, then remake the commits above:\n'
          '  git config author.name "Jayden Spudvilas-Powell"\n  git config author.email jay@glasscase.org')
    sys.exit(1)
print(f'Authors passed: {n} new commit(s), none names a tool as the author.')
