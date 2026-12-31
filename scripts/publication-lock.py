#!/usr/bin/env python3
"""The publication lock: what is published does not change without a new version.

publication-lock.json lists every published file on this site with its checksum, and every work
with its version, the words on its pages, and what Zenodo holds for it. A work is in one of two
states:

  deposited   Zenodo holds this version. The files here are byte for byte the files in that
              Zenodo record, and they stay that way. So do the words on the work's pages. To
              change either, give the work a new version number. A change to the words that is
              presentation only needs a ruling recorded here instead (--rule).
  ahead       The site's version is newer than Zenodo's. The files may still change, and every
              change shows up as a changed checksum in this file. A PDF that a builder on this
              site makes must be the pinned browser's build (scripts/pdf-build.json), dated the
              day its version came out, so the files that go to Zenodo are files anyone can
              rebuild.

The check fails when:

   1. a work in versions.json has no entry, an entry has no work, or their versions differ;
   2. a published file is missing, is not listed, or its bytes are not the bytes recorded;
   3. a deposited work's file is not one of the files in its Zenodo record;
   4. a deposited work's files or words differ from the lock on main, at the same version;
   5. a version number, or the version Zenodo is said to hold, goes down; a Zenodo record number
      changes under the same version; a work or a file kept as lodged disappears or changes;
   6. what the lock says Zenodo holds has changed and Zenodo's public record does not agree
      (asked over the network: if Zenodo cannot be reached, that is a failure, not a pass);
   7. an 'ahead' PDF was not built by the pinned browser, or its dates are not its version's day;
   8. with --built DIR: a fresh build differs from an 'ahead' PDF by a single byte, or prints
      different words from a deposited one.

Zenodo is the outside record. Nobody can edit a published Zenodo record from this repository, so
rule 6 is what stops this file from being changed to agree with a mistake.

Usage:
  python3 scripts/publication-lock.py                 check (rules 1 to 7)
  python3 scripts/publication-lock.py --built DIR     also compare a fresh build (rule 8)
  python3 scripts/publication-lock.py --online        also ask Zenodo about every work
  python3 scripts/publication-lock.py --write         record this site's files and words as they are
                                                      now. Refuses to change a deposited work.
  python3 scripts/publication-lock.py --take DIR      copy GitHub's build (the unzipped "built-pdfs"
                                                      folder) over every PDF that is not on Zenodo
                                                      yet, leave deposited PDFs alone, then --write
  python3 scripts/publication-lock.py --deposited     after a Zenodo deposit: read Zenodo and mark
                                                      each work whose files it now holds
  python3 scripts/publication-lock.py --rule WORK --note "why"
                                                      record Jay's ruling that a deposited work's
                                                      changed words need no new version
To keep a file exactly as it is for good (a submission as lodged), move its entry in the lock from
"other" to "kept" by hand and give it a "why". After that it can never change or leave.
Options:
  --base REF|FILE   the lock to compare with (default: the copy on origin/main)
  --offline         never use the network (rule 6 then fails if a claim has changed)
  --root DIR        check the site in DIR with this copy of the script
  --pin FILE        read the pinned browser from FILE, not from the site being checked

On a pull request GitHub runs the check twice: the copy in the pull request, and the copy already on
main with main's pin (.github/workflows/publication-lock.yml). So a pull request cannot pass by
loosening the check that marks it. To change the check itself, send that change alone.
The same file on glasscase.org, lightkey.org and jayspudvilas.com. Added 31 December 2026.
"""
import argparse
import datetime
import glob
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

HOSTS = {"glasscase.org": "glasscase", "lightkey.org": "lightkey", "jayspudvilas.com": "jayspudvilas"}
AGENT = "publication-lock/1.0 (+https://glasscase.org)"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
ABOUT = ("The publication lock for this site, kept by scripts/publication-lock.py (read its first lines for the "
         "rules). works: each work's version, state, the words on its pages (a checksum) and its published files. "
         "'deposited' means Zenodo holds this version and these exact files. 'ahead' means the site is newer than "
         "Zenodo. kept: files that never change, such as a submission as it was lodged. other: published files "
         "that belong to no work. rulings: decisions that a change of words needed no new version. open: what is "
         "known and not settled. Anyone can check a download against the sha256 given here.")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def vnum(text):
    m = re.search(r"\d+(?:\.\d+)+|\d+", str(text or ""))
    return m.group(0) if m else ""


