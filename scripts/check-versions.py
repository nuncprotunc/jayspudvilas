#!/usr/bin/env python3
"""Check every version number and Zenodo DOI on this site against versions.json.

versions.json is the one list of current versions for glasscase.org, lightkey.org and
jayspudvilas.com. The master is https://glasscase.org/versions.json; each site keeps an
identical copy. The check fails when:

  1. a version number in a page is not accounted for. Every version number in a page's body
     must sit inside an element marked with one of:
       data-version="ITEM"     states ITEM's current version; it must match versions.json
       data-version-history    a past version, a dated note or a correction: left alone
       data-version-ignore     not one of our versions (WCAG 2.2, a book's edition)
  2. a page that belongs to an item (its "home" or "also" pages) names another version of that
     item in its <title>, meta tags or JSON-LD;
  3. a text file listed for an item (the JSX visualiser) names another version of that item;
  4. a Zenodo DOI anywhere on the site is not one of the DOIs in versions.json;
  5. a PDF names a version that its source page does not, or does not name its item's version;
  6. this site's versions.json differs from another site's copy that can be found.

Usage: python3 scripts/check-versions.py
Other copies are looked for in the folders listed in VERSIONS_PEERS (separated by ':'), in
the usual sibling folders, and at https://glasscase.org/versions.json.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VER = re.compile(r"(?<![\w.])(v|Version |version |Alpha |alpha )(\d+\.\d+(?:\.\d+)?)(?![\w])")
DOI = re.compile(r"zenodo\.(\d{6,9})")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
SKIP_DIRS = {"node_modules", "vendor", "fonts", ".git"}


def family(prefix):
    return "alpha" if prefix.strip().lower() == "alpha" else "v"


def norm(text):
    return re.sub(r"\s+", " ", text)


def versions_in(text):
    return [(family(m.group(1)), m.group(2), m.group(0)) for m in VER.finditer(norm(text))]


class Page(HTMLParser):
    """Collects every version string in the body with the marker that covers it, and the
    version strings in <title>, meta tags and JSON-LD."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.body = []      # (marker, item, found, line, text)
        self.head = []      # (where, found, text)
        self.mirror = []    # text of marked elements, for JSON-LD that repeats them
        self.marked = {}    # id(element) -> collected text
        self.in_ld = False
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("content"):
            for f, n, s in versions_in(a["content"]):
                self.head.append(("meta " + (a.get("name") or a.get("property") or ""), (f, n, s), a["content"]))
        if tag in VOID:
            return
        marker = None
        if "data-version" in a:
            marker = ("item", a["data-version"])
        elif "data-version-history" in a:
            marker = ("history", None)
        elif "data-version-ignore" in a:
            marker = ("ignore", None)
        self.stack.append([tag, marker, []])
        if tag == "script":
            if (a.get("type") or "").lower() == "application/ld+json":
                self.in_ld = True
            else:
                self.skip += 1
        elif tag == "style":
            self.skip += 1

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                for t, marker, texts in self.stack[i:][::-1]:
                    if marker:
                        self.mirror.append(norm("".join(texts)))
                    if t == "script":
                        if self.in_ld:
                            self.in_ld = False
                        elif self.skip:
                            self.skip -= 1
                    elif t == "style" and self.skip:
                        self.skip -= 1
                del self.stack[i:]
                break

    def handle_data(self, data):
        for _, marker, texts in self.stack:
            if marker:
                texts.append(data)
        if self.skip:
            return
        line = self.getpos()[0]
        tags = [t for t, _, _ in self.stack]
        if self.in_ld:
            for found in versions_in(data):
                self.head.append(("JSON-LD", found, data))
            return
        if "title" in tags and "body" not in tags:
            for found in versions_in(data):
                self.head.append(("<title>", found, data))
            return
        marker = next((m for _, m, _ in reversed(self.stack) if m), None)
        for found in versions_in(data):
            self.body.append((marker, found, line, data.strip()))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def site_id(reg):
    host = (ROOT / "CNAME").read_text(encoding="utf-8").strip()
    return {"glasscase.org": "glasscase", "lightkey.org": "lightkey", "jayspudvilas.com": "jayspudvilas"}[host]


