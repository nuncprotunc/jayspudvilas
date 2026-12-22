#!/usr/bin/env python3
"""Resubmits this site's sitemap to Google Search Console and proves that Google took it.

It reports four different things, and never one as another:
  ACCEPTED    Google answered the submission with HTTP 200 or 204.
  CONFIRMED   Google's own record of the sitemap changed because of this submission: the
              "lastSubmitted" time is newer than the one read just before submitting.
  PENDING     Confirmed, but Google has not finished reading the sitemap since. Normal: it can take
              minutes or days. The weekly search check follows it up.
  PROCESSED   Confirmed, and Google has read the sitemap since this submission, with no errors.

It fails (exit 1) unless the submission is confirmed and Google reports no errors in the sitemap.
A recent time is not enough: it could belong to an earlier submission. So the record is read before
submitting, and it has to change. The new time must also not be earlier than Google's own clock just
before submitting (the Date header of that answer): an earlier submission can take a while to show in
the record. Both times are Google's, so a wrong clock on this computer makes no difference.

Any refusal fails: 401 (not signed in), 403 (the robot is not a user on the property), 404, 429
(too many requests) and server errors. So does no answer at all. A refusal is never turned into a
warning: from 10 to 22 December 2026 this job showed a green tick 45 times while Google refused
every submission, because a 403 had been downgraded to a warning (WORKFLOW.md, "A check must
never pass by hiding its failure").

  TOKEN=<access token> python3 scripts/submit-sitemap.py --site sc-domain:example.org \
        --sitemap https://example.org/sitemap.xml

The token is read from the TOKEN environment variable and is never printed.
`--api` points the script at another address: scripts/test-submit-sitemap.py uses it to test every
kind of answer against a local stand-in for Google.
"""
import argparse, datetime as dt, email.utils, json, os, sys, time, urllib.error, urllib.parse, urllib.request

API = 'https://searchconsole.googleapis.com/webmasters/v3'
ROBOT = 'sitemap-submit@site-sitemaps.iam.gserviceaccount.com'
PRECISION = dt.timedelta(seconds=2)        # the Date header counts in whole seconds
RETRY = {429, 500, 502, 503, 504}          # worth another try; everything else fails at once