def vkey(text):
    return tuple(int(p) for p in vnum(text).split(".")) if vnum(text) else ()


# ---------------------------------------------------------------- the words on a page
# The same reading as scripts/reconcile-publications.py on glasscase.org, with one thing more left
# out: the law-watch light. The daily law watch rewrites that light on a work's page by itself
# ("No change to the legislation it relies on" becomes "The legislation it relies on has changed").
# It is a status, not the work's words, and it is not printed. If it counted, the watch would
# break the lock on every deposited work the day a law changed.
#
# Changing what is left out changes every work's checksum. That is a change to the check: send it
# alone, and say so, because each deposited work then needs its words recorded again.

BLOCKS = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "div", "section", "tr", "td", "th", "dt", "dd",
          "summary", "figcaption", "label", "button", "option", "br", "article", "header", "footer",
          "nav", "aside", "main", "ul", "ol", "dl", "table", "details", "blockquote", "caption"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
LEAVE_OUT_TAGS = {"script", "style", "template", "noscript", "nav"}
LEAVE_OUT_ATTRS = {"data-cite", "data-version-history", "data-updated"}
LEAVE_OUT_CLASSES = {"vh-more", "law-watch"}


class Visible(HTMLParser):
    """The words a reader sees in the page body, one line per block. Left out: site menus, and text
    that is generated or dated on purpose (citations, version history, "Last updated" lines, the
    law-watch light)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self.buf, self.body, self.skip, self.stack = [], [], False, 0, []

    def flush(self):
        line = re.sub(r"\s+", " ", "".join(self.buf)).strip()
        if line and not line.startswith("Cite as"):
            self.lines.append(line)
        self.buf = []

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.body = True
        if tag in BLOCKS:
            self.flush()
        if tag in VOID:
            return
        a = dict(attrs)
        out = tag in LEAVE_OUT_TAGS or bool(LEAVE_OUT_ATTRS & set(a)) or bool(LEAVE_OUT_CLASSES & set((a.get("class") or "").split()))
        self.stack.append((tag, out))
        self.skip += out

    def handle_endtag(self, tag):
        if tag in BLOCKS:
            self.flush()
        if any(t == tag for t, _ in self.stack):
            while self.stack:
                t, out = self.stack.pop()
                self.skip -= out
                if t == tag:
                    break

    def handle_data(self, data):
        if self.body and not self.skip:
            self.buf.append(data)


def visible(text):
    v = Visible()
    v.feed(text or "")
    v.flush()
    return v.lines


# ---------------------------------------------------------------- this site

class Site:
    def __init__(self, root, pin=None):
        self.root = Path(root).resolve()
        cname = self.root / "CNAME"
        self.name = HOSTS.get(cname.read_text(encoding="utf-8").strip()) if cname.is_file() else None
        if not self.name:
            sys.exit(f"{self.root} is not one of the three sites (its CNAME file does not say so), so nothing was checked.")
        self.reg = load(self.root / "versions.json")
        pin = Path(pin) if pin else self.root / "scripts" / "pdf-build.json"
        self.pin = load(pin) if pin.is_file() else {}
        self.items = {k: it for k, it in self.reg["items"].items() if it["home"].partition(":")[0] == self.name}

    def mine(self, refs):
        return [r.partition(":")[2] for r in refs if r.partition(":")[0] == self.name]

    def files(self, item):
        out = []
        for rel in self.mine(item.get("pdfs", [])):
            out += sorted(str(Path(p).relative_to(self.root)) for p in glob.glob(str(self.root / rel))) if "*" in rel else [rel]
        return out

    def pages(self, item):
        return self.mine([item["home"]] + item.get("also", []))

    def words(self, item):
        """A checksum of the words a reader sees on the work's pages on this site."""
        h = hashlib.sha256()
        for rel in self.pages(item):
            p = self.root / rel
            h.update(rel.encode() + b"\n")
            if p.suffix == ".html":
                h.update("\n".join(visible(p.read_text(encoding="utf-8") if p.is_file() else "")).encode())
            elif p.is_file():   # a text file kept with the work (the visualiser's source): every byte counts
                h.update(p.read_bytes())
            h.update(b"\x00")
        return h.hexdigest()

    def version_day(self, item):
        """The day the home page says the current version came out, or None if it gives no date."""
        home = self.root / item["home"].partition(":")[2]
        text = home.read_text(encoding="utf-8") if home.is_file() else ""
        m = re.search(r"(?:Alpha|Version)\s+" + re.escape(item["version"]) + r"(?![\d.])\s*(?:</[a-z0-9]+>)?\s*,\s*(\d{1,2})(?:&nbsp;|\s)+("
                      + "|".join(MONTHS) + r")(?:&nbsp;|\s)+(\d{4})", text)
        return f"{m.group(3)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}" if m else None

    def built_here(self, rel):
        """Whether a builder on this site makes this file (scripts/pdf-build.json, "builds")."""
        return any(rel.startswith(prefix) for prefix in self.pin.get("builds", []))

    def tracked_pdfs(self):
        r = subprocess.run(["git", "ls-files", "*.pdf"], cwd=self.root, capture_output=True, text=True)
        if r.returncode:
            return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*.pdf")
                          if not {".git", "node_modules"} & set(p.relative_to(self.root).parts))
        return sorted(x for x in r.stdout.split("\n") if x)


