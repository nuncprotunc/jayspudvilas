#!/usr/bin/env python3
"""Resubmits this site's sitemap to Google Search Console and proves that Google took it.

It fails (exit 1) unless BOTH of these are true:
  1. Google accepts the submission (HTTP 200 or 204), and
  2. Google's own record of the sitemap, read back afterwards, shows the submission just made
     and reports no errors in the sitemap.

Any refusal fails: 401 (not signed in), 403 (the robot is not a user on the property), 404, 429
(too many requests) and server errors. So does no answer at all. A refusal is never turned into a
warning: from 10 to 22 December 2026 this job showed a green tick 45 times while Google refused
every submission, because a 403 had been downgraded to a warning (WORKFLOW.md, "A check must
never pass by hiding its failure").

  TOKEN=<access token> python3 scripts/submit-sitemap.py --site sc-domain:example.org \\
        --sitemap https://example.org/sitemap.xml

The token is read from the TOKEN environment variable and is never printed.
`--api` points the script at another address: scripts/test-submit-sitemap.py uses it to test every
kind of answer against a local stand-in for Google.
"""
import argparse, datetime as dt, json, os, sys, time, urllib.error, urllib.parse, urllib.request

API = 'https://searchconsole.googleapis.com/webmasters/v3'
ROBOT = 'sitemap-submit@site-sitemaps.iam.gserviceaccount.com'
RETRY = {429, 500, 502, 503, 504}          # worth another try; everything else fails at once


def call(method, url, token, timeout=30):
    """Returns (status, body). status is None when there was no answer at all."""
    req = urllib.request.Request(url, method=method, headers={'Authorization': f'Bearer {token}', 'Content-Length': '0'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')
    except Exception as e:                                # no answer: DNS, refused, timed out
        return None, f'{type(e).__name__}: {e}'


def with_retries(method, url, token, tries, wait):
    for n in range(1, tries + 1):
        status, body = call(method, url, token)
        if status is not None and status not in RETRY:
            return status, body
        if n < tries:
            print(f'  {method}: {"no answer" if status is None else "HTTP " + str(status)}. Trying again ({n} of {tries - 1}).')
            time.sleep(wait)
    return status, body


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


def main(argv=None, tries=3, wait=10, confirm_tries=6, confirm_wait=10, fresh_minutes=15):
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', required=True); ap.add_argument('--sitemap', required=True); ap.add_argument('--api', default=API)
    a = ap.parse_args(argv)
    token = os.environ.get('TOKEN', '')
    if not token:
        return fail('No access token (TOKEN is empty). The sign-in step did not produce one.')
    url = f"{a.api}/sites/{urllib.parse.quote(a.site, safe='')}/sitemaps/{urllib.parse.quote(a.sitemap, safe='')}"
    started = dt.datetime.now(dt.timezone.utc)

    # 1. Submit
    status, body = with_retries('PUT', url, token, tries, wait)
    if status not in (200, 204):
        return fail('The sitemap was NOT submitted. ' + explain(status, a.site), body)
    print(f'Submitted {a.sitemap} to {a.site}: HTTP {status}.')

    # 2. Read Google's record back, and check that it shows this submission
    last = None
    for n in range(confirm_tries):
        status, body = with_retries('GET', url, token, tries, wait)
        if status != 200:
            return fail('Submitted, but Google\'s record could not be read back. ' + explain(status, a.site), body)
        try:
            rec = json.loads(body)
            last = dt.datetime.fromisoformat(rec['lastSubmitted'].replace('Z', '+00:00'))
        except Exception:
            return fail('Submitted, but Google\'s record has no readable "lastSubmitted" time.', body)
        if last >= started - dt.timedelta(minutes=fresh_minutes):
            break
        time.sleep(confirm_wait)
    else:
        return fail(f'Google accepted the request, but its record still shows the last submission as {last.isoformat()}. This one was not recorded.', body)

    errors, warnings = int(rec.get('errors') or 0), int(rec.get('warnings') or 0)
    pages = sum(int(c.get('submitted') or 0) for c in rec.get('contents') or [])
    print(f"Google's record: last submitted {rec['lastSubmitted']}, last read {rec.get('lastDownloaded', 'not yet')}, "
          f"{pages if rec.get('contents') else 'not yet counted'} address(es), {errors} error(s), {warnings} warning(s)"
          + (', still being processed' if rec.get('isPending') else '') + '.')
    if errors:
        return fail(f'Google reports {errors} error(s) in the sitemap. Open the Sitemaps report in Search Console.', body)
    print('Confirmed: Google has this submission. This says nothing about indexing, which Google decides page by page.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
