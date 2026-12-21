"""Check every link to another website, and record what each one returned.

Run by .github/workflows/link-watch.yml once a week, and on pull requests that change
pages. It opens each outside link once, names itself to the site (UA below) and saves
what it found in link-status.json. It does not read a page that the site's robots.txt
asks automated tools to leave alone, and it never retries in disguise.

Each link gets one state:
  ok       the page opened at the same address, with the title we recorded (or no title recorded yet)
  moved    the page now lives at another address: update the link
  broken   404 or 410, the site is gone, or the site sent us to its home page or a "not found" page
  changed  the page opened but its title is not the one we recorded: check the page still says what we cite
  unread   the site refused automated visits, timed out or failed: check it by hand if it stays that way
  hand     a site we know turns away automated readers (the NSW and ACT registers): never read, checked by hand

  python3 scripts/link-watch.py                 report from link-status.json
  python3 scripts/link-watch.py --read --write  open every link and save the results
  python3 scripts/link-watch.py --read --pages pathways/x/index.html ...   only the links on those pages
  python3 scripts/link-watch.py --strict        exit 1 if any link is broken (for pull requests)
  python3 scripts/link-watch.py --issue         open, update or close the "Links to check" issue (on GitHub)

The issue is how the owner hears about a problem without any AI tool: GitHub emails the
repository owner when it opens, and again when a new problem is added to it. It closes
itself once every link works.
"""

import argparse
import concurrent.futures
import datetime
import html
import json
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = (ROOT / "CNAME").read_text().strip() if (ROOT / "CNAME").exists() else "lightkey.org"
FAMILY = {"jayspudvilas.com", "glasscase.org", "lightkey.org"}
LEGAL = "/legal.html" if (ROOT / "legal.html").exists() else "/legal/"
UA = f"Mozilla/5.0 (compatible; LinkWatch/1.0; +https://{SITE}{LEGAL}#link-check)"
STATUS = ROOT / "link-status.json"
SOURCES = ROOT / "sources.json"
# Folders that are not pages people read on the site (sources, templates, print copies, assets).
SKIP_DIRS = {".git", "node_modules", "print", "new-logos", "badges", "fonts", "templates", "vendor", "src", "email"}
# Titles that mean the page has gone. Kept narrow: "not found" alone appears in real FOI titles
# ("Documents that cannot be found"), and "404" in section numbers.
NOT_FOUND = re.compile(r"\b(?:page not found|file not found|content not found|404 not found|error 404|404 error|"
                       r"page (?:cannot|can't|could not) be found|page (?:does not|doesn't) exist|"
                       r"page (?:is )?no longer available)\b|^\s*(?:404|not found)\b", re.I)
# Pages a site shows to automated visitors instead of the real page (bot checks). Not a change to the page.
CHALLENGE = re.compile(r"^(?:client challenge|just a moment\.*|attention required|access denied|pardon our interruption|"
                       r"are you a robot\??|security check|request rejected|forbidden)\b", re.I)
# Sites that turn away automated readers. We do not try: these links are checked by hand.
BY_HAND = {
    "legislation.nsw.gov.au": "the NSW register turns away automated readers: checked by hand",
    "www.legislation.nsw.gov.au": "the NSW register turns away automated readers: checked by hand",
    "www.legislation.act.gov.au": "the ACT register turns away automated readers: checked by hand",
    "legislation.act.gov.au": "the ACT register turns away automated readers: checked by hand",
    "parlinfo.aph.gov.au": "ParlInfo turns away automated readers: checked by hand",
    "linkedin.com": "LinkedIn turns away automated readers: checked by hand",
    "www.linkedin.com": "LinkedIn turns away automated readers: checked by hand",
    "jade.io": "Jade needs a sign-in: checked by hand",
}
# Persistent identifiers redirect by design, and the identifier is the link to keep.
PERSISTENT = {"doi.org", "dx.doi.org", "orcid.org", "hdl.handle.net"}
BY_HAND_FILE = ROOT / "links-by-hand.json"   # links someone opened in a browser: {url: {"checked", "result", "title"}}
PAUSE = 1.5      # seconds between two requests to the same site
TIMEOUT = 25


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, name, attributes):
        if name != "a":
            return
        href = dict(attributes).get("href") or ""
        parts = urllib.parse.urlsplit(href)
        if parts.scheme in {"http", "https"} and parts.hostname:
            if parts.hostname.removeprefix("www.") not in FAMILY:
                self.found.append(urllib.parse.urlunsplit(parts._replace(fragment="")))


