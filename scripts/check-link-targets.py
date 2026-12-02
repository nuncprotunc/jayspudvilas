"""Check authored links and shared navigation without installing dependencies."""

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
        if outside:
            self.external = True
            if (target != "_blank" or not {"noopener", "noreferrer"} <= set(attrs.get("rel", "").split())
                    or "new-tab-note" not in attrs.get("aria-describedby", "").split()):
                self.errors.append((self.getpos()[0], f"External link needs a safe new tab and a warning: {href}"))
        elif target not in {"", "_self"}:
            self.errors.append((self.getpos()[0], f"Use the default browser action: {href}"))


def main():
    pages = [p for p in ROOT.rglob("*.html") if not any(
        part.startswith((".", "_")) or part == "node_modules" for part in p.relative_to(ROOT).parts)]
    errors = []
    for path in [*sorted(pages), ROOT / "js/components.js", ROOT / "LICENSE-CONTENT.md"]:
        check = LinkCheck()
        check.feed(path.read_text(encoding="utf-8"))
        check.close()
        if path.suffix == ".html" and check.external and check.legend_count != 1:
            check.errors.append((1, "The page needs one new-tab-note legend for its link warnings."))
        for line, message in check.errors:
            errors.append(f"{path.relative_to(ROOT)}:{line}: {message}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Link targets passed on {len(pages)} HTML pages, the shared navigation and the content licence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
