#!/usr/bin/env python3
"""Break a made-up site on purpose, in every way the publication lock is meant to stop.

Each case builds a small site in a temporary folder (two works, real PDFs, a lock, and the lock as it
stands on main), makes one change, and runs scripts/publication-lock.py on it. A case passes when
the check fails for the reason named, or passes where it should. Zenodo is played by a made-up
record, so nothing here uses the network.

The cases that matter most change a published file and the lock together. That is the mistake a
check cannot catch if it only compares a file with its own lock.

Usage: python3 scripts/test-publication-lock.py        (the PDF cases need pdftotext, from poppler-utils)
The same file on glasscase.org, lightkey.org and jayspudvilas.com. Added 31 December 2026.
"""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("pl", HERE / "publication-lock.py")
pl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pl)

PIN = "Skia/PDF m153"


def pdf(words, by=PIN, day="20261231", font=None):
    """A small real PDF that says the given words, as the pinned browser would sign and date it."""
    stream = f"BT /F1 12 Tf 72 720 Td ({words}) Tj ET".encode()
    objs = [b"<</Type /Catalog /Pages 2 0 R>>", b"<</Type /Pages /Kids [3 0 R] /Count 1>>",
            b"<</Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources <</Font <</F1 5 0 R>>>>>>",
            b"<</Length %d>>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<</Type /Font /Subtype /Type1 /BaseFont /" + (font or "Helvetica").encode() + b">>",
            f"<</Creator (Chromium)\n/Producer ({by})\n/CreationDate (D:{day}000000+11'00')\n/ModDate (D:{day}000000+11'00')>>".encode()]
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % a for a in at)
    return out + b"trailer\n<</Size %d /Root 1 0 R /Info 6 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)


PAGE = """<!doctype html><html><body><nav>Menu</nav><main><h1>{name}</h1><p>{words}</p>
<p class="lk-checked">Checked 24 December 2026 <span class="law-watch"><a class="law-watch__s law-watch--ok">No change to the legislation it relies on</a></span></p>
<dl><dt>What changed</dt><dd data-version-history><h3>{label} {version}, 31 December 2026</h3></dd></dl></main></body></html>"""


def make(root):
    """A site with one deposited work (guide) and one work ahead of Zenodo (sheet). Returns its lock."""
    reg = {"items": {
        "guide": {"name": "The Guide", "version": "1.0", "doi": "10.5281/zenodo.100", "home": "lightkey:guide/index.html",
                  "pdfs": ["lightkey:position/guide.pdf"]},
        "sheet": {"name": "The Sheet", "version": "0.2", "doi": "10.5281/zenodo.200", "home": "lightkey:sheet/index.html",
                  "pdfs": ["lightkey:print/sheet/*.pdf"]},
        "elsewhere": {"name": "On another site", "version": "3.0", "home": "glasscase:tool.html"}}}
    (root / "scripts").mkdir(parents=True)
    (root / "CNAME").write_text("lightkey.org\n")
    (root / "versions.json").write_text(json.dumps(reg))
    (root / "scripts" / "pdf-build.json").write_text(json.dumps({"producer": PIN, "builds": ["print/", "position/"], "build_fonts": ["Helvetica"]}))
    for key, label, words in (("guide", "Version", "Apply within 28 days."), ("sheet", "Alpha", "Ask for more time.")):
        (root / key).mkdir()
        it = reg["items"][key]
        (root / key / "index.html").write_text(PAGE.format(name=it["name"], words=words, label=label, version=it["version"]))
    (root / "position").mkdir()
    (root / "print" / "sheet").mkdir(parents=True)
    (root / "position" / "guide.pdf").write_bytes(pdf("Apply within 28 days.", by="Skia/PDF m158", day="20261206"))
    (root / "print" / "sheet" / "vic.pdf").write_bytes(pdf("Ask for more time."))
    (root / "lodged.pdf").write_bytes(pdf("As lodged.", by="Word", day="20250901"))
    (root / "cv.pdf").write_bytes(pdf("A CV.", by="Word", day="20261201"))
    site = pl.Site(root)
    md5 = hashlib.md5((root / "position" / "guide.pdf").read_bytes()).hexdigest()
    lock = {"about": pl.ABOUT, "works": {}, "kept": {}, "other": {}, "rulings": [], "open": []}
    lock["works"]["guide"] = pl.entry(site, "guide", site.items["guide"], None,
                                      {"version": "1.0", "record": "101", "published": "2026-12-06", "files": {"Guide_v1.0.pdf": md5}})
    lock["works"]["sheet"] = pl.entry(site, "sheet", site.items["sheet"], None,
                                      {"version": "0.1", "record": "201", "published": "2026-12-01", "files": {"vic.pdf": "0" * 32}})
    lock["kept"]["lodged.pdf"] = dict(pl.facts(root / "lodged.pdf"), why="A submission, kept as lodged.")
    lock["other"]["cv.pdf"] = pl.facts(root / "cv.pdf")
    return lock


