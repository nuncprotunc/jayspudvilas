"""Check authored links and shared navigation without installing dependencies."""

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FAMILY = {"jayspudvilas.com", "glasscase.org", "lightkey.org"}


class LinkCheck(HTMLParser):
    def __init__(self):
        super().__init__()
        self.errors = []
        self.external = False
        self.legend_count = 0

    def handle_starttag(self, name, attributes):
        attrs = dict(attributes)
        if attrs.get("id") == "new-tab-note":
            self.legend_count += 1
        href = attrs.get("href", "")
        if name != "a" or not href or href == "[URL]":
            return
        url = urlsplit(href)
        outside = (url.scheme in {"", "http", "https"} and url.hostname
                   and url.hostname.removeprefix("www.") not in FAMILY and "download" not in attrs)
        target = attrs.get("target", "").lower()
        if "site-footer__wcag-badge" in attrs.get("class", "").split():
            # W3C asks for its conformance logo to link to its explanation. The badge
            # opens it in the same tab, so it carries no new-tab arrow beside the logo.
            if target not in {"", "_self"}:
                self.errors.append((self.getpos()[0], f"The WCAG badge opens in the same tab: {href}"))
            return
        if outside:
            self.external = True
            if (target != "_blank" or not {"noopener", "noreferrer"} <= set(attrs.get("rel", "").split())
                    or "new-tab-note" not in attrs.get("aria-describedby", "").split()):
                self.errors.append((self.getpos()[0], f"External link needs a safe new tab and a warning: {href}"))
        elif target not in {"", "_self"}:
            self.errors.append((self.getpos()[0], f"Use the default browser action: {href}"))


def menu_order_errors(pages):
    """Every site menu follows one order: Home first, then the header's pages in the header's
    order, then the utility links (Glossary, Corrections, Use, Privacy & Legal), then the sister
    sites in the header's order. A site menu is the footer (its columns and the three-sites
    strip under them), or any <nav> in a page (a 404 page's
    links, a no-script menu) that repeats two or more header links; each must hold every header
    link. Links that are none of these (a home-page section, a pathway, a social site) can sit
    anywhere."""
    text = (ROOT / "js/components.js").read_text(encoding="utf-8")
    link = re.compile(r'<a\s[^>]*href="([^"]*)"')
    sisters = ("glasscase.org", "lightkey.org", "jayspudvilas.com")
    utility = ("/glossary", "/corrections", "/legal")

    def tidy(href):
        if href.startswith("mailto:"):
            return "mailto"
        site = re.match(r"https?://(?:www\.)?([^/]+)/?$", href)
        if site:
            return site.group(1) if site.group(1) in sisters else None
        if not href.startswith("/") or "#" in href or "?" in href:
            return None
        href = href.removesuffix("index.html").removesuffix(".html")
        return href if href == "/" else href.rstrip("/")

    def links(source, marker):
        start = source.find(marker)
        if start < 0:
            return None
        return [t for t in (tidy(h) for h in link.findall(source[start:source.find("</nav>", start)])) if t]

    header, footer = links(text, 'class="site-nav"'), links(text, 'class="site-footer__cols"')
    # The three-sites strip under the footer menu carries the sister sites
    fam = text.find('class="family"')
    if footer is not None and fam >= 0:
        footer += [t for t in (tidy(h) for h in link.findall(text[fam:text.find("</div>", fam)])) if t and t != "/"]
    if header is None or footer is None:
        return ["js/components.js: the header menu or the footer menu was not found."]
    pages_ = [h for h in header if h not in sisters]
    sister_ = [h for h in header if h in sisters]
    wanted = ", ".join(["Home", *pages_, "Glossary / Corrections / Legal", *sister_])

    def problems(found):
        rank = {"/": 0}
        for i, h in enumerate(pages_):
            rank[h] = 1 + i
        for u in utility:
            rank[u] = 100
        for i, h in enumerate(sister_):
            rank[h] = 200 + i
        order = [rank[h] for h in found if h in rank]
        missing = [h for h in header if h not in found]
        return (order != sorted(order)), missing

    errors = []
    bad, missing = problems(footer)
    errors += [f"js/components.js: the footer menu is missing the header link {h}" for h in missing]
    if bad:
        errors.append(f"js/components.js: the footer menu is out of order (wanted {wanted})")
    for path in sorted(pages):
        source = path.read_text(encoding="utf-8")
        for block in re.findall(r"<nav\b.*?</nav>", source, re.S):
            found = [t for t in (tidy(h) for h in link.findall(block)) if t]
            if sum(h in header for h in found) < 2 or 'class="site-nav"' in block:
                continue
            line = source[:source.find(block)].count("\n") + 1
            bad, missing = problems(found)
            if bad:
                errors.append(f"{path.relative_to(ROOT)}:{line}: this menu is out of order (wanted {wanted})")
            errors += [f"{path.relative_to(ROOT)}:{line}: this menu is missing the header link {h}" for h in missing]
    return errors