def facts(path):
    """What a file is: its checksums and, for a PDF, its sheets, the browser that made it and its date."""
    data = Path(path).read_bytes()
    out = {"sha256": hashlib.sha256(data).hexdigest(), "md5": hashlib.md5(data).hexdigest()}
    if data[:5] == b"%PDF-":
        text = data.decode("latin1")
        out["pages"] = len(re.findall(r"/Type\s*/Page(?![s\w])", text))
        m = re.search(r"/Producer \(([^)]*)\)", text)
        out["by"] = m.group(1) if m else "unknown"
        days = sorted({d[:8] for d in re.findall(r"/(?:CreationDate|ModDate) \(D:(\d{14})", text)})
        out["dated"] = f"{days[0][:4]}-{days[0][4:6]}-{days[0][6:]}" if len(days) == 1 else ("mixed" if days else "none")
        fonts = sorted({f.split("+")[-1] for f in re.findall(r"/BaseFont\s*/([A-Za-z0-9+\-_,]+)", text)})
        if fonts:
            out["machine_fonts"] = fonts
    return out


HYPHENS = str.maketrans("", "", "-\u00ad\u2010\u2011")


class Words:
    """The words in a PDF, read two ways, because a PDF holds letters at places on a sheet and not
    words. count: how many times each word appears, wherever it sits (so a sheet set out differently
    still matches). run: every letter in the order the file holds them, with spaces and hyphens taken
    out (so a word a line break cut in two, or a reader split, still matches). Two PDFs have the same
    words if either reading matches. A changed word or number fails both."""

    def __init__(self, path):
        a = subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True)
        b = subprocess.run(["pdftotext", "-raw", str(path), "-"], capture_output=True, text=True)
        self.ok = a.returncode == 0 and b.returncode == 0
        self.count = Counter(w.translate(HYPHENS) for w in a.stdout.split()) if self.ok else Counter()
        self.run = "".join(b.stdout.split()).translate(HYPHENS) if self.ok else ""

    def same(self, other):
        return self.ok and other.ok and (self.count == other.count or self.run == other.run)


def pdf_words(path):
    return Words(path)


# ---------------------------------------------------------------- Zenodo's public record

def fetch(url, tries=4):
    """One page of a public record. A slow answer is asked for again, then reported, never guessed."""
    err = None
    for n in range(tries):
        if n:
            time.sleep(5 * n)
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": AGENT})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8")), None
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            err = f"{type(e).__name__}: {getattr(e, 'reason', e)}"[:160]
    return None, err