def zenodo_for(lock):
    """Zenodo as the made-up lock describes it, so an honest lock is confirmed."""
    def answer(doi):
        key = {"100": "guide", "200": "sheet"}[doi.rsplit(".", 1)[1]]
        z = lock["works"][key]["zenodo"]
        files = z.get("files") or {"vic.pdf": "0" * 32}
        return [{"record": z["record"], "version": z["version"], "published": z["published"], "files": files}], None
    return answer


def run(root, lock, base, extra=(), zenodo=None):
    (root / "publication-lock.json").write_text(json.dumps(lock))
    (root / "base-lock.json").write_text(json.dumps(base))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = pl.main(["--root", str(root), "--base", str(root / "base-lock.json"), *extra], zenodo=zenodo or zenodo_for(base))
    return code, out.getvalue()


def set_version(root, key, version):
    reg = json.loads((root / "versions.json").read_text())
    old = reg["items"][key]["version"]
    reg["items"][key]["version"] = version
    (root / "versions.json").write_text(json.dumps(reg))
    page = root / key / "index.html"
    page.write_text(page.read_text().replace(f" {old}, ", f" {version}, "))


def relock(root, lock, key):
    """What an editor does after changing a work: record the site as it now stands."""
    site = pl.Site(root)
    new = copy.deepcopy(lock)
    new["works"][key] = pl.entry(site, key, site.items[key], lock["works"][key])
    return new


CASES = []


def case(name, want):
    def deco(fn):
        CASES.append((name, want, fn))
        return fn
    return deco


# want: None for "must pass", or words the failure must contain

@case("an untouched site passes", None)
def _(root, lock, base):
    return run(root, lock, base, ["--offline"])


@case("a deposited PDF is changed and the lock is left alone", "is not the file the lock records")
def _(root, lock, base):
    (root / "position" / "guide.pdf").write_bytes(pdf("Apply within 14 days.", by="Skia/PDF m158", day="20261206"))
    return run(root, lock, base, ["--offline"])


@case("a deposited PDF and the lock are changed together, at the same version", "this file has changed at the same version")
def _(root, lock, base):
    (root / "position" / "guide.pdf").write_bytes(pdf("Apply within 14 days.", by="Skia/PDF m158", day="20261206"))
    return run(root, relock(root, lock, "guide"), base, ["--offline"])


@case("the same, and the lock's list of Zenodo's files is changed to match as well", "A published record does not change")
def _(root, lock, base):
    (root / "position" / "guide.pdf").write_bytes(pdf("Apply within 14 days.", by="Skia/PDF m158", day="20261206"))
    new = relock(root, lock, "guide")
    new["works"]["guide"]["state"] = "deposited"
    new["works"]["guide"]["zenodo"] = dict(lock["works"]["guide"]["zenodo"], files={"Guide_v1.0.pdf": new["works"]["guide"]["files"]["position/guide.pdf"]["md5"]})
    return run(root, new, base, ["--offline"])