def pages():
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT)
        if not SKIP_DIRS & set(rel.parts) and not any(part.startswith("_") for part in rel.parts):
            yield rel


def outside_links(only=None):
    links = {}
    for rel in pages():
        if only is not None and str(rel) not in only:
            continue
        parser = Links()
        parser.feed((ROOT / rel).read_text(encoding="utf-8"))
        for url in parser.found:
            links.setdefault(url, set()).add(str(rel))
    return {url: sorted(where) for url, where in sorted(links.items())}


class Record(urllib.request.HTTPRedirectHandler):
    """Follow redirects, but keep a note of each hop."""

    def __init__(self):
        self.hops = []

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.hops.append([code, newurl])
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def same_page(a, b):
    """True when two addresses are the same page (ignoring http/https, www, a trailing slash and an added query)."""
    pa, pb = urllib.parse.urlsplit(a), urllib.parse.urlsplit(b)
    host = lambda p: (p.hostname or "").removeprefix("www.")
    path = lambda p: urllib.parse.unquote(p.path).rstrip("/").lower() or "/"
    if host(pa) != host(pb) or path(pa) != path(pb):
        return False
    return not pa.query or pa.query == pb.query


def home_page(url):
    return (urllib.parse.urlsplit(url).path.rstrip("/") or "/") in {"/", "/home", "/index.html", "/en", "/en-us"}


def title_of(body):
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
    return re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""


def similar(a, b):
    """Titles match if one recorded title is still the core of the page's title (sites add and drop suffixes)."""
    norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
    a, b = norm(a), norm(b)
    return bool(a and b) and (a in b or b in a)


robots_cache = {}


def robots_allows(url):
    parts = urllib.parse.urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"
    if origin not in robots_cache:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(origin + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=10) as r:
                rp.parse(r.read(200_000).decode("utf-8", "replace").splitlines())
        except Exception:
            rp = None          # no readable robots.txt: nothing asks us to stay away
        robots_cache[origin] = rp
    rp = robots_cache[origin]
    return rp is None or rp.can_fetch("LinkWatch", url)