def zenodo_versions(doi):
    """Every published version under an all-versions DOI, oldest first: (versions, error)."""
    concept = doi.rsplit(".", 1)[1]
    seen, total, err = {}, None, None
    for q in (f"parent.id:{concept}", f"conceptrecid:{concept}"):
        seen, total = {}, None
        for page in range(1, 41):
            data, err = fetch(f"https://zenodo.org/api/records?q={q}&all_versions=true&sort=mostrecent&size=25&page={page}")
            box = data.get("hits") if isinstance(data, dict) else None
            hits = box.get("hits") if isinstance(box, dict) else None
            if hits is None:
                if page > 1:
                    return None, (err or "no answer") + f" (page {page})"
                break
            total = box.get("total") if isinstance(box.get("total"), int) else total
            for h in hits:
                seen[str(h.get("id") or h.get("recid"))] = h
            if len(hits) < 25 or (total is not None and len(seen) >= total):
                break
        if seen:
            if total is not None and len(seen) != total:
                return None, f"Zenodo says {total} versions but its pages gave {len(seen)}"
            out = []
            for rid, r in seen.items():
                md, files = r.get("metadata", {}), r.get("files") or []
                if isinstance(files, dict):
                    files = list((files.get("entries") or {}).values())
                out.append({"record": rid, "version": md.get("version") or "", "published": md.get("publication_date") or "",
                            "files": {(f.get("key") or f.get("filename") or ""): (f.get("checksum") or "").replace("md5:", "") for f in files}})
            return sorted(out, key=lambda v: (v["published"], int(v["record"] or 0))), None
    return None, err or "no records found"


# ---------------------------------------------------------------- the check