@case("the same again, with the network: Zenodo's own list does not agree", "are not the files Zenodo lists")
def _(root, lock, base):
    (root / "position" / "guide.pdf").write_bytes(pdf("Apply within 14 days.", by="Skia/PDF m158", day="20261206"))
    new = relock(root, lock, "guide")
    new["works"]["guide"]["state"] = "deposited"
    new["works"]["guide"]["zenodo"] = dict(lock["works"]["guide"]["zenodo"], files={"Guide_v1.0.pdf": new["works"]["guide"]["files"]["position/guide.pdf"]["md5"]})
    return run(root, new, base)


@case("a deposited PDF changes with a new version number: allowed, and it is now ahead of Zenodo", None)
def _(root, lock, base):
    set_version(root, "guide", "1.1")
    (root / "position" / "guide.pdf").write_bytes(pdf("Apply within 14 days."))
    new = relock(root, lock, "guide")
    assert new["works"]["guide"]["state"] == "ahead"
    return run(root, new, base, ["--offline"])


@case("a version number goes down", "the version went down")
def _(root, lock, base):
    set_version(root, "sheet", "0.1.9")
    return run(root, relock(root, lock, "sheet"), base, ["--offline"])


@case("a work is marked deposited when Zenodo holds an older version", "is marked deposited at 0.2, but the lock says Zenodo holds 0.1")
def _(root, lock, base):
    new = copy.deepcopy(lock)
    new["works"]["sheet"]["state"] = "deposited"
    return run(root, new, base, ["--offline"])


@case("a deposit is claimed in the lock and nobody asked Zenodo", "Zenodo was not asked")
def _(root, lock, base):
    new = copy.deepcopy(lock)
    md5 = new["works"]["sheet"]["files"]["print/sheet/vic.pdf"]["md5"]
    new["works"]["sheet"].update(state="deposited", zenodo={"version": "0.2", "record": "202", "published": "2026-12-31", "files": {"vic.pdf": md5}})
    return run(root, new, base, ["--offline"])


@case("a deposit is claimed and Zenodo has no such record", "Zenodo has no such version of this work")
def _(root, lock, base):
    new = copy.deepcopy(lock)
    md5 = new["works"]["sheet"]["files"]["print/sheet/vic.pdf"]["md5"]
    new["works"]["sheet"].update(state="deposited", zenodo={"version": "0.2", "record": "202", "published": "2026-12-31", "files": {"vic.pdf": md5}})
    return run(root, new, base)


@case("a deposit is claimed and Zenodo cannot be reached", "Zenodo could not be read")
def _(root, lock, base):
    new = copy.deepcopy(lock)
    md5 = new["works"]["sheet"]["files"]["print/sheet/vic.pdf"]["md5"]
    new["works"]["sheet"].update(state="deposited", zenodo={"version": "0.2", "record": "202", "published": "2026-12-31", "files": {"vic.pdf": md5}})
    return run(root, new, base, zenodo=lambda doi: (None, "TimeoutError"))


@case("a deposit is claimed and Zenodo holds exactly those files: allowed", None)
def _(root, lock, base):
    new = copy.deepcopy(lock)
    md5 = new["works"]["sheet"]["files"]["print/sheet/vic.pdf"]["md5"]
    new["works"]["sheet"].update(state="deposited", zenodo={"version": "0.2", "record": "202", "published": "2026-12-31", "files": {"vic.pdf": md5}})
    return run(root, new, base, zenodo=zenodo_for(new))


@case("Zenodo has a newer version than the lock names", "Zenodo's newest version is 1.1")
def _(root, lock, base):
    def newer(doi):
        got, _ = zenodo_for(lock)(doi)
        return got + [{"record": "999", "version": "1.1", "published": "2027-01-05", "files": {}}], None
    return run(root, lock, base, ["--online"], zenodo=newer)