def call(method, url, token, timeout=30):
    """Returns (status, body, Google's clock). status is None when there was no answer at all."""
    req = urllib.request.Request(url, method=method, headers={'Authorization': f'Bearer {token}', 'Content-Length': '0'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace'), clock(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace'), clock(e.headers)
    except Exception as e:                                # no answer: DNS, refused, timed out
        return None, f'{type(e).__name__}: {e}', None


def clock(headers):
    """The time on Google's clock when it answered (whole seconds), or None if it did not say."""
    try:
        return email.utils.parsedate_to_datetime(headers['Date']).astimezone(dt.timezone.utc)
    except Exception:
        return None


def with_retries(method, url, token, tries, wait):
    for n in range(1, tries + 1):
        status, body, at = call(method, url, token)
        if status is not None and status not in RETRY:
            break
        if n < tries:
            print(f'  {method}: {"no answer" if status is None else "HTTP " + str(status)}. Trying again ({n} of {tries - 1}).')
            time.sleep(wait)
    return status, body, at


def when(rec, field):
    """A time in Google's record, or None if it is missing or unreadable."""
    try:
        t = dt.datetime.fromisoformat(rec[field].replace('Z', '+00:00'))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    except Exception:
        return None


def say(state, text):
    """One line in the log, and the same line on the run's summary page."""
    line = f'{state}: {text}'
    print(line)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as f:
            f.write(f'- **{state}** {text}\n')


def fail(msg, body=''):
    if body:
        print("Google's answer:\n" + body.strip()[:1500])
    print(f'::error::{msg}')
    return 1


def explain(status, site):
    return {
        401: 'Google did not accept the sign-in (HTTP 401). Check the workload identity sign-in step.',
        403: f'Google refused (HTTP 403): {ROBOT} is not a Full user on {site}. Add it in Search Console: Settings, Users and permissions, Add user, Full.',
        404: f'Google does not know this property or sitemap (HTTP 404). Check that {site} is the exact property name.',
        429: 'Google said too many requests (HTTP 429), three times.',
    }.get(status, f'Google answered HTTP {status}.' if status else 'Google did not answer.')


def main(argv=None, tries=3, wait=10, confirm_tries=10, confirm_wait=15):
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', required=True); ap.add_argument('--sitemap', required=True); ap.add_argument('--api', default=API)
    a = ap.parse_args(argv)
    token = os.environ.get('TOKEN', '')
    if not token:
        return fail('No access token (TOKEN is empty). The sign-in step did not produce one.')
    url = f"{a.api}/sites/{urllib.parse.quote(a.site, safe='')}/sitemaps/{urllib.parse.quote(a.sitemap, safe='')}"

    # 1. Read Google's record as it stands, so that a change can be proved
    status, body, asked_at = with_retries('GET', url, token, tries, wait)
    before = None
    if status == 200:
        try:
            before = when(json.loads(body), 'lastSubmitted')
        except ValueError:
            pass
        if before is None:
            return fail('Google\'s record has no readable "lastSubmitted" time, so a new submission could not be proved. Nothing was submitted.', body)
    elif status != 404:                                   # 404: this sitemap has never been submitted
        return fail('Google\'s record could not be read before submitting, so nothing was submitted. ' + explain(status, a.site), body)
    if before is None and asked_at is None:
        return fail('There is no earlier record, and Google did not give its time, so a new submission could not be proved. Nothing was submitted.')
    print(f'Before: {"last submitted " + before.isoformat() if before else "never submitted"}.')

    # 2. Submit
    status, body, _ = with_retries('PUT', url, token, tries, wait)
    if status not in (200, 204):
        return fail('The sitemap was NOT submitted. ' + explain(status, a.site), body)
    say('ACCEPTED', f'Google answered HTTP {status} to {a.sitemap} for {a.site}.')

    # 3. Read the record again until it shows this submission
    for n in range(confirm_tries):
        status, body, _ = with_retries('GET', url, token, tries, wait)
        if status != 200:
            return fail('Accepted, but NOT confirmed: Google\'s record could not be read back. ' + explain(status, a.site), body)
        try:
            rec = json.loads(body)
        except ValueError:
            rec = {}
        last = when(rec, 'lastSubmitted')
        if last is None:
            return fail('Accepted, but NOT confirmed: Google\'s record has no readable "lastSubmitted" time.', body)
        if (before is None or last > before) and (asked_at is None or last >= asked_at - PRECISION):
            break
        if n < confirm_tries - 1:
            time.sleep(confirm_wait)
    else:
        return fail(f'Accepted, but NOT confirmed: Google\'s record still shows the last submission as {last.isoformat()}, '
                    'which is not this one. Run the job again, and look at the Sitemaps report in Search Console.', body)
    say('CONFIRMED', f'Google\'s record moved from {before.isoformat() if before else "never submitted"} to {last.isoformat()}.')

    # 4. Has Google read it since?
    read = when(rec, 'lastDownloaded')
    errors, warnings = int(rec.get('errors') or 0), int(rec.get('warnings') or 0)
    pages = sum(int(c.get('submitted') or 0) for c in rec.get('contents') or [])
    detail = (f'last read {read.isoformat() if read else "never"}, {pages if rec.get("contents") else "not yet counted"} address(es), '
              f'{errors} error(s), {warnings} warning(s)')
    if errors:
        return fail(f'Confirmed, but Google reports {errors} error(s) in the sitemap. Open the Sitemaps report in Search Console.', body)
    if read and read >= last and not rec.get('isPending'):
        say('PROCESSED', f'Google has read the sitemap since this submission ({detail}).')
    else:
        say('PENDING', f'Google has not finished reading the sitemap since this submission ({detail}). This is normal.')
    print('This says nothing about indexing, which Google decides page by page.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