def check(site, lock, base, args, say):
    bad, notes = [], []
    works, kept, other = lock.get("works", {}), lock.get("kept", {}), lock.get("other", {})

    # 1. works and versions
    for key, it in site.items.items():
        if key not in works:
            bad.append(f"{it['name']} is in versions.json and has no entry in the lock. Run --write.")
        elif vnum(works[key].get("version")) != vnum(it["version"]):
            bad.append(f"{it['name']}: versions.json says {it['version']}, the lock says {works[key].get('version')}. Run --write.")
    for key in works:
        if key not in site.items:
            bad.append(f"The lock has an entry for '{key}', which is not a work on this site in versions.json.")

    # 2. files and bytes
    listed = {}
    for key, w in works.items():
        it = site.items.get(key)
        want = set(site.files(it)) if it else set()
        have = set(w.get("files", {}))
        for rel in sorted(want - have):
            bad.append(f"{rel} is published for {w.get('name', key)} and is not in the lock. Run --write.")
        for rel in sorted(have - want):
            bad.append(f"{rel} is in the lock for {w.get('name', key)}, and versions.json does not list it for that work.")
        for rel, rec in w.get("files", {}).items():
            listed[rel] = (key, rec)
    for group in (kept, other):
        for rel, rec in group.items():
            listed[rel] = (None, rec)
    for rel, (key, rec) in sorted(listed.items()):
        p = site.root / rel
        if not p.is_file():
            bad.append(f"{rel} is in the lock and is not in the repository.")
            continue
        now = facts(p)
        if now["sha256"] != rec.get("sha256"):
            bad.append(f"{rel} is not the file the lock records (its bytes have changed). "
                       + ("It is kept exactly as lodged: put the original back." if rel in kept else
                          "If the change is meant, run --write. A deposited work needs a new version first."))
        elif any(now.get(k) != rec.get(k) for k in ("md5", "pages", "by", "dated", "machine_fonts")):
            bad.append(f"{rel}: the lock's notes on this file (md5, sheets, browser or date) are out of date. Run --write.")
    for rel in site.tracked_pdfs():
        if rel not in listed:
            bad.append(f"{rel} is a PDF in the repository that the lock does not list. Add it to versions.json for its work, "
                       "or run --write to list it under 'other'.")

    # 3. states, and deposited files against the Zenodo record the lock names
    for key, w in works.items():
        name, z, state = w.get("name", key), w.get("zenodo"), w.get("state")
        if state not in ("deposited", "ahead"):
            bad.append(f"{name}: the lock gives no state ('deposited' or 'ahead').")
            continue
        if state == "deposited":
            if not z or vnum(z.get("version")) != vnum(w.get("version")):
                bad.append(f"{name} is marked deposited at {w.get('version')}, but the lock says Zenodo holds "
                           f"{vnum((z or {}).get('version')) or 'nothing'}.")
                continue
            theirs = set((z.get("files") or {}).values()) - {""}
            if w.get("files") and not theirs:
                bad.append(f"{name} is marked deposited and the lock does not list the files in Zenodo record {z.get('record')}.")
            for rel, rec in w.get("files", {}).items():
                if theirs and rec.get("md5") not in theirs:
                    bad.append(f"{rel} is not one of the files in Zenodo record {z.get('record')} for {name} {w.get('version')}. "
                               "A deposited version's files do not change: put the deposited file back, or give the work a new version.")
        else:
            if z and vkey(z.get("version")) >= vkey(w.get("version")):
                bad.append(f"{name} is marked ahead of Zenodo at {w.get('version')}, but the lock says Zenodo holds {vnum(z.get('version'))}.")
            # 7. an 'ahead' PDF that a builder here makes is the pinned browser's build, dated its version's day
            it = site.items.get(key)
            day = site.version_day(it) if it else None
            for rel, rec in w.get("files", {}).items():
                if not site.built_here(rel) or "by" not in rec:
                    continue
                if rec["by"] != site.pin.get("producer"):
                    bad.append(f"{rel} was built by {rec['by']}, not the pinned browser ({site.pin.get('producer')}). "
                               "A version that is not on Zenodo yet carries GitHub's build (WORKFLOW.md).")
                elif not day:
                    bad.append(f"{name}: the page gives no date for version {w.get('version')}, so {rel} cannot be dated.")
                elif rec.get("dated") != day:
                    bad.append(f"{rel} is dated {rec.get('dated')} inside the file. Version {w.get('version')} is dated {day} on its page.")
                stray = sorted(set(rec.get("machine_fonts", [])) - set(site.pin.get("build_fonts", [])))
                if stray:
                    bad.append(f"{rel} uses a font from the machine that built it ({', '.join(stray)}). "
                               "A build may use the site's own fonts and the ones in scripts/pdf-fonts, and no others.")

    # rulings must be whole
    for r in lock.get("rulings", []):
        if not all(r.get(k) for k in ("work", "version", "from", "to", "on", "by", "note")):
            bad.append(f"A ruling in the lock is missing a part (work, version, from, to, on, by, note): {json.dumps(r)[:120]}")

    # 4 and 5. against the lock on main
    changed_claims = []
    if base is None:
        notes.append("There is no lock on main yet, so there was nothing to compare this one with.")
        changed_claims = [k for k, w in works.items() if w.get("zenodo")]
    else:
        bw_all = base.get("works", {})
        for key, bw in bw_all.items():
            name = bw.get("name", key)
            w = works.get(key)
            if not w:
                bad.append(f"{name} is in the lock on main and is gone from this one. A published work is not removed from the lock.")
                continue
            if vkey(w.get("version")) < vkey(bw.get("version")):
                bad.append(f"{name}: the version went down, from {bw.get('version')} to {w.get('version')}.")
            bz, z = bw.get("zenodo") or {}, w.get("zenodo") or {}
            if vkey(z.get("version")) < vkey(bz.get("version")):
                bad.append(f"{name}: the lock on main says Zenodo holds {vnum(bz.get('version'))}. This one says "
                           f"{vnum(z.get('version')) or 'nothing'}. What Zenodo holds does not go backwards.")
            elif bz and vnum(z.get("version")) == vnum(bz.get("version")) and (z.get("record") != bz.get("record")
                                                                               or (bz.get("files") and z.get("files") != bz.get("files"))):
                bad.append(f"{name}: the Zenodo record for {vnum(bz.get('version'))} has changed in the lock "
                           f"(record {bz.get('record')} on main). A published record does not change.")
            if z != bz:
                changed_claims.append(key)
            if bw.get("state") == "deposited" and vnum(w.get("version")) == vnum(bw.get("version")):
                if w.get("state") != "deposited":
                    bad.append(f"{name} {bw.get('version')} is deposited on main and is marked '{w.get('state')}' here at the same version.")
                was = {rel: rec.get("sha256") for rel, rec in bw.get("files", {}).items()}
                now = {rel: rec.get("sha256") for rel, rec in w.get("files", {}).items()}
                for rel in sorted(set(was) | set(now)):
                    if was.get(rel) != now.get(rel):
                        bad.append(f"{rel}: {name} {bw.get('version')} is on Zenodo, and this file has "
                                   + ("been removed" if rel not in now else "been added" if rel not in was else "changed")
                                   + " at the same version. Give the work a new version number.")
                if w.get("words") != bw.get("words"):
                    ruled = [r for r in lock.get("rulings", []) if r.get("work") == key and vnum(r.get("version")) == vnum(w.get("version"))
                             and r.get("from") == bw.get("words") and r.get("to") == w.get("words")]
                    if ruled:
                        notes.append(f"{name}: the words on its pages changed at version {w.get('version')} under a ruling by "
                                     f"{ruled[-1]['by']} on {ruled[-1]['on']}: {ruled[-1]['note']}")
                    else:
                        bad.append(f"{name} {bw.get('version')} is on Zenodo, and the words on its pages have changed at the same version. "
                                   "Give the work a new version number. If the change is presentation only and Jay has ruled so, "
                                   "record it: --rule " + key + ' --note "why"')
        for group, word in (("kept", "kept exactly as lodged"),):
            for rel, rec in base.get(group, {}).items():
                if rel not in lock.get(group, {}):
                    bad.append(f"{rel} is {word} in the lock on main and is gone from this one.")
                elif lock[group][rel].get("sha256") != rec.get("sha256"):
                    bad.append(f"{rel} is {word}, and its checksum in the lock has changed.")
        base_rulings = base.get("rulings", [])
        if lock.get("rulings", [])[:len(base_rulings)] != base_rulings:
            bad.append("A ruling that is in the lock on main has been changed or removed. Rulings are only added.")

    # the words recorded are the words on the pages now
    for key, w in works.items():
        it = site.items.get(key)
        if it and w.get("words") != site.words(it):
            bad.append(f"{w.get('name', key)}: the words on its pages are not the words the lock records. "
                       + ("It is on Zenodo at this version, so give it a new version number (or record a ruling with --rule)."
                          if w.get("state") == "deposited" else "Run --write."))

    # 6. what the lock says Zenodo holds, against Zenodo
    ask = sorted(set(works) if args.online else set(changed_claims))
    ask = [k for k in ask if k in site.items and site.items[k].get("doi")]
    if ask and args.offline:
        if changed_claims:
            bad.append("What the lock says Zenodo holds has changed for " + ", ".join(works[k].get("name", k) for k in ask)
                       + ", and --offline was given, so Zenodo was not asked. That is not a pass.")
    else:
        for key in ask:
            w, it = works[key], site.items[key]
            versions, err = args.zenodo(it["doi"])
            if versions is None:
                bad.append(f"{w.get('name', key)}: Zenodo could not be read ({err}), so what the lock says it holds is not confirmed. "
                           "Run the check again.")
                continue
            z, newest = w.get("zenodo") or {}, versions[-1]
            match = [v for v in versions if v["record"] == z.get("record")]
            if not match:
                bad.append(f"{w.get('name', key)}: the lock names Zenodo record {z.get('record')}, and Zenodo has no such version of this work.")
                continue
            v = match[0]
            if vnum(v["version"]) != vnum(z.get("version")):
                bad.append(f"{w.get('name', key)}: Zenodo record {v['record']} is version {vnum(v['version'])}, not {vnum(z.get('version'))} as the lock says.")
            if "files" in z and z["files"] != v["files"]:
                bad.append(f"{w.get('name', key)}: the files the lock lists for Zenodo record {v['record']} are not the files Zenodo lists.")
            if w.get("state") == "deposited":
                theirs = set(v["files"].values())
                for rel, rec in w.get("files", {}).items():
                    if rec.get("md5") not in theirs:
                        bad.append(f"{rel} is not in Zenodo record {v['record']} (Zenodo's own list of checksums).")
            if newest["record"] != v["record"]:
                bad.append(f"{w.get('name', key)}: Zenodo's newest version is {vnum(newest['version'])} (record {newest['record']}). "
                           f"The lock still names {vnum(v['version'])}. Run --deposited.")
            else:
                notes.append(f"{w.get('name', key)}: Zenodo agrees (record {v['record']}, version {vnum(v['version'])}, {len(v['files'])} files).")

    # 8. a fresh build
    if args.built:
        built = Path(args.built)
        for key, w in works.items():
            for rel, rec in w.get("files", {}).items():
                if not site.built_here(rel):
                    continue
                fresh, here = built / rel, site.root / rel
                if not fresh.is_file():
                    bad.append(f"{rel}: the fresh build did not make this file.")
                    continue
                if not here.is_file():
                    continue
                same = fresh.read_bytes() == here.read_bytes()
                if w.get("state") == "ahead":
                    if not same:
                        a, b = pdf_words(fresh), pdf_words(here)
                        bad.append(f"{rel} is not the file a fresh build gives"
                                   + (" (the words are the same, so the difference is in how it is set out or in what built it)"
                                      if a.same(b) else " (the words differ too)")
                                   + ". Take the PDFs from GitHub's build and run --write.")
                else:
                    a, b = pdf_words(fresh), pdf_words(here)
                    if not a.ok or not b.ok:
                        bad.append(f"{rel}: could not read the words in the PDFs (needs pdftotext, from poppler-utils).")
                    elif not a.same(b):
                        gone, new = list((b.count - a.count).elements())[:6], list((a.count - b.count).elements())[:6]
                        bad.append(f"{rel} is on Zenodo, and the page no longer prints its words. In the deposited PDF only: "
                                   f"{' '.join(gone) or 'nothing'}. In a fresh build only: {' '.join(new) or 'nothing'}. "
                                   "Give the work a new version number.")
                    elif not same:
                        notes.append(f"{rel}: same words as a fresh build, set out differently (it stays as deposited).")
        n = sum(1 for w in works.values() for rel in w.get("files", {}) if site.built_here(rel))
        notes.append(f"A fresh build was compared with {n} PDFs.")

    for o in lock.get("open", []):
        notes.append("Open: " + o)
    return bad, notes