@case("the record number for a version already on Zenodo is changed", "A published record does not change")
def _(root, lock, base):
    new = copy.deepcopy(lock)
    new["works"]["guide"]["zenodo"]["record"] = "555"
    return run(root, new, base, ["--offline"])


@case("what Zenodo is said to hold goes backwards", "does not go backwards")
def _(root, lock, base):
    new = copy.deepcopy(lock)
    new["works"]["sheet"]["zenodo"]["version"] = "0.0.9"
    return run(root, new, base, ["--offline"])


@case("the words on a deposited work's page change, and the lock is left alone", "the words on its pages are not the words the lock records")
def _(root, lock, base):
    page = root / "guide" / "index.html"
    page.write_text(page.read_text().replace("28 days", "14 days"))
    return run(root, lock, base, ["--offline"])


@case("the words on a deposited work's page and the lock are changed together", "the words on its pages have changed at the same version")
def _(root, lock, base):
    page = root / "guide" / "index.html"
    page.write_text(page.read_text().replace("28 days", "14 days"))
    new = copy.deepcopy(lock)
    new["works"]["guide"]["words"] = pl.Site(root).words(pl.Site(root).items["guide"])
    return run(root, new, base, ["--offline"])


@case("the same, with a ruling that names the words before and after: allowed", None)
def _(root, lock, base):
    page = root / "guide" / "index.html"
    page.write_text(page.read_text().replace("<p>Apply", "<p class='lead'>Apply").replace("28 days.", "28 days. "))
    page.write_text(page.read_text().replace("<h1>The Guide</h1>", "<h1>The Guide</h1><p>Tool</p>"))
    new = copy.deepcopy(lock)
    now = pl.Site(root).words(pl.Site(root).items["guide"])
    new["rulings"].append({"work": "guide", "version": "1.0", "from": lock["works"]["guide"]["words"], "to": now,
                           "on": "2026-12-31", "by": "Jay", "note": "A label was added above the heading."})
    new["works"]["guide"]["words"] = now
    return run(root, new, base, ["--offline"])


@case("a ruling written for other words is used to cover a new change", "the words on its pages have changed at the same version")
def _(root, lock, base):
    page = root / "guide" / "index.html"
    page.write_text(page.read_text().replace("28 days", "14 days"))
    new = copy.deepcopy(lock)
    new["rulings"].append({"work": "guide", "version": "1.0", "from": lock["works"]["guide"]["words"], "to": "f" * 64,
                           "on": "2026-12-31", "by": "Jay", "note": "Something else."})
    new["works"]["guide"]["words"] = pl.Site(root).words(pl.Site(root).items["guide"])
    return run(root, new, base, ["--offline"])


@case("a ruling already on main is edited", "Rulings are only added")
def _(root, lock, base):
    old = {"work": "guide", "version": "0.9", "from": "a" * 64, "to": "b" * 64, "on": "2026-11-01", "by": "Jay", "note": "Earlier."}
    base = dict(base, rulings=[old])
    return run(root, dict(lock, rulings=[dict(old, note="Rewritten.")]), base, ["--offline"])


@case("a menu changes on a deposited work's page: not the work's words, so allowed", None)
def _(root, lock, base):
    page = root / "guide" / "index.html"
    page.write_text(page.read_text().replace("<nav>Menu</nav>", "<nav>Menu, with a new link</nav>"))
    return run(root, lock, base, ["--offline"])


@case("the law watch changes its light on a deposited work's page: a status, not the work's words, so allowed", None)
def _(root, lock, base):
    page = root / "guide" / "index.html"
    page.write_text(page.read_text().replace('law-watch--ok">No change to the legislation it relies on',
                                             'law-watch--changed">The legislation it relies on has changed. We are checking this page'))
    assert "has changed. We are checking" in page.read_text()
    return run(root, lock, base, ["--offline"])


