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
    """Every menu lists the header's links in the header's order: the footer, and any
    <nav> in a page (a 404 page's links, a no-script menu) that repeats two or more of them."""
    text = (ROOT / "js/components.js").read_text(encoding="utf-8")
    link = re.compile(r'<a\s[^>]*href="(/[^"#?]*)[^"]*"')

    def tidy(href):
        href = href.removesuffix("index.html").removesuffix(".html")
        return href if href == "/" else href.rstrip("/")

    def links(source, marker):
        start = source.find(marker)
        if start < 0:
            return None
        return [tidy(h) for h in link.findall(source[start:source.find("</nav>", start)])]

    header, footer = links(text, 'class="site-nav"'), links(text, 'class="site-footer__cols"')
    if header is None or footer is None:
        return ["js/components.js: the header menu or the footer menu was not found."]
    wanted = ", ".join(header)

    def out_of_order(found):
        places = [header.index(h) for h in found if h in header]
        return len(places) > 1 and places != sorted(places)

    errors = [f"js/components.js: the footer menu is missing the header link {h}" for h in header if h not in footer]
    if out_of_order(footer):
        errors.append(f"js/components.js: the footer menu is out of the header's order ({wanted})")
    for path in sorted(pages):
        source = path.read_text(encoding="utf-8")
        for block in re.findall(r"<nav\b.*?</nav>", source, re.S):
            if out_of_order([tidy(h) for h in link.findall(block)]):
                line = source[:source.find(block)].count("\n") + 1
                errors.append(f"{path.relative_to(ROOT)}:{line}: this menu is out of the header's order ({wanted})")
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
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Link targets passed on {len(pages)} HTML pages, the shared navigation and the content licence. "
          "Every menu follows the header's order.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