def check(url):
    out = {"url": url}
    host = urllib.parse.urlsplit(url).hostname
    if host in BY_HAND:
        return {**out, "state": "hand", "why": BY_HAND[host]}
    if not robots_allows(url):
        return {**out, "state": "unread", "why": "robots.txt asks automated tools not to read it"}
    record = Record()
    opener = urllib.request.build_opener(record)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/pdf,*/*;q=0.8"})
    try:
        with opener.open(req, timeout=TIMEOUT) as r:
            out["code"] = r.status
            out["final"] = r.geturl()
            kind = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            out["type"] = kind
            if "html" in kind:
                out["title"] = title_of(r.read(400_000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        out["code"] = e.code
        out["final"] = e.geturl() or url
        if e.code in (404, 410):
            out.update(state="broken", why=f"the site answered {e.code} (page not found)")
        else:
            out.update(state="unread", why=f"the site answered {e.code}")
    except urllib.error.URLError as e:
        reason = e.reason
        if isinstance(reason, socket.gaierror):
            out.update(state="broken", why="the site's address no longer exists")
        elif isinstance(reason, (ssl.SSLError, ssl.CertificateError)):
            out.update(state="unread", why="the site's security certificate failed")
        else:
            out.update(state="unread", why=f"could not connect ({reason})")
    except (TimeoutError, socket.timeout):
        out.update(state="unread", why="the site did not answer in time")
    except Exception as e:  # connection reset and the like
        out.update(state="unread", why=f"could not read it ({type(e).__name__})")
    if record.hops:
        out["hops"] = record.hops
    if out.get("state") == "unread" and host in PERSISTENT and record.hops:
        # The identifier resolved: that is the link we keep. The publisher's own page refusing us does not matter.
        out.update(state="ok", why="the identifier resolves; the publisher's page refuses automated visits")
    if "state" in out:
        return out
    final, title = out["final"], out.get("title", "")
    if title and CHALLENGE.search(title):
        out.update(state="unread", why=f"the site showed a check for automated visitors (\"{title}\")")
    elif title and NOT_FOUND.search(title):
        out.update(state="broken", why=f"the page says \"{title}\"")
    elif not same_page(url, final) and home_page(final) and not home_page(url):
        out.update(state="broken", why="the site sends this address to its home page")
    elif url.lower().endswith(".pdf") and "html" in out.get("type", ""):
        out.update(state="moved" if not same_page(url, final) else "changed",
                   why="a PDF was expected but a web page opened")
    elif host in PERSISTENT:
        out["state"] = "ok"
    elif not same_page(url, final):
        permanent = any(code in (301, 308) for code, _ in record.hops)
        out.update(state="moved", why=("moved for good" if permanent else "redirects") + f" to {final}")
    else:
        out["state"] = "ok"
    return out


def read(urls):
    by_host = {}
    for url in urls:
        by_host.setdefault(urllib.parse.urlsplit(url).hostname, []).append(url)

    def one_host(host_urls):
        results = []
        for i, url in enumerate(host_urls):
            if i:
                time.sleep(PAUSE)
            results.append(check(url))
        # If a site's own home page is "not found" too, the site is down (VCAT was, overnight on
        # 21 December 2026): its 404s say nothing about our links, so they count as unread this week.
        if any(r.get("state") == "broken" and r.get("code") in (404, 410) for r in results):
            parts = urllib.parse.urlsplit(host_urls[0])
            root = f"{parts.scheme}://{parts.netloc}/"
            home = next((r for r in results if r["url"] == root), None)
            if home is None:
                time.sleep(PAUSE)
                home = check(root)
            if home.get("state") not in ("ok", "moved"):
                for r in results:
                    if r.get("state") == "broken":
                        r.update(state="unread", why="the whole site was down: even its home page was not found")
        return results

    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for batch in pool.map(one_host, by_host.values()):
            for r in batch:
                results[r["url"]] = r
    return results


def compare_titles(results, recorded):
    for url, r in results.items():
        want = (recorded.get(url) or {}).get("title")
        if r.get("state") == "ok" and want and r.get("title") and not similar(want, r["title"]):
            r.update(state="changed", why=f"the title is now \"{r['title']}\", not \"{want}\"")


ISSUE_TITLE = "Links to check"
HAND_AFTER = 35   # days a link can go unread, with no check by hand, before the issue lists it


def github(method, path, body=None):
    import os
    req = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}{path}",
                                 method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                                          "Accept": "application/vnd.github+json", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def by_hand():
    return json.loads(BY_HAND_FILE.read_text()) if BY_HAND_FILE.exists() else {}


def problems(links, today):
    """The links someone needs to act on, with what to do about each."""
    rows, hand = [], by_hand()
    now = datetime.date.fromisoformat(today)
    for url, r in sorted(links.items()):
        state, since = r.get("state"), r.get("since", today)
        if state in ("broken", "moved", "changed"):
            rows.append((state, url, r.get("why", ""), r.get("pages", []), since))
        elif state in ("unread", "hand"):
            last = (hand.get(url) or {}).get("checked")
            fresh = last and (now - datetime.date.fromisoformat(last)).days < HAND_AFTER
            if not fresh and (now - datetime.date.fromisoformat(since)).days >= HAND_AFTER:
                rows.append(("unread", url, r.get("why", ""), r.get("pages", []), last or since))
    return rows


def update_issue(links, today):
    import os
    owner = os.environ["GITHUB_REPOSITORY"].split("/")[0]
    rows = problems(links, today)
    what = {"broken": "Broken: the page has gone. Find where it went, or remove the link.",
            "moved": "Moved: the page has a new address. Change the link to it.",
            "changed": "Title changed: open the page and check it still says what we cite it for.",
            "unread": f"Not checked for {HAND_AFTER} days or more, because the site refuses automated checks. "
                      "Open these in a browser, then record the date in links-by-hand.json."}
    open_issues = [i for i in github("GET", "/issues?state=open&per_page=100")
                   if i["title"] == ISSUE_TITLE and "pull_request" not in i]
    issue = open_issues[0] if open_issues else None
    if not rows:
        if issue:
            github("POST", f"/issues/{issue['number']}/comments", {"body": f"Every outside link works again ({today})."})
            github("PATCH", f"/issues/{issue['number']}", {"state": "closed"})
        return
    lines = [f"@{owner} The weekly link check on {today} found {len(rows)} link{'s' if len(rows) != 1 else ''} to look at.", ""]
    for state in ("broken", "moved", "changed", "unread"):
        mine = [r for r in rows if r[0] == state]
        if not mine:
            continue
        lines += [f"**{what[state]}**", ""]
        if state == "unread":   # one line per site: these come in blocks
            sites = {}
            for _, url, why, pages, since in mine:
                sites.setdefault(urllib.parse.urlsplit(url).hostname, []).append(url)
            lines += [f"- {host}: {len(urls)} link{'s' if len(urls) != 1 else ''}" for host, urls in sorted(sites.items())]
        else:
            lines += [f"- {url}  \n  {why}. On: {', '.join(pages)}. Since {since}." for _, url, why, pages, since in mine]
        lines.append("")
    lines.append("This issue updates itself each week and closes once every link works. "
                 "Run `python3 scripts/link-watch.py` for the full list.")
    urls = sorted(r[1] for r in rows)
    body = "\n".join(lines) + f"\n\n<!-- urls: {' '.join(urls)} -->\n"
    if not issue:
        github("POST", "/issues", {"title": ISSUE_TITLE, "body": body})
        return
    before = set(re.search(r"<!-- urls: (.*?) -->", issue.get("body") or "", re.S).group(1).split()
                 if re.search(r"<!-- urls: (.*?) -->", issue.get("body") or "", re.S) else [])
    github("PATCH", f"/issues/{issue['number']}", {"body": body})
    new = [u for u in urls if u not in before]
    if new:   # a comment, so GitHub emails the owner about the new ones; a quiet week sends nothing
        github("POST", f"/issues/{issue['number']}/comments",
               {"body": f"@{owner} {len(new)} more to look at:\n\n" + "\n".join(f"- {u}" for u in new)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--read", action="store_true", help="open the links (otherwise report from link-status.json)")
    ap.add_argument("--write", action="store_true", help="save what was found in link-status.json")
    ap.add_argument("--pages", nargs="*", help="only the links on these pages")
    ap.add_argument("--strict", action="store_true", help="exit 1 if a link is broken")
    ap.add_argument("--summary", help="also write a Markdown report to this file")
    ap.add_argument("--issue", action="store_true", help="open, update or close the GitHub issue")
    a = ap.parse_args()

    today = datetime.date.today().isoformat()
    old = json.loads(STATUS.read_text()) if STATUS.exists() else {"links": {}}
    recorded = json.loads(SOURCES.read_text()).get("sources", {}) if SOURCES.exists() else {}
    links = outside_links(set(a.pages) if a.pages is not None else None)

    if a.read:
        results = read(links)
        compare_titles(results, recorded)
        for url, r in results.items():
            r["pages"] = links[url]
            before = old["links"].get(url, {})
            # How long a link has been in a bad state, so a link refused for weeks gets a look by hand.
            r["since"] = before.get("since", today) if before.get("state") == r["state"] else today
            r["read"] = today
    else:
        results = {url: old["links"][url] for url in links if url in old["links"]}

    groups = {}
    for r in results.values():
        groups.setdefault(r.get("state", "unknown"), []).append(r)
    order = ["broken", "moved", "changed", "unread", "hand", "ok"]
    lines = [f"Outside links: {len(results)} checked"
             + "".join(f", {len(groups.get(s, []))} {s}" for s in order if groups.get(s))]
    for state in order[:-2]:
        for r in sorted(groups.get(state, []), key=lambda r: r["url"]):
            lines.append(f"  {state.upper():8} {r['url']}\n           {r.get('why', '')}"
                         f" (since {r.get('since', '?')}; on {', '.join(r.get('pages', []))})")
    if not a.read:
        missing = [u for u in links if u not in old["links"]]
        if missing:
            lines.append(f"  {len(missing)} links have not been read yet: run with --read")
    print("\n".join(lines))

    if a.summary:
        md = [f"### Outside links\n\n{lines[0]}\n"]
        for state in order[:-2]:
            if groups.get(state):
                md.append(f"\n**{state.capitalize()}**\n")
                md += [f"- {r['url']}: {r.get('why', '')} (on {', '.join(r.get('pages', []))})"
                       for r in sorted(groups[state], key=lambda r: r["url"])]
        Path(a.summary).write_text("\n".join(md) + "\n")

    if a.write and a.read:
        keep = {} if a.pages is None else {u: v for u, v in old["links"].items() if u not in results}
        keep.update(results)
        current = outside_links() if a.pages is not None else links
        keep = {u: keep[u] for u in sorted(keep) if u in current}
        STATUS.write_text(json.dumps({"read": today, "links": keep}, indent=1, ensure_ascii=False) + "\n")

    if a.issue:
        update_issue(json.loads(STATUS.read_text())["links"], today)

    if a.strict and groups.get("broken"):
        sys.exit(1)


if __name__ == "__main__":
    main()