@case("the date a deposited work was last checked is changed: that is the work's own line, so it needs a version", "the words on its pages are not the words the lock records")
def _(root, lock, base):
    page = root / "guide" / "index.html"
    page.write_text(page.read_text().replace("Checked 24 December 2026", "Checked 31 December 2026"))
    return run(root, lock, base, ["--offline"])


@case("a file kept as lodged is changed, and its checksum in the lock with it", "kept exactly as lodged, and its checksum in the lock has changed")
def _(root, lock, base):
    (root / "lodged.pdf").write_bytes(pdf("As lodged, then tidied.", by="Word", day="20250901"))
    new = copy.deepcopy(lock)
    new["kept"]["lodged.pdf"] = dict(pl.facts(root / "lodged.pdf"), why="A submission, kept as lodged.")
    return run(root, new, base, ["--offline"])


@case("a file kept as lodged is dropped from the lock", "kept exactly as lodged in the lock on main and is gone")
def _(root, lock, base):
    new = copy.deepcopy(lock)
    new["other"]["lodged.pdf"] = {k: v for k, v in new["kept"].pop("lodged.pdf").items() if k != "why"}
    return run(root, new, base, ["--offline"])


@case("a PDF is added to the repository and nothing lists it", "is a PDF in the repository that the lock does not list")
def _(root, lock, base):
    (root / "stray.pdf").write_bytes(pdf("Stray."))
    return run(root, lock, base, ["--offline"])


@case("a published sheet is added for a work and the lock does not list it", "is published for The Sheet and is not in the lock")
def _(root, lock, base):
    (root / "print" / "sheet" / "nsw.pdf").write_bytes(pdf("Ask for more time, in NSW."))
    return run(root, lock, base, ["--offline"])


@case("a published file is deleted", "is in the lock and is not in the repository")
def _(root, lock, base):
    (root / "print" / "sheet" / "vic.pdf").unlink()
    return run(root, lock, base, ["--offline"])


@case("a work is taken out of the lock", "is gone from this one")
def _(root, lock, base):
    new = copy.deepcopy(lock)
    del new["works"]["sheet"]
    reg = json.loads((root / "versions.json").read_text())
    del reg["items"]["sheet"]
    (root / "versions.json").write_text(json.dumps(reg))
    (root / "other-sheet.txt").write_text("")
    new["other"]["print/sheet/vic.pdf"] = pl.facts(root / "print" / "sheet" / "vic.pdf")
    return run(root, new, base, ["--offline"])


@case("versions.json moves on and the lock does not", "versions.json says 0.3, the lock says 0.2")
def _(root, lock, base):
    set_version(root, "sheet", "0.3")
    return run(root, lock, base, ["--offline"])


@case("a PDF that is not on Zenodo yet was built by another browser", "not the pinned browser")
def _(root, lock, base):
    (root / "print" / "sheet" / "vic.pdf").write_bytes(pdf("Ask for more time.", by="Skia/PDF m159"))
    return run(root, relock(root, lock, "sheet"), base, ["--offline"])


@case("a PDF that is not on Zenodo yet carries the wrong day", "is dated 2026-12-30 inside the file")
def _(root, lock, base):
    (root / "print" / "sheet" / "vic.pdf").write_bytes(pdf("Ask for more time.", day="20261230"))
    return run(root, relock(root, lock, "sheet"), base, ["--offline"])


@case("a PDF that is not on Zenodo yet uses a font from the machine that built it", "uses a font from the machine that built it")
def _(root, lock, base):
    (root / "print" / "sheet" / "vic.pdf").write_bytes(pdf("Ask for more time.", font="AAAAAA+DejaVuSansMono"))
    return run(root, relock(root, lock, "sheet"), base, ["--offline"])


@case("the lock cannot be read", "cannot be read")
def _(root, lock, base):
    (root / "base-lock.json").write_text(json.dumps(base))
    (root / "publication-lock.json").write_text("{ not json")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = pl.main(["--root", str(root), "--base", str(root / "base-lock.json"), "--offline"])
    return code, out.getvalue()


