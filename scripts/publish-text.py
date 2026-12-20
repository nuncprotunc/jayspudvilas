#!/usr/bin/env python3
"""Write the citations, summaries and publishing text for every versioned work from versions.json.

versions.json (master: glasscase.org/versions.json, identical copy on each site) holds, for each
work, its title, version, DOI, year, first-release date, summary and live address. Everything that
repeats those facts is generated from it, so a version bump changes one file:

  - on this site, every element marked data-cite="apa" or data-cite="aglc" (with data-version="ITEM")
    gets the APA 7 or AGLC4 citation, and every element marked data-summary="ITEM" gets the summary;
  - with --write, every version number that check-versions.py says must be current is set to the
    current version: inside elements marked data-version="ITEM", in the <title>, meta tags and JSON-LD
    of the item's own pages, and on README/CITATION lines that name the item (PDFs still need a rebuild);
  - on glasscase.org, PUBLISHING.md gets the text to paste into Zenodo, LinkedIn and ORCID;
  - every element marked data-shared="KEY" gets block KEY from shared-text.json (wording the three
    sites' privacy sections share), with that site's words for {We}, {Site}, {email} and so on.

Usage:
  python3 scripts/publish-text.py            check: fail if any marked element or PUBLISHING.md is stale
  python3 scripts/publish-text.py --write    rewrite them

check-versions.py runs the check too, so a stale citation fails the usual checks.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUTHOR_AGLC = "Jayden Spudvilas-Powell"
AUTHOR_APA = "Spudvilas-Powell, J."
ORCID = "0009-0000-0945-0380"
SKIP_DIRS = {"node_modules", "vendor", "fonts", ".git", "_cv"}


def site():
    s = str(ROOT)
    return "lightkey" if "lightkey" in s else "glasscase" if "glasscase" in s else "jayspudvilas"


def label(it):
    return ("Alpha " if it["style"] == "alpha" else "Version ") + it["version"]


def short_label(it):
    return ("Alpha " if it["style"] == "alpha" else "v") + it["version"]


def registered(title):
    return title.replace("GlassCase", "GlassCase®")


def apa(it, tag="i"):
    note = f" {it['apa_note']}" if it.get("apa_note") else ""
    return (f"{AUTHOR_APA} ({it['year']}). <{tag}>{html.escape(it['apa_title'], quote=False)}</{tag}> "
            + (f"({label(it)}){note}. Zenodo. https://doi.org/{it['doi']}" if it.get("doi")
               else f"({label(it)}){note}. LightKey. {it['url']}"))


def aglc(it, tag="i", url_class=None):
    # A work with no DOI yet is cited by its web address until it is deposited on Zenodo.
    url = f"&lt;https://doi.org/{it['doi']}&gt;." if it.get("doi") else f"&lt;{it['url']}&gt;."
    if url_class:
        url = f'<span class="{url_class}">{url}</span>'
    return (f"{AUTHOR_AGLC}, <{tag}>{html.escape(it['title'], quote=False)}</{tag}> "
            f"({it['type']}, {label(it)}, {'Zenodo, ' if it.get('doi') else ''}{it['year']}) {url}")


START = re.compile(r'<(?P<el>[a-z0-9]+)(?P<attrs>[^>]*\bdata-(?P<kind>cite|summary|shared)="(?P<val>[^"]+)"[^>]*)>')
SHARED = {}


def closing(text, el, pos):
    """Index of the </el> that closes the element whose content starts at pos (nested same tags allowed)."""
    depth, tag = 1, re.compile(rf"<(/?){el}\b[^>]*>")
    for m in tag.finditer(text, pos):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return m.start()
    raise ValueError(f"unclosed <{el}>")


def generated(m, inner, items, problems, path):
    attrs, key = m.group("attrs"), m.group("val")
    if m.group("kind") == "shared":
        block = SHARED.get("blocks", {}).get(key)
        if block is None:
            problems.append(f"{path}: data-shared=\"{key}\" is not a block in shared-text.json")
            return None
        for name, value in SHARED["sites"][site()].items():
            block = block.replace("{" + name + "}", value)
        return block
    if m.group("kind") == "summary":
        if key not in items:
            problems.append(f"{path}: data-summary=\"{key}\" is not an item in versions.json")
            return None
        new = (html.escape(items[key]["summary"], quote=False)
               .replace("\u2019", "&rsquo;").replace("\u2013", "&ndash;").replace("\u2014", "&mdash;"))
        return re.sub(r"\*([^*]+)\*", r"<i>\1</i>", new)  # *Case name* in versions.json is italic
    v = re.search(r'data-version="([^"]+)"', attrs)
    item = v and items.get(v.group(1))
    if not item:
        problems.append(f"{path}: a data-cite element has no data-version naming an item in versions.json")
        return None
    tag = (re.search(r"<(em|cite|i)>", inner) or [None, "i"])[1]
    url_class = re.search(r'<span class="([^"]+)">&lt;https', inner)
    return apa(item, tag) if key == "apa" else aglc(item, tag, url_class and url_class.group(1))


VER = re.compile(r"(?<![\w.])(v|Version |version |Alpha |alpha )(\d+\.\d+(?:\.\d+)?)(?![\w])")
DV = re.compile(r'<(?P<el>[a-z0-9]+)[^>]*\bdata-version="(?P<key>[^"]+)"[^>]*>')


def fam(prefix):
    return "alpha" if prefix.strip().lower() == "alpha" else "v"


def set_versions(fragment, it):
    return VER.sub(lambda m: m.group(1) + it["version"] if fam(m.group(1)) == it["style"] else m.group(0), fragment)


def bump_page(text, items, rel):
    out, pos = [], 0
    for m in DV.finditer(text):
        if m.start() < pos or m.group("key") not in items:
            continue
        close = closing(text, m.group("el"), m.end())
        out.append(text[pos:m.end()])
        out.append(set_versions(text[m.end():close], items[m.group("key")]))
        pos = close
    out.append(text[pos:])
    text = "".join(out)
    me = f"{site()}:{rel}"
    for it in items.values():
        if me in [it["home"], *it.get("also", [])]:
            head_end = text.find("</head>")
            if head_end > 0:
                text = set_versions(text[:head_end], it) + text[head_end:]
    return text


def bump_text_file(text, items):
    lines = []
    for line in text.split("\n"):
        named = [it for it in items.values() if it["name"].lower() in line.lower()
                 or any(a.lower() in line.lower() for a in it.get("aliases", []))]
        lines.append(set_versions(line, named[0]) if len(named) == 1 else line)
    return "\n".join(lines)


def regenerate(text, items, problems, path):
    out, pos = [], 0
    for m in START.finditer(text):
        if m.start() < pos:
            continue
        close = closing(text, m.group("el"), m.end())
        inner = text[m.end():close]
        new = generated(m, inner, items, problems, path)
        out.append(text[pos:m.end()])
        out.append(inner if new is None else new)
        pos = close
    out.append(text[pos:])
    return "".join(out)


def publishing(items):
    out = ["# Publishing text",
           "",
           "Generated from versions.json by `python3 scripts/publish-text.py --write`. Do not edit by hand:",
           "change versions.json and run the script. Paste from here into Zenodo (on each new version),",
           "LinkedIn and ORCID. The LinkedIn and ORCID entries carry no version number and use the",
           "first-release date, and they link to the all-versions DOI, so they need no change when a new",
           "version comes out.",
           ""]
    for key, it in items.items():
        if "title" not in it:
            continue
        nla = " Not legal advice." if it.get("legal_advice_note") else ""
        desc = f"{it['summary'].replace('*', '')}{nla} Live version: {it['url']}"
        if not it.get("doi"):
            out += [f"## {it['name']}",
                    "",
                    f"Not yet on Zenodo. Make a new upload with the fields below, then add its all-versions DOI to versions.json.",
                    "",
                    "**Zenodo (New upload)**",
                    "",
                    f"- Title: {registered(it['title'])}",
                    f"- Version: {short_label(it)}",
                    f"- Publisher: Zenodo",
                    f"- Creator: {AUTHOR_APA.split(',')[0]}, Jayden (ORCID {ORCID})",
                    f"- Description, first paragraph: {desc}",
                    ""]
            continue
        out += [f"## {it['name']}",
                "",
                f"Current: {it['name']} {label(it)}, all-versions DOI {it['doi']}, first released {it['released']}.",
                "",
                "**Zenodo (New version)**",
                "",
                f"- Title: {registered(it['title'])}",
                f"- Version: {short_label(it)}",
                f"- Publisher: Zenodo",
                f"- Creator: {AUTHOR_APA.split(',')[0]}, Jayden (ORCID {ORCID})",
                f"- Description, first paragraph: {desc}",
                "",
                "**LinkedIn Publications and ORCID Works**",
                "",
                f"- Title: {registered(it['title'])}",
                f"- Publisher (LinkedIn) / Journal or publisher (ORCID): Zenodo (CERN / DataCite · DOI {it['doi']})",
                f"- Date: {it['released']}",
                f"- URL: https://doi.org/{it['doi']}",
                f"- Description: {desc}",
                "",
                "**Citations**",
                "",
                f"- APA 7: {re.sub(r'</?i>', '*', apa(it))}",
                f"- AGLC4: {re.sub(r'</?i>', '*', aglc(it)).replace('&lt;', '<').replace('&gt;', '>')}",
                ""]
    return "\n".join(out)


def main():
    write = "--write" in sys.argv
    reg = json.loads((ROOT / "versions.json").read_text(encoding="utf-8"))
    items = reg["items"]
    problems, stale, changed = [], [], []   # set before the shared-text comparison below, which can add a problem
    shared_file = ROOT / "shared-text.json"
    if shared_file.exists():
        SHARED.update(json.loads(shared_file.read_text(encoding="utf-8")))
        for peer in ("glasscase", "lightkey", "jayspudvilas", "nuncprotunc/jayspudvilas"):
            for base in (ROOT.parent, ROOT.parent.parent):
                other = base / peer / "shared-text.json"
                if other.is_file() and other.resolve() != shared_file.resolve() \
                        and json.loads(other.read_text(encoding="utf-8")) != SHARED:
                    problems.append(f"shared-text.json differs from {other}. Copy the master (glasscase) to every site.")
    for path in sorted(ROOT.rglob("*.html")):
        if set(path.relative_to(ROOT).parts) & SKIP_DIRS:
            continue
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT)
        new = bump_page(text, items, rel.as_posix()) if write else text
        if "data-cite=" in new or "data-summary=" in new or "data-shared=" in new:
            new = regenerate(new, items, problems, rel)
        if new != text:
            (changed if write else stale).append(str(rel))
            if write:
                path.write_text(new, encoding="utf-8")
    if write:
        for path in [*ROOT.glob("*.md"), *ROOT.glob("*.cff")]:
            if path.name in {"WORKFLOW.md", "PUBLISHING.md"}:
                continue
            text = path.read_text(encoding="utf-8")
            new = bump_text_file(text, items)
            if new != text:
                path.write_text(new, encoding="utf-8")
                changed.append(path.name)
    if site() == "glasscase":
        pub = ROOT / "PUBLISHING.md"
        want = publishing(items)
        have = pub.read_text(encoding="utf-8") if pub.exists() else ""
        if have != want:
            (changed if write else stale).append("PUBLISHING.md")
            if write:
                pub.write_text(want, encoding="utf-8")
    for p in problems:
        print(p, file=sys.stderr)
    if write:
        print("Rewrote: " + (", ".join(changed) if changed else "nothing (already up to date)"))
    elif stale:
        print("Out of date with versions.json (run python3 scripts/publish-text.py --write): " + ", ".join(stale), file=sys.stderr)
    if problems or (stale and not write):
        sys.exit(1)
    if not write:
        print("Publishing text passed: every marked citation, summary and shared block matches versions.json and shared-text.json.")


if __name__ == "__main__":
    main()