# ---------------------------------------------------------------- writing

def entry(site, key, it, old, zen=None):
    """A work's entry as the site stands now. zen: what Zenodo holds (newest version), if it was read."""
    z = zen or (old or {}).get("zenodo")
    files = {rel: facts(site.root / rel) for rel in site.files(it) if (site.root / rel).is_file()}
    deposited = bool(z) and vnum(z.get("version")) == vnum(it["version"])
    if deposited and z.get("files"):   # only if every file here is one of the files in that record
        theirs = set(z["files"].values())
        deposited = all(f["md5"] in theirs for f in files.values())
    w = {"name": it["name"], "version": it["version"], "state": "deposited" if deposited else "ahead"}
    if z:
        w["zenodo"] = {k: z[k] for k in ("version", "record", "published", "files") if k in z}
        w["zenodo"]["version"] = vnum(w["zenodo"]["version"])
    w["words"] = site.words(it)
    w["files"] = files
    return w


def write(site, lock, base, args):
    refused = []
    ledger = None
    if args.ledger:
        ledger = load(args.ledger).get("deposits", {})
    new = {"about": ABOUT, "works": {}, "kept": lock.get("kept", {}), "other": {}, "rulings": lock.get("rulings", []),
           "open": lock.get("open", [])}
    for key, it in site.items.items():
        old = lock.get("works", {}).get(key)
        zen = None
        if args.deposited and it.get("doi"):
            versions, err = args.zenodo(it["doi"])
            if versions is None:
                refused.append(f"{it['name']}: Zenodo could not be read ({err}). Nothing was changed for it.")
                new["works"][key] = old or entry(site, key, it, old)
                continue
            zen = versions[-1]
        elif ledger and ledger.get(key):
            zen = ledger[key][-1]
        w = entry(site, key, it, old, zen)
        frozen = (base or {}).get("works", {}).get(key) or (old if old and old.get("state") == "deposited" else None)
        if frozen and frozen.get("state") == "deposited" and vnum(frozen.get("version")) == vnum(it["version"]):
            was = {rel: rec.get("sha256") for rel, rec in frozen.get("files", {}).items()}
            now = {rel: rec.get("sha256") for rel, rec in w["files"].items()}
            if was != now:
                refused.append(f"{it['name']} {it['version']} is on Zenodo and its files here have changed. Give it a new version "
                               "number in versions.json first. Nothing was changed for it.")
                new["works"][key] = old or frozen
                continue
            if frozen.get("words") != w["words"] and not any(
                    r.get("work") == key and r.get("from") == frozen.get("words") and r.get("to") == w["words"] for r in new["rulings"]):
                refused.append(f"{it['name']} {it['version']} is on Zenodo and the words on its pages have changed. Give it a new "
                               f"version number, or record Jay's ruling: --rule {key} --note \"why\". Nothing was changed for it.")
                new["works"][key] = old or frozen
                continue
        new["works"][key] = w
    listed = {rel for w in new["works"].values() for rel in w["files"]} | set(new["kept"])
    for rel in site.tracked_pdfs():
        if rel not in listed:
            new["other"][rel] = facts(site.root / rel)
    return new, refused