def sitemap_errors(pages):
    """sitemap.xml lists every page that search engines may index, and nothing that is not
    there. A page's <lastmod> is checked by scripts/check-dates.py (the day its text last
    changed). For other files, such as PDFs, <lastmod> is no earlier than the file's last change;
    a file with changes not yet committed counts as changed today."""
    import datetime
    import subprocess
    sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    host = (ROOT / "CNAME").read_text(encoding="utf-8").strip()
    entries = dict(re.findall(r"<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>", sitemap))
    locs = re.findall(r"<loc>(.*?)</loc>", sitemap)
    errors = [f"sitemap.xml: {u} has no <lastmod>" for u in locs if u not in entries]

    def file_for(url):
        rel = url.removeprefix(f"https://{host}/")
        for candidate in (rel, rel + "index.html", rel + ".html", rel + "/index.html"):
            if candidate and (ROOT / candidate).is_file():
                return ROOT / candidate
        return ROOT / "index.html" if rel == "" else None

    def changed(path):
        rel = str(path.relative_to(ROOT))
        try:
            dirty = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=ROOT,
                                   capture_output=True, text=True, check=True).stdout.strip()
            if dirty:
                return datetime.date.today().isoformat()
            return subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel], cwd=ROOT,
                                  capture_output=True, text=True, check=True).stdout.strip() or None
        except (OSError, subprocess.CalledProcessError) as e:
            sys.exit(f'git could not say when {rel} last changed: {e}')

    listed = set()
    for url in locs:
        path = file_for(url)
        if path is None:
            errors.append(f"sitemap.xml: {url} is listed, but there is no such file")
            continue
        listed.add(path.resolve())
        # A page's date is checked by scripts/check-dates.py against its last change of TEXT, so a
        # menu, a style or a daily automated reading does not make every page look newly changed.
        # Other files (PDFs) have no text to compare: their date follows the file.
        if path.suffix == ".html":
            continue
        when = changed(path)
        if when and entries.get(url, "") < when:
            errors.append(f"sitemap.xml: {url} has lastmod {entries.get(url)}, but the page changed on {when}")
    for path in pages:
        head = path.read_text(encoding="utf-8")[:4000]
        if path.resolve() not in listed and "noindex" not in head:
            errors.append(f"sitemap.xml: {path.relative_to(ROOT)} is not listed")
    return errors


def main():
    pages = [p for p in ROOT.rglob("*.html") if not any(
        part.startswith((".", "_")) or part == "node_modules" for part in p.relative_to(ROOT).parts)]
    errors = []
    for path in [*sorted(pages), ROOT / "js/components.js", ROOT / "LICENSE-CONTENT.md"]:
        check = LinkCheck()
        check.feed(path.read_text(encoding="utf-8"))
        check.close()
        if path.suffix == ".html" and check.external and check.legend_count != 1:
            check.errors.append((1, "The page needs one hidden new-tab-note for its link warnings."))
        for line, message in check.errors:
            errors.append(f"{path.relative_to(ROOT)}:{line}: {message}")
    errors.extend(menu_order_errors(pages))
    errors.extend(sitemap_errors(pages))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Link targets passed on {len(pages)} HTML pages, the shared navigation and the content licence. "
          "Every menu follows the site order, and the sitemap is complete and up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
