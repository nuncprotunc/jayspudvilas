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
        # The first GET is the record before submitting; the ones after the PUT come from the plan
        put_done = any(m == 'PUT' for m, *_ in PLAN['seen'])
        seq = PLAN['PUT'] if self.command == 'PUT' else PLAN['GET'] if put_done else PLAN['BEFORE']
        status, body = seq.pop(0) if len(seq) > 1 else seq[0]
        PLAN['seen'].append((self.command, self.path, self.headers.get('Authorization')))
        self.send_response_only(status)
        if PLAN['date']: self.send_header('Date', self.date_time_string())
        self.send_header('Content-Type', 'application/json'); self.end_headers()
        self.wfile.write(body.encode())
    do_PUT = do_GET = answer
    def log_message(self, *a): pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Google)
threading.Thread(target=server.serve_forever, daemon=True).start()
API = f'http://127.0.0.1:{server.server_address[1]}'
ARGS = ['--site', 'sc-domain:example.org', '--sitemap', 'https://example.org/sitemap.xml']


def run(put, get=None, before=None, api=API, token='secret-token', date=True):
    PLAN.clear(); PLAN.update(PUT=list(put), GET=list(get or [(500, '')]), BEFORE=list(before or [(200, OLD)]), seen=[], date=date)
    os.environ['TOKEN'] = token
    out = io.StringIO()
    with redirect_stdout(out):
        code = submit.main(ARGS + ['--api', api], tries=3, wait=0, confirm_tries=3, confirm_wait=0)
    return code, out.getvalue()


ago = lambda **t: now() - dt.timedelta(**t)
soon = now() + dt.timedelta(seconds=30)        # "after the submission", whenever in the run the case happens
OLD, NEW, TEN = record(ago(days=12)), record(soon), record(ago(minutes=10))
READ = record(soon, lastDownloaded=iso(soon + dt.timedelta(seconds=1)), isPending=False)
NEVER = [(404, '{}')]
OK, NO = [(204, '')], 'NOT confirmed'
CASES = [
    # name, PUT answers, GET answers after it, record before it, must exit, words the output must contain
    ('accepted and confirmed (204)',         OK, [(200, NEW)], None, 0, 'CONFIRMED'),
    ('accepted and confirmed (200)',         [(200, '{}')], [(200, NEW)], None, 0, 'CONFIRMED'),
    ('first submission ever',                OK, [(200, NEW)], NEVER, 0, 'moved from never submitted'),
    ('401 not signed in',                    [(401, '{"error":"unauthenticated"}')], None, None, 1, 'HTTP 401'),
    ('403 robot is not a user',              [(403, '{"error":"no permission"}')], None, None, 1, 'is not a Full user'),
    ('404 unknown property',                 [(404, '{}')], None, NEVER, 1, 'HTTP 404'),
    ('429 every time',                       [(429, '{}')], None, None, 1, 'HTTP 429'),
    ('429 once, then accepted',              [(429, '{}'), (204, '')], [(200, NEW)], None, 0, 'CONFIRMED'),
    ('500 every time',                       [(500, 'oops')], None, None, 1, 'HTTP 500'),
    ('503 once, then accepted',              [(503, ''), (204, '')], [(200, NEW)], None, 0, 'CONFIRMED'),
    # Reading the record before submitting
    ('record refused before submitting',     OK, [(200, NEW)], [(403, '{}')], 1, 'nothing was submitted'),
    ('record unreadable before submitting',  OK, [(200, NEW)], [(200, '<html>')], 1, 'Nothing was submitted'),
    # Accepted is not the same as confirmed
    ('accepted, then the record is refused', OK, [(403, '{}')], None, 1, NO),
    ('accepted, then the record is not JSON', OK, [(200, '<html>')], None, 1, NO),
    ('recent time, but unchanged (10 minutes old)', OK, [(200, TEN)], [(200, TEN)], 1, NO),
    ('stale record after a good answer (12 days old)', OK, [(200, OLD)], None, 1, NO),
    ('an earlier submission shows up late',  OK, [(200, TEN)], None, 1, NO),
    ('first submission, but the time shown is 10 minutes old', OK, [(200, TEN)], NEVER, 1, NO),
    ('earlier one shows late, then this one', OK, [(200, TEN), (200, NEW)], None, 0, 'CONFIRMED'),
    ('record catches up on the second read', OK, [(200, OLD), (200, NEW)], None, 0, 'CONFIRMED'),
    # Confirmed is not the same as processed
    ('confirmed, still being read',          OK, [(200, record(soon, isPending=True, lastDownloaded=iso(ago(days=1))))], None, 0, 'PENDING'),
    ('confirmed and read since',             OK, [(200, READ)], None, 0, 'PROCESSED'),
    ('Google reports errors in the sitemap', OK, [(200, record(soon, errors='2'))], None, 1, '2 error(s)'),
]
bad = []
def check(name, ok, out=''):
    print(('ok    ' if ok else 'FAILED') + f' {name}')
    if not ok: bad.append(name); print(out)


for name, put, get, before, want, words in CASES:
    code, out = run(put, get, before)
    ok = code == want and words in out and 'secret-token' not in out
    if want == 1: ok = ok and '::error::' in out
    if words == NO: ok = ok and 'CONFIRMED:' not in out
    if words == 'PENDING': ok = ok and 'PROCESSED' not in out
    if words == 'PROCESSED': ok = ok and 'PENDING' not in out
    check(f'{name}: exit {code}', ok, out)

code, out = run(OK, [(200, NEW)], api='http://127.0.0.1:9')          # nothing is listening there
check(f'no answer from Google: exit {code}', code == 1 and 'did not answer' in out, out)
code, out = run(OK, [(200, NEW)], token='')
check(f'no token: exit {code}', code == 1 and 'No access token' in out, out)
code, out = run(OK, [(200, NEW)], NEVER, date=False)
check(f'no earlier record and no clock to compare with: exit {code}, nothing sent',
      code == 1 and 'Nothing was submitted' in out and not any(m == 'PUT' for m, *_ in PLAN['seen']), out)
code, out = run(OK, [(200, NEW)], [(403, '{}')])
check('nothing is sent when the record cannot be read first', not any(m == 'PUT' for m, *_ in PLAN['seen']), out)
check('a wrong clock here changes nothing (no use of this computer\'s time)', 'datetime.now(' not in Path(submit.__file__).read_text(), out)
# The request itself: right address, and the token goes in the header
run(OK, [(200, NEW)])
m, path, auth = PLAN['seen'][1]
check('the request goes to the right address with the token in the header',
      (m, path, auth) == ('PUT', '/sites/sc-domain%3Aexample.org/sitemaps/https%3A%2F%2Fexample.org%2Fsitemap.xml', 'Bearer secret-token'))

server.shutdown()
if bad:
    sys.exit(f'\n{len(bad)} test(s) failed: ' + '; '.join(bad))
print(f'\nSitemap submission tests passed: {len(CASES) + 6} cases. Every refusal, and every unproved submission, fails the job.')
