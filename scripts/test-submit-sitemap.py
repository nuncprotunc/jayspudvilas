#!/usr/bin/env python3
"""Tests scripts/submit-sitemap.py against a local stand-in for Google.

Each case sets what "Google" answers and what the script must do. The cases that matter most are
the refusals: every one must fail the job. Run by the Checks workflow on every pull request.

  python3 scripts/test-submit-sitemap.py
"""
import datetime as dt, http.server, importlib.util, io, json, os, sys, threading
from contextlib import redirect_stdout
from pathlib import Path

spec = importlib.util.spec_from_file_location('submit', Path(__file__).with_name('submit-sitemap.py'))
submit = importlib.util.module_from_spec(spec); spec.loader.exec_module(submit)

now = lambda: dt.datetime.now(dt.timezone.utc)
iso = lambda t: t.isoformat().replace('+00:00', 'Z')
record = lambda when, **more: json.dumps({'path': 'https://example.org/sitemap.xml', 'lastSubmitted': iso(when), **more})
PLAN = {}


class Google(http.server.BaseHTTPRequestHandler):
    def answer(self):
        seq = PLAN[self.command]
        status, body = seq.pop(0) if len(seq) > 1 else seq[0]
        PLAN['seen'].append((self.command, self.path, self.headers.get('Authorization')))
        self.send_response(status); self.send_header('Content-Type', 'application/json'); self.end_headers()
        self.wfile.write(body.encode())
    do_PUT = do_GET = answer
    def log_message(self, *a): pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Google)
threading.Thread(target=server.serve_forever, daemon=True).start()
API = f'http://127.0.0.1:{server.server_address[1]}'
ARGS = ['--site', 'sc-domain:example.org', '--sitemap', 'https://example.org/sitemap.xml']


def run(put, get=None, api=API, token='secret-token'):
    PLAN.clear(); PLAN.update(PUT=list(put), GET=list(get or [(500, '')]), seen=[])
    os.environ['TOKEN'] = token
    out = io.StringIO()
    with redirect_stdout(out):
        code = submit.main(ARGS + ['--api', api], tries=3, wait=0, confirm_tries=3, confirm_wait=0)
    return code, out.getvalue()


fresh, stale = record(now()), record(now() - dt.timedelta(days=12))
CASES = [
    # name, PUT answers, GET answers, must exit, words the output must contain
    ('accepted and confirmed (204)',        [(204, '')], [(200, fresh)], 0, 'Confirmed'),
    ('accepted and confirmed (200)',        [(200, '{}')], [(200, fresh)], 0, 'Confirmed'),
    ('401 not signed in',                   [(401, '{"error":"unauthenticated"}')], None, 1, 'HTTP 401'),
    ('403 robot is not a user',             [(403, '{"error":"User does not have sufficient permission"}')], None, 1, 'is not a Full user'),
    ('404 unknown property',                [(404, '{}')], None, 1, 'HTTP 404'),
    ('429 every time',                      [(429, '{}')], None, 1, 'HTTP 429'),
    ('429 once, then accepted',             [(429, '{}'), (204, '')], [(200, fresh)], 0, 'Confirmed'),
    ('500 every time',                      [(500, 'oops')], None, 1, 'HTTP 500'),
    ('503 once, then accepted',             [(503, ''), (204, '')], [(200, fresh)], 0, 'Confirmed'),
    ('accepted, but the record is refused', [(204, '')], [(403, '{}')], 1, 'could not be read back'),
    ('accepted, but the record is stale',   [(204, '')], [(200, stale)], 1, 'was not recorded'),
    ('record catches up on the second read', [(204, '')], [(200, stale), (200, fresh)], 0, 'Confirmed'),
    ('accepted, but the record is not JSON', [(204, '')], [(200, '<html>')], 1, 'no readable'),
    ('Google reports errors in the sitemap', [(204, '')], [(200, record(now(), errors='2'))], 1, '2 error(s)'),
]
bad = []
for name, put, get, want, words in CASES:
    code, out = run(put, get)
    ok = code == want and words in out and 'secret-token' not in out
    if want == 1: ok = ok and '::error::' in out
    print(('ok    ' if ok else 'FAILED') + f' {name}: exit {code}')
    if not ok: bad.append(name); print(out)

# No answer at all (nothing is listening), and no token
code, out = run([(204, '')], api='http://127.0.0.1:9')
ok = code == 1 and 'did not answer' in out; print(('ok    ' if ok else 'FAILED') + f' no answer from Google: exit {code}'); bad += [] if ok else ['no answer']
code, out = run([(204, '')], [(200, fresh)], token='')
ok = code == 1 and 'No access token' in out; print(('ok    ' if ok else 'FAILED') + f' no token: exit {code}'); bad += [] if ok else ['no token']
# The request itself: right address, and the token goes in the header
run([(204, '')], [(200, fresh)])
m, path, auth = PLAN['seen'][0]
ok = (m, path, auth) == ('PUT', '/sites/sc-domain%3Aexample.org/sitemaps/https%3A%2F%2Fexample.org%2Fsitemap.xml', 'Bearer secret-token')
print(('ok    ' if ok else 'FAILED') + ' the request goes to the right address with the token in the header'); bad += [] if ok else ['request']

server.shutdown()
if bad:
    sys.exit(f'\n{len(bad)} test(s) failed: ' + '; '.join(bad))
print(f'\nSitemap submission tests passed: {len(CASES) + 3} cases. Every refusal fails the job.')