@case("the lock is deleted", "no published file is protected")
def _(root, lock, base):
    (root / "base-lock.json").write_text(json.dumps(base))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = pl.main(["--root", str(root), "--base", str(root / "base-lock.json"), "--offline"])
    return code, out.getvalue()


@case("a deposited work's PDF is taken off its list in versions.json, to be changed as a loose file", "has been removed at the same version")
def _(root, lock, base):
    reg = json.loads((root / "versions.json").read_text())
    reg["items"]["guide"]["pdfs"] = []
    (root / "versions.json").write_text(json.dumps(reg))
    new = copy.deepcopy(lock)
    new["other"]["position/guide.pdf"] = new["works"]["guide"]["files"].pop("position/guide.pdf")
    return run(root, new, base, ["--offline"])


@case("a fresh build gives the same files", None)
def _(root, lock, base):
    shutil.copytree(root / "print", root.parent / "built" / "print")
    shutil.copytree(root / "position", root.parent / "built" / "position")
    return run(root, lock, base, ["--offline", "--built", str(root.parent / "built")])


@case("a fresh build of a PDF that is not on Zenodo yet differs by its date alone", "is not the file a fresh build gives")
def _(root, lock, base):
    shutil.copytree(root / "print", root.parent / "built" / "print")
    shutil.copytree(root / "position", root.parent / "built" / "position")
    (root.parent / "built" / "print" / "sheet" / "vic.pdf").write_bytes(pdf("Ask for more time.", day="20270101"))
    return run(root, lock, base, ["--offline", "--built", str(root.parent / "built")])


@case("a fresh build of a deposited PDF is set out differently with the same words: allowed, and said", "set out differently")
def _(root, lock, base):
    shutil.copytree(root / "print", root.parent / "built" / "print")
    (root.parent / "built" / "position").mkdir(parents=True, exist_ok=True)
    (root.parent / "built" / "position" / "guide.pdf").write_bytes(pdf("Apply   within 28 days."))
    code, out = run(root, lock, base, ["--offline", "--built", str(root.parent / "built")])
    return (1 if code == 0 else 0), out   # it must pass, and its note must say so


@case("a fresh build of a deposited PDF breaks a hyphenated word across two lines: the same words", "set out differently")
def _(root, lock, base):
    (root / "position" / "guide.pdf").write_bytes(pdf("Apply within 28 days if it was over-applied.", by="Skia/PDF m158", day="20261206"))
    page = root / "guide" / "index.html"
    page.write_text(page.read_text().replace("28 days.", "28 days if it was over-applied."))
    site = pl.Site(root)
    md5 = hashlib.md5((root / "position" / "guide.pdf").read_bytes()).hexdigest()
    lock["works"]["guide"] = pl.entry(site, "guide", site.items["guide"], None,
                                      {"version": "1.0", "record": "101", "published": "2026-12-06", "files": {"Guide_v1.0.pdf": md5}})
    shutil.copytree(root / "print", root.parent / "built" / "print")
    (root.parent / "built" / "position").mkdir(parents=True, exist_ok=True)
    (root.parent / "built" / "position" / "guide.pdf").write_bytes(pdf("Apply within 28 days if it was overapplied."))
    code, out = run(root, lock, copy.deepcopy(lock), ["--offline", "--built", str(root.parent / "built")])
    return (1 if code == 0 else 0), out   # it must pass, and its note must say so


@case("a fresh build of a deposited PDF prints different words", "the page no longer prints its words")
def _(root, lock, base):
    shutil.copytree(root / "print", root.parent / "built" / "print")
    (root.parent / "built" / "position").mkdir(parents=True, exist_ok=True)
    (root.parent / "built" / "position" / "guide.pdf").write_bytes(pdf("Apply within 14 days."))
    return run(root, lock, base, ["--offline", "--built", str(root.parent / "built")])