def rule(site, lock, base, args):
    key = args.rule
    it = site.items.get(key)
    if not it:
        sys.exit(f"'{key}' is not a work on this site. Works here: {', '.join(site.items)}")
    if not args.note:
        sys.exit("A ruling needs --note: what changed and why it needs no new version.")
    old = ((base or {}).get("works", {}).get(key) or lock.get("works", {}).get(key) or {})
    now = site.words(it)
    if old.get("words") == now:
        sys.exit(f"The words on {it['name']}'s pages are the words on record. There is nothing to rule on.")
    lock.setdefault("rulings", []).append({"work": key, "version": it["version"], "from": old.get("words"), "to": now,
                                           "on": datetime.date.today().isoformat(), "by": args.by, "note": args.note})
    lock["works"][key]["words"] = now
    return lock


def base_lock(site, args):
    """The lock to compare with: a file, a git ref, or the copy on origin/main (HEAD^ when HEAD is main)."""
    if args.base and Path(args.base).is_file():
        return load(args.base)
    refs = [args.base] if args.base else ["origin/main", "main"]
    for ref in refs:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=site.root, capture_output=True, text=True).stdout.strip()
        at = subprocess.run(["git", "rev-parse", "--verify", "-q", ref + "^{commit}"], cwd=site.root, capture_output=True, text=True)
        if at.returncode:
            continue
        if at.stdout.strip() == head and not args.base:   # on main itself: compare with the commit before
            ref = "HEAD^"
        r = subprocess.run(["git", "show", f"{ref}:publication-lock.json"], cwd=site.root, capture_output=True, text=True)
        if r.returncode == 0:
            try:
                return json.loads(r.stdout)
            except json.JSONDecodeError:
                sys.exit(f"The lock on {ref} cannot be read, so this one cannot be compared with it. That is a failure, not a pass.")
        return None
    if args.base:
        sys.exit(f"--base {args.base} is not a file or a commit, so there is nothing to compare with.")
    return None