def mine(refs, site):
    out = []
    for ref in refs:
        s, _, rel = ref.partition(":")
        if s == site:
            out.extend(sorted(glob.glob(str(ROOT / rel))) if "*" in rel else [str(ROOT / rel)])
    return out


def pdf_text(path):
    if not shutil.which("pdftotext"):
        return None
    return subprocess.run(["pdftotext", path, "-"], capture_output=True, text=True).stdout


def main():
    reg = load(ROOT / "versions.json")
    items = reg["items"]
    site = site_id(reg)
    errors, notes = [], []
    current = {k: (v["style"], v["version"]) for k, v in items.items()}
    shown = {k: ("Alpha " if v["style"] == "alpha" else "v") + v["version"] for k, v in items.items()}
    dois = {v["doi"].split("zenodo.")[1] for v in items.values() if v.get("doi")}
    owner = {}
    for key, it in items.items():
        for f in mine([it["home"], *it.get("also", [])], site):
            owner[os.path.realpath(f)] = key

    pages = [p for p in ROOT.rglob("*.html") if not (set(p.relative_to(ROOT).parts) & SKIP_DIRS)
             and not any(x.startswith((".", "_")) for x in p.relative_to(ROOT).parts)]
    seen = {}
    for path in sorted(pages):
        rel = path.relative_to(ROOT)
        page = Page()
        page.feed(path.read_text(encoding="utf-8"))
        page.close()
        seen[os.path.realpath(path)] = {(f, n) for _, (f, n, _), _, _ in page.body}
        for marker, (f, n, s), line, text in page.body:
            if marker is None:
                errors.append(f"{rel}:{line}: '{s}' is not marked. Mark the element data-version=\"ITEM\", "
                              f"data-version-history or data-version-ignore: {text[:80]}")
            elif marker[0] == "item":
                key = marker[1]
                if key not in items:
                    errors.append(f"{rel}:{line}: data-version=\"{key}\" is not an item in versions.json")
                elif (f, n) != current[key]:
                    errors.append(f"{rel}:{line}: says {s} for {items[key]['name']}; the current version is {shown[key]}")
        key = owner.get(os.path.realpath(path))
        for where, (f, n, s), text in page.head:
            if key and (f, n) == current[key]:
                continue
            flat = norm(text)
            at = flat.find(s)
            start = flat.rfind('"', 0, at) + 1
            end = flat.find('"', at)
            inside = flat[start:end if end >= 0 else len(flat)]
            at = inside.find(s)
            context = inside[max(0, at - 25):at + len(s) + 25].strip()
            if any(context in m for m in page.mirror):
                continue
            who = f" for {items[key]['name']}; the current version is {shown[key]}" if key else ""
            errors.append(f"{rel}: the {where} says {s}{who}: {norm(text).strip()[:80]}")

    for key, it in items.items():
        for f in mine(it.get("also", []), site):
            if f.endswith(".html"):
                continue
            for fam, n, s in versions_in(Path(f).read_text(encoding="utf-8")):
                if (fam, n) != current[key]:
                    errors.append(f"{Path(f).relative_to(ROOT)}: says {s}; the current version of {it['name']} is {shown[key]}")

    ignore = reg.get("ignore_in_text_files", [])
    for path in [*ROOT.glob("*.md"), *ROOT.glob("*.cff")]:
        if path.name == "WORKFLOW.md":
            continue
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if any(x in line for x in ignore):
                continue
            for fam, n, s in versions_in(line):
                low = line.lower()  # APA 7 puts titles in sentence case, so match names in any case
                named = [k for k, it in items.items() if it["name"].lower() in low or any(a.lower() in low for a in it.get("aliases", []))]
                if not named:
                    errors.append(f"{path.name}:{i}: says {s} without naming which item it is: {line.strip()[:80]}")
                for k in named:
                    if (fam, n) != current[k]:
                        errors.append(f"{path.name}:{i}: says {s} for {items[k]['name']}; the current version is {shown[k]}")

    for path in ROOT.rglob("*"):
        if (set(path.relative_to(ROOT).parts) & SKIP_DIRS) or not path.is_file():
            continue
        if path.suffix not in {".html", ".md", ".js", ".jsx", ".json", ".xml", ".csv", ".cff", ".txt"} or path.name == "versions.json":
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for m in DOI.finditer(text):
            if m.group(1) not in dois:
                line = text[:m.start()].count("\n") + 1
                errors.append(f"{path.relative_to(ROOT)}:{line}: zenodo.{m.group(1)} is not an all-versions DOI in versions.json")

    pdfs = []
    for key, it in items.items():
        home = mine([it["home"]], site)
        for f in mine(it.get("pdfs", []), site):
            pdfs.append((f, key, home[0] if home else None))
    for f in mine(reg.get("other_pdfs", []), site):
        pdfs.append((f, None, None))
    if pdfs and not shutil.which("pdftotext"):
        notes.append("pdftotext is not installed, so the PDFs were not checked.")
    for f, key, source in pdfs:
        text = pdf_text(f)
        if text is None:
            break
        rel = Path(f).relative_to(ROOT)
        found = {(fam, n) for fam, n, _ in versions_in(text)}
        if key and current[key] not in found:
            errors.append(f"{rel}: does not name {items[key]['name']} {shown[key]}. Rebuild it.")
        if source:
            extra = found - seen.get(os.path.realpath(source), set())
            for fam, n in sorted(extra):
                errors.append(f"{rel}: names {'Alpha ' if fam == 'alpha' else 'v'}{n}, which its page no longer does. Rebuild it.")
        for m in DOI.finditer(text):
            if m.group(1) not in dois:
                errors.append(f"{rel}: has zenodo.{m.group(1)}, which is not an all-versions DOI. Rebuild it.")

    peers = [p for p in os.environ.get("VERSIONS_PEERS", "").split(":") if p]
    peers += [str(ROOT.parent / n) for n in ("glasscase", "lightkey", "jayspudvilas", "nuncprotunc/jayspudvilas")]
    peers += [str(ROOT.parent.parent / n) for n in ("glasscase", "lightkey", "nuncprotunc/jayspudvilas")]
    compared = set()
    for peer in peers:
        other = Path(peer) / "versions.json"
        if other.is_file() and other.resolve() != (ROOT / "versions.json").resolve() and str(other.resolve()) not in compared:
            compared.add(str(other.resolve()))
            if load(other) != reg:
                errors.append(f"versions.json differs from {other}. Copy the master (glasscase) to every site.")
    try:
        with urllib.request.urlopen("https://glasscase.org/versions.json", timeout=5) as r:
            if json.loads(r.read().decode("utf-8")) != reg:
                notes.append("versions.json differs from https://glasscase.org/versions.json. "
                             "That is expected until the master is published; otherwise copy it here.")
            compared.add("live")
    except Exception:
        pass
    if not compared:
        notes.append("No other copy of versions.json was found to compare with.")

    # Citations and summaries generated from versions.json (scripts/publish-text.py) must be current.
    pt = ROOT / "scripts" / "publish-text.py"
    if pt.exists():
        r = subprocess.run([sys.executable, str(pt)], capture_output=True, text=True)
        if r.returncode:
            errors.append((r.stderr or r.stdout).strip())

    for n in notes:
        print("Note: " + n)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        print(f"\n{len(errors)} version problem(s).", file=sys.stderr)
        sys.exit(1)
    print(f"Versions passed: every version number and DOI on {len(pages)} pages matches versions.json"
          f" ({', '.join(it['name'] + ' ' + shown[k] for k, it in items.items())}).")


if __name__ == "__main__":
    main()