@case("the fresh build is missing a file", "the fresh build did not make this file")
def _(root, lock, base):
    shutil.copytree(root / "position", root.parent / "built" / "position")
    return run(root, lock, base, ["--offline", "--built", str(root.parent / "built")])


@case("--write refuses to record a changed file for a deposited work", "Refused: The Guide 1.0 is on Zenodo and its files here have changed")
def _(root, lock, base):
    (root / "publication-lock.json").write_text(json.dumps(lock))
    (root / "base-lock.json").write_text(json.dumps(base))
    (root / "position" / "guide.pdf").write_bytes(pdf("Apply within 14 days.", by="Skia/PDF m158", day="20261206"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = pl.main(["--root", str(root), "--base", str(root / "base-lock.json"), "--write"])
    after = json.loads((root / "publication-lock.json").read_text())
    assert after["works"]["guide"] == lock["works"]["guide"], "the deposited entry was changed"
    return code, out.getvalue()


@case("--take copies GitHub's build over a PDF that is not on Zenodo yet, and leaves a deposited one alone", None)
def _(root, lock, base):
    (root / "publication-lock.json").write_text(json.dumps(lock))
    (root / "base-lock.json").write_text(json.dumps(base))
    built = root.parent / "built"
    (built / "print" / "sheet").mkdir(parents=True)
    (built / "position").mkdir()
    (built / "print" / "sheet" / "vic.pdf").write_bytes(pdf("Ask for more time, please."))
    (built / "position" / "guide.pdf").write_bytes(pdf("Apply within 28 days.", day="20261231"))
    kept = (root / "position" / "guide.pdf").read_bytes()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = pl.main(["--root", str(root), "--base", str(root / "base-lock.json"), "--take", str(built)])
    assert (root / "position" / "guide.pdf").read_bytes() == kept, "a deposited PDF was overwritten"
    assert (root / "print" / "sheet" / "vic.pdf").read_bytes() == (built / "print" / "sheet" / "vic.pdf").read_bytes(), "the new sheet was not taken"
    assert "Took 1 PDFs" in out.getvalue() and "Left 1 alone" in out.getvalue(), out.getvalue()
    return code, out.getvalue()


@case("the pinned browser is read from main, so a pull request cannot repin its way to a pass", "not the pinned browser")
def _(root, lock, base):
    (root / "print" / "sheet" / "vic.pdf").write_bytes(pdf("Ask for more time.", by="Skia/PDF m159"))
    (root / "scripts" / "pdf-build.json").write_text(json.dumps({"producer": "Skia/PDF m159", "builds": ["print/", "position/"], "build_fonts": ["Helvetica"]}))
    main_pin = root.parent / "main-pin.json"
    main_pin.write_text(json.dumps({"producer": PIN, "builds": ["print/", "position/"], "build_fonts": ["Helvetica"]}))
    return run(root, relock(root, lock, "sheet"), base, ["--offline", "--pin", str(main_pin)])


def main():
    if not shutil.which("pdftotext"):
        sys.exit("pdftotext is not installed (poppler-utils), so the PDF cases cannot run. That is a failure, not a pass.")
    failed = 0
    for name, want, fn in CASES:
        tmp = Path(tempfile.mkdtemp(prefix="lock-test-"))
        try:
            root = tmp / "site"
            lock = make(root)
            code, out = fn(root, lock, copy.deepcopy(lock))
            ok = (code == 0) if want is None else (code != 0 and want in out)
        except Exception as e:   # a case that cannot run has not passed
            ok, out = False, f"{type(e).__name__}: {e}"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if not ok:
            failed += 1
            print(f"FAIL  {name}\n      wanted: {'a pass' if want is None else want}\n      got:    {out.strip()[-600:]}")
    print(f"{len(CASES) - failed} of {len(CASES)} cases behave as they should." + ("" if not failed else f" {failed} do not."))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