def main(argv=None, zenodo=zenodo_versions):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--base")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--built")
    ap.add_argument("--take")
    ap.add_argument("--pin")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--deposited", action="store_true")
    ap.add_argument("--ledger")
    ap.add_argument("--rule")
    ap.add_argument("--note")
    ap.add_argument("--by", default="Jay")
    args = ap.parse_args(argv)
    args.zenodo = zenodo
    site = Site(args.root, args.pin)
    path = site.root / "publication-lock.json"
    try:
        lock = load(path) if path.is_file() else {}
    except (json.JSONDecodeError, OSError) as e:
        print(f"publication-lock.json cannot be read ({e}), so nothing it protects is checked. That is a failure, not a pass.")
        return 1
    base = base_lock(site, args)

    if args.take:
        taken, left = 0, 0
        for key, it in site.items.items():
            z = (lock.get("works", {}).get(key) or {}).get("zenodo") or {}
            for rel in site.files(it):
                fresh = Path(args.take) / rel
                if not site.built_here(rel) or not fresh.is_file():
                    continue
                if vnum(z.get("version")) == vnum(it["version"]):
                    left += 1          # this version is on Zenodo: the file stays as deposited
                elif fresh.read_bytes() != (site.root / rel).read_bytes():
                    shutil.copyfile(fresh, site.root / rel)
                    taken += 1
        print(f"Took {taken} PDFs from {args.take}. Left {left} alone: their versions are on Zenodo.")
    if args.write or args.deposited or args.rule or args.take:
        if args.rule:
            new, refused = rule(site, lock, base, args), []
        else:
            new, refused = write(site, lock, base, args)
        path.write_text(json.dumps(new, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        for r in refused:
            print("Refused: " + r)
        print(f"Wrote publication-lock.json: {len(new['works'])} works, "
              f"{sum(len(w['files']) for w in new['works'].values()) + len(new['kept']) + len(new['other'])} files.")
        return 1 if refused else 0

    if not lock:
        print("There is no publication-lock.json, so no published file is protected. Run --write.")
        return 1
    bad, notes = check(site, lock, base, args, print)
    for n in notes:
        print(n)
    works = lock.get("works", {})
    if bad:
        print(f"\n{len(bad)} problem(s) with the publication lock:")
        for b in bad:
            print(" - " + b)
        return 1
    held = sum(1 for w in works.values() if w.get("state") == "deposited")
    files = sum(len(w.get("files", {})) for w in works.values()) + len(lock.get("kept", {})) + len(lock.get("other", {}))
    print(f"Publication lock passed: {len(works)} works ({held} as deposited on Zenodo, {len(works) - held} ahead of it), "
          f"{files} published files, every one the file on record.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
