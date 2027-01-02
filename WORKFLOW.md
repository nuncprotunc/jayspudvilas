# Workflow

## Commit + push after each change

Default rule for this repo: whenever a change is made, commit and push immediately (unless batching is explicitly requested, or push is blocked by authentication).

### Steps

1. `git status`
2. `git add <files>`
3. `git commit -m "<message>"`
4. `git push`

## Who is the author of a commit (24 December 2026)

Jay is the author of this project. Git keeps two names on every commit and they mean different things.

- **Author:** `Jayden Spudvilas-Powell <jay@glasscase.org>`, on every commit, including those an AI tool makes at Jay's direction.
- **Committer:** whoever pushed it. When Claude pushes, leave the workspace's own name and signature here, so GitHub can still verify the commit.
- **Last line of the message:** `Assisted-by: Claude (Anthropic)`, or the name of the tool that helped. Never `Co-Authored-By` for a tool and never a link to a session.

In a fresh copy, set it once: `git config author.name "Jayden Spudvilas-Powell"` and `git config author.email jay@glasscase.org`. `.claude/settings.json` sets the same names for Claude sessions that read it.

`scripts/check-authors.py` fails a pull request if a new commit breaks this rule. The daily and weekly jobs (Law watch, Link watch, Search watch) keep their own names.

Commits from before this rule keep the names they have. Do not rewrite the history: corrections entries and files on Zenodo point to exact commits, and pull request pages would still show the old names.

## A check must never pass by hiding its failure (22 December 2026)

**Standing rule (Jay, 22 December 2026).** From 10 to 22 December 2026 the job that sends the sitemap to Google showed a green tick 45 times on three sites. Google had refused every one. The job had been told to treat the refusal as a warning, and nobody went back to it.

- **A refusal is a failure.** A job goes red when the thing it exists to do did not happen. Never turn an error into a warning to clear a red tick: fix the cause, or leave it red.
- **Prove the result, not the setup.** Where the other side keeps a record, read it before and after: the record has to change because of what was just done. A recent time is not proof, because it could belong to an earlier run (GPT found this hole in the first version of the fix, 22 December 2026). `scripts/submit-sitemap.py` compares Google's record from just before the submission with the one after it, on Google's own clock. A file that exists, or a job that ran, is not proof.
- **An early finish needs its reason.** `scripts/check-jobs.py` fails on `exit 0`, `|| true`, `continue-on-error`, `set +e` and `::warning` in a workflow unless the line above says `# may pass:` and why. It runs on every pull request.
- **Test the refusals.** `scripts/test-submit-sitemap.py` tries every kind of answer Google can give. A new job that talks to an outside service gets the same.
- **A check that needs history gets history.** `scripts/check-dates.py` compares pages with their past versions, so it stops if the copy it is given has only the latest commit, or if a git command fails. An empty answer is never read as "nothing changed". Any job that runs it sets `fetch-depth: 0`.
- **A promise in a notice needs a test of what happens.** From 21 to 22 December 2026 the notices said the page-not-found page does not pass its address on. On GlassCase and jayspudvilas.com it did, because the instruction in the page was the ordinary one. `scripts/check-404.js` opens missing addresses in a real browser and reads the headers that go out, including after a click on Home. It runs on every pull request. After any change to `404.html` is live, run it on the live site too: `node scripts/check-404.js https://...`. The instruction comes first in the head, before anything loads. It cannot be sent as a response header for missing addresses only: the hosting sets headers by address, not by result.
- **Analytics gets as little as it can.** `js/consent-gate.js` gives Google each page's address with nothing after it, and only the name of the website a visitor came from. `scripts/check-analytics.js` loads the site with Google's real script, stops every transmission before it leaves and reads it. It covers analytics accepted, declined, not decided and accepted later; a missing address followed by Home, a footer link, another website, Back, Forward and Reload; and real pages opened with something private in the address. It fails if a made-up secret appears anywhere. Run it on the live site after any change to analytics or to `404.html`. Test with made-up secrets only.
- **Say what is known.** The sitemap job reports accepted, confirmed, pending and processed, and never one as another. After that, a page can be crawled, indexed and shown in searches: three more things, each with its own evidence. Report the one that was checked.
- **A step only a person can do is not done until it is done.** Say so plainly at the time, and keep it on the open list.

## Every content change is a design change

**Standing rule (Jay, 21 December 2026):** Every content change is potentially a design change. Whenever text is added, removed or materially altered, inspect the complete affected section in its rendered context at desktop and mobile widths. Reconsider its composition, hierarchy, spacing and relationship to neighbouring elements before accepting the change.

- **Look at the section, not the sentence.** After any change of words, open the page at about 1280px and 390px, in both themes, and look at the whole section the words sit in, and the ones above and below it.
- **Ask whether it still reads as one composition.** Is the main thing to do the most prominent? Is supplementary text set apart from it? Has anything been left stranded, squeezed or floating?
- **Redesign when the content has outgrown the layout.** Do not append.
- **Run the checks, then look again.** The checks (`node scripts/check-fit.js`, `node scripts/check-spacing.js` and the others) find candidates. They do not judge whether a section looks composed: a person still looks.
- **Leave breathing space.** Text never sits within 10px of a line that separates it from the next block (a heading may sit 6px above its own underline). A box (a note, a callout, a card) keeps 11px clear of what is around it, or 8px under the heading that introduces it. A set of choices (the state picker, view buttons) keeps 24px clear of the text above it, unless that text is its own question. Two items never share a box with only a bare `<br>` between them: give each its own line block or paragraph (`span.cot-line` in the court observation worksheet). `node scripts/check-spacing.js` fails on each of these at 390, 768 and 1280px, with every fold open and every state chosen. Mark a deliberate exception with `data-spacing-ok` (a paper-form grid, the tags under a display title) and say why in the commit. Added 21 December 2026, after Jay found text crowding a table rule, two items jammed into one box and the state picker crowding the notes above it.
- **Punctuation after a no-wrap run goes inside it.** A phone number, or a link or phrase set not to wrap, keeps its comma or full stop with it: `<span class="nb"><a href="/corrections">All corrections</a>.</span>`. Left outside, the mark can start the next line, because the site lets a long word break anywhere. `node scripts/check-fit.js` fails on it.

## The main part comes first (22 December 2026)

**Standing rule (Jay, 22 December 2026):** Every page gets a reader to its main part quickly on a phone. The main part is what the page is for: the worksheet, the first step, the search box, the list, the essay. The aim is within **one phone screen** (390 × 844px). The limit is **one and a half**. It applies to every new page and every change that adds something above the main part. Added after Jay found the Consideration Matrix worksheet seven phone screens down, under 743 words.

- **Name the main part before laying the page out.** Add the page to `page-order.json` with `main` (how to find that part) and `what` (its name in plain words). If the main part is hard to name, the page is trying to do too much.
- **Only four things may come before it:** the title, a sentence or two on what the page is, a warning the reader needs before they act (a deadline, a cost, a risk), and a choice that changes what they see (such as the state picker). Keep each one short.
- **Everything else comes after it:** how it was made, who made it, definitions, policy, limits, sources, related pages and version history. If it has to be near the top, fold it or link to it.
- **Order it in the page, never with CSS.** `order`, `row-reverse` and absolute positioning move what people see but not what a keyboard or screen reader follows. Three LightKey pathways did this: on a phone, Tab went to step 7 and then jumped about 1,400px back up (WCAG 1.3.2 and 2.4.3, both Level A).
- **Never bury a warning to win a number.** A deadline someone could miss stays above the steps, even if the steps start lower.
- **An exception needs a reason.** A page that cannot meet the limit gets its own `max` and a `why` in `page-order.json`. Move, fold or shorten first. Never raise a limit just to make the check pass.
- **Check it:** `node scripts/check-depth.js` measures every page in the sitemap and fails if one is over its limit, is missing from `page-order.json`, or jumps back up for a keyboard. `--list` prints every figure: run it before and after a change of order and put both in the pull request. It also runs on GitHub on every pull request. It measures distance, not whether the right thing comes first: a person judges that.

## Paper is light, and printing leaves the screen alone (30 December 2026)

- **Rule:** the dark theme is for the screen only. Every dark-theme rule in `css/style.css` sits inside `@media screen`, so a page printed from the dark theme comes out exactly as it does from the light one. A script never switches the theme while a page prints: the browser redraws the page behind the print dialog, and the reader sees it change.
- **Why:** until this date the dark colours reached paper. A page printed from the dark theme had black words on dark panels (the worked example's "Post-Hearing" box, the curriculum page's "What to have on hand"), and the observation template printed with a black frame, because Chrome colours the page margins from the colour scheme.
- **Check it:** `node scripts/check-print-theme.js` opens every page in the dark theme, starts printing from the browser and from each print button, and fails if the screen's colours change. It then lays each page out for paper from both themes and fails if any part differs. GitHub runs it on every pull request. It cannot see Safari.

## Private-content boundary

- `/Users/jsp-16/github-projects/private` is the canonical private workspace.
- Do not move/copy JD/private study material into this public repo unless explicitly requested.
- Keep this repo limited to site/app content intended for this project.

## One order everywhere (22 December 2026)

Every menu, footer and list of guides or tools follows `site-order.json`. The three sites hold the same copy.

- **What it covers.** The header menu; the footer's columns; the three-sites strip; the page-not-found page's list; the backup menu for a browser without JavaScript; cards and lists of guides or tools; the list that search engines read; jump menus; the numbered parts of the legal notice; and lists that run by date (newest first). The same page has the same name in all of them (WCAG 3.2.3 and 3.2.4).
- **LightKey's guides go by topic:** freedom of information, then privacy, then the tribunal guide, because both topics can lead to it. A new guide joins its topic. It does not go at the end because it is new.
- **To add, rename or move something,** change `site-order.json` first, copy it to the other two sites, then fix what `python3 scripts/check-order.py` lists. It fails on every pull request until the pages agree, and it fails if a guide exists that no list shows.
- **Every page keeps a backup menu** inside the empty header: `<noscript><nav class="nav-fallback" aria-label="Site links">` with Home, the header's pages, Glossary, Corrections, Use, Privacy & Legal and the sister sites. `js/components.js` replaces it with the full header.
- **Sentences are left alone.** A list in its own order for a reason, such as the steps of a process, is named with that reason under `own_order`.
- **Never loosen the check to get past it.** `scripts/test-check-order.py` breaks each rule on purpose and proves that the check notices. If a rule is wrong, change `site-order.json` and say why.

Once a week the search watch on GlassCase compares the three sites' copies of `site-order.json`, `versions.json` and `shared-text.json`, and fails if they differ.

## Consistency for new pages and elements

Every new page or element reuses what the site already has, so the sites look and behave the same everywhere.

- Start a new page from an existing page of the same kind. Keep the shared header and footer from `js/components.js`, the fonts, and `css/style.css` with the same `?v=` as the other pages.
- Use the shared components in `css/style.css` instead of page-only styles: buttons are `.btn` with `.btn-primary`, `.btn-secondary` or `.btn-compact`; pills, tags and status labels are `.pill` (with `.pill--sm`, `.pill--yellow`, `.pill--ink`).
- Never centre pill text by nudging padding or line-height. The "Pill labels: optical centring" part of `css/style.css` (section 13) trims every pill label to its cap height and centres it. If a page really needs a new pill class, add it there.
- Use regular same-tab links within and between jayspudvilas.com, glasscase.org and lightkey.org. Keep email, phone and download links native. For a link to another website, use `target="_blank" rel="noopener noreferrer" aria-describedby="new-tab-note" title="Opens in a new tab."`. The WCAG badge in the footer is the one exception: it links to W3C's explanation in the same tab, so no arrow sits beside the logo. Each page keeps one hidden `<span id="new-tab-note" hidden>Opens in a new tab.</span>`, and `css/new-tab.css` draws the arrow from `fonts/link-mark.woff2`; the accessibility statement explains the arrow, so pages carry no visible key. Apply the same rule to links created by scripts. Markdown files are served as plain text, not as web pages, so keep reader-facing content in HTML. Run `python3 scripts/check-link-targets.py` after editing links.
- Add every new page to `sitemap.xml` and to `page-order.json` (see "The main part comes first").
- Share image: every page points to `og-image.png?v=<date>` in `og:image`, `twitter:image` and its structured data. When the image changes, change that date on every page. LinkedIn and other sites keep their copy of an image under its address for months, so a new picture at the same address never reaches their link previews. After the change, ask LinkedIn's Post Inspector to read each page again.
- Menus: every site menu follows one order on all three sites: Home, then the header's pages in the header's order, then Glossary, Corrections and Use, Privacy & Legal, then the sister sites in the header's order. A site menu is the footer in `js/components.js` or any `<nav>` in a page that repeats two or more header links (the 404 page, a no-script menu), and it must hold every header link. Other links (a home-page section, a pathway, a social site) can sit anywhere. When a page is added to the header, add it to the footer, the 404 page and any no-script menu. `python3 scripts/check-link-targets.py` fails if a menu is out of order or missing a link. The header itself follows one pattern on all three sites, so a visitor can predict it: the site's own content sections first, then Position Paper (where the site has one), then Contact (where it has one), then the sister sites after the divider.
- Sitemap: `sitemap.xml` lists every page that is not marked noindex, and each `<lastmod>` is no earlier than the last change to that page. Change the date when you change a page. The same check fails if a page is missing or a date is stale.
- Hosting: Cloudflare Workers serves the site straight from this repository (`wrangler.jsonc`) and redeploys on every push to `main`. `_headers` sets the security headers on every response (HSTS, `nosniff`, `X-Frame-Options`, referrer and permissions policies). `_redirects` sends old page addresses (`/about.html`, `/legal/index.html`, `/legal`) to the clean address with a permanent 301, which search engines need; Cloudflare's own redirects for these are temporary 307s. After adding, moving or deleting a page, run `python3 scripts/redirects.py` and commit `_redirects`; `python3 scripts/redirects.py --check` fails if it is out of date. `.assetsignore` lists files that must never be served: hidden and underscore files and folders, `scripts/`, `src/`, README and WORKFLOW files. Add any new private file or folder there. Extensionless addresses serve the matching `.html` file, and a `.html` address redirects to the extensionless one, so always link without `.html`.
- **HSTS preload (31 December 2026).** `_headers` sends `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`, and the domain was submitted to the browsers' preload list at hstspreload.org that day. This is a standing commitment: every subdomain must serve HTTPS, so do not point a subdomain at a service that cannot. Do not shorten `max-age` or drop either word: the domain would fall off the list. Coming off the list on purpose takes months. The legal page says this in one paragraph under Security settings (block `security-preload` in `shared-text.json`) and in its history, so if the header ever changes, change those too.
- Content security policy: `scripts/csp.py` sets it in two places, and browsers apply both. Each page carries its own policy in a `<meta http-equiv="Content-Security-Policy">` near the top of `<head>`, with a referrer policy beside it. `_headers` sends one policy for the whole site, which also stops other sites framing these pages (`frame-ancestors`) and is left off PDFs. Never edit that line in `_headers` by hand. Both policies start from `default-src 'none'`, so anything not listed in `policy()` in `scripts/csp.py` is blocked: if a page needs a new kind of content (video, audio, a font or script from another site), add it there first. Inline scripts run only if their hash is in the policy, so after you add or edit any inline `<script>`, run `python3 scripts/csp.py` and commit the result, including `_headers`. Never use inline handlers (`onclick="…"`) or `javascript:` links: give the element `data-on-click="functionName"` (or `data-on-input`, `data-on-change`) and `js/components.js` runs that global function. `python3 scripts/csp.py --check` fails if any page's policy or `_headers` is out of date.
- Before pushing a page change, run `node scripts/check-pills.js`. It serves the site locally, checks every pill on every page in the sitemap at desktop and phone widths, and fails if any label sits more than 0.25px off centre.


## The PDF CV

`/cv/jayden-spudvilas-powell-cv.pdf` is built from `_cv/cv.html` (the underscore keeps that folder off the published site).

- Edit `_cv/cv.html`, then run `node _cv/build.js`. It prints the page to A4 with Chrome and reports the page count; the CV is designed for two pages.
- Page 2 starts at the section marked `page-top`. If page 1 grows or shrinks, move that class to another section, so that a divider is never the last thing on a page. Added 22 December 2026, after Jay found one stranded at the foot of page 1.
- In the PDF each achievement sits under the job it belongs to, so it is read with its context. `/cv/` has the room to list them again under Selected Outcomes. Draw nothing in the PDF with `position`: positioned items are drawn last, so software that reads the file in drawing order moves them to the end. Check with `pdftotext -raw`. Added 22 December 2026.
- When an entry changes, change it on `/cv/` and in `_cv/cv.html` in the same commit, and check `/work/` and the home page for the same item.

## Corrections

This site has no corrections page of its own. GlassCase and LightKey work is corrected on those sites (see their WORKFLOW.md, "Corrections"): the text is fixed on the canonical site and, for Governance by Design, in the LinkedIn edition; every other copy gets one dated line linking to that site's corrections page. Here, that means updating the Work page entry and its citations to match, with no note. A mistake on this site's own pages (CV, Teaching) is fixed in place; if it could have misled someone, add a dated line to the page.

## Versions

- `versions.json` is the one list of current versions and DOIs for all three sites. The master is the copy in the GlassCase repo (served at glasscase.org/versions.json); LightKey and jayspudvilas.com keep identical copies.
- `versions.json` also holds each work's title, APA title, document type, citation year, first-release date, summary and live address. `python3 scripts/publish-text.py --write` writes everything that repeats them: version labels in `data-version` elements and in the item's own title, meta tags and JSON-LD, every `data-cite="apa"`/`"aglc"` citation, every `data-summary` line on the Work page, README lines that name the item, and (on GlassCase) `PUBLISHING.md`, the text to paste into Zenodo, LinkedIn and ORCID. Without `--write` it checks, and `check-versions.py` runs that check too.
- To release a new version: change it in `versions.json` on GlassCase, copy the file to the other two sites, run `python3 scripts/publish-text.py --write` on all three, then `python3 scripts/check-versions.py` on all three and fix what it still lists (usually a PDF to rebuild).
- Every version number in a page must sit inside an element marked `data-version="ITEM"` (it states the current version; the check compares it with the list), `data-version-history` (a past version, a dated update box, a correction note or a corrections page) or `data-version-ignore` (not one of ours: WCAG 2.2, a book edition, a glossary example). An unmarked version number fails the check, so a new mention cannot slip through.
- A page that belongs to an item (its home page in `versions.json`) may name only that item's current version in its title, meta tags and JSON-LD.
- Every Zenodo DOI on the site must be an all-versions DOI in the list.

### Releasing a new version: every place to change

Do these in order, for every release (a corrections release such as Alpha 0.1.1 included). Tick each one off.

1. **`versions.json`.** Change `version` (and `year`, if the release falls in a new year) in the GlassCase master and copy the file to LightKey and jayspudvilas.com.
2. **Pages.** Run `python3 scripts/publish-text.py --write` on all three sites. It sets the version labels, the item's title and meta tags, every "Cite as" line, the Work page citations and summaries, the README lines and `PUBLISHING.md` from `versions.json`. Then run `python3 scripts/check-versions.py` on all three and fix what it still lists.
3. **What the check cannot see.** Search all three repos for the old version and change by hand the feedback email subjects, where the version is URL-encoded (`Alpha%200.2`).
4. **Printouts.** For a pathway, run `node scripts/build-print.js --only=<pathway>` and then `python3 scripts/pdf-contrast.py print/<pathway>/*.pdf`. Every PDF must name the new version. Bump `pathway-print.css?v=` if the scales changed.
5. **Corrections.** If the release fixes mistakes, list them on `/corrections/` under the rules in "Corrections" above. Name the version that carries the fixes and link to its Zenodo record page (`zenodo.org/records/<id>`). A version DOI fails the version check, which allows only all-versions DOIs.
6. **Dates.** For every page that changed, set the "Last updated" line on the page (the corrections page included), its JSON-LD `dateModified`, and its `lastmod` in the sitemap. Change a "Checked" date only if the page was checked against its sources again. `python3 scripts/check-dates.py` finds any date older than the page's last change of text, and `--fix` sets them. It also runs on GitHub for every pull request. Mark a new "Last updated" line with `data-updated="self"`, or `data-updated="/page"` when it gives another page's date (a card on an index).
7. **Publish the sites.** Commit, open a PR and merge on each site that changed, then check the live pages.
8. **Zenodo.** Open the item's latest record and select **New version**. Old files do not carry over.
   - **Files.** Upload the new files, named the way that record already names them:
     - Challenging an FOI Decision: `act.pdf` … `wa.pdf` plus `README.txt`;
     - Making an FOI Request: `LightKey_FOI_Pathway_Alpha_<version>_<JX>.pdf`;
     - Going to a Tribunal: the PDFs for each state and topic plus `README.txt`.
   - **README.txt.** Update the version, the date, the commit, the "Checked" sentence, a "What changed" section and the citation.
   - **Form fields.** Copy **Title** and **Version** from the item's section of `PUBLISHING.md` (glasscase repo) and set **Publication date** (the release date).
   - **Description.** The first paragraph is in `PUBLISHING.md`. Update the "Checked" date and add a "Changes in Alpha x.y.z" paragraph with a link to `/corrections/`.
   - **Before you publish.** Check that the licence (CC BY 4.0), the author and the related works carried over.
   - **Publish.** Files cannot be changed after that. The all-versions DOI on the sites stays the same and now opens the new version.
9. **ORCID and LinkedIn: nothing to change.** Their entries carry no version number, are dated by first release and link to the all-versions DOI, so a new version needs no edit. This covers ORCID Works, LinkedIn Publications, the "Selected work" lines in the GlassCase® Founder Experience entry and the "Available tools" list in the GlassCase page About. Change them only for a new work, a new title or a new description, and then copy the entry from `PUBLISHING.md`. ORCID auto-update through DataCite stays off: it would add a separate entry for every version DOI.
10. **Zenodo is not linked to GitHub.** Zenodo's GitHub link archives a whole repository as one record, and the GlassCase repo holds four works, so new versions are deposited by hand (step 8) from `PUBLISHING.md`.

    Publications loads further down the profile page, so open `linkedin.com/in/jayspudvilas/details/publications/` rather than reading the main profile. Turn **Notify network** off before saving an Experience edit.
11. **Zenodo upload pack.** `python3 scripts/reconcile-publications.py --apply` in the glasscase repository builds it: the files named the way the record names them, `README.txt` and the "what changed" text (kept in glasscase, `release/changes/<item>.md`). If Jay is uploading by hand, give him a zip of the pack and these steps.
12. **Reconcile.** Before and after a release, run `python3 scripts/reconcile-publications.py --dry-run` in the glasscase repository (or the "Reconcile publications (dry run)" job on GitHub, which has the internet access it needs). It reports what the release has left out of step: the version and files on Zenodo, DOIs, ORCID, the three sites, text changed with no new version, and LinkedIn entries to check. It never publishes. See glasscase `WORKFLOW.md`, "Reconciling a release: one command".

## Folding secondary material

Most readers skip references, source lists, citation lists, methodology detail and the detail of version changes. Keep them, but fold them so they don't push the main content down: use `details.figures` for a short list or table, `details.fold-more` for a "Show …" line inside a section, or `details.fold` for a whole section, with the section's heading in its summary. A link to anything inside a fold should open it: load `js/folds.js`. The same script turns a list of in-page links marked `data-tabs` into tabs that show one panel at a time (the Teaching Achievements years); without scripts every panel shows. Keep in view what a reader needs to trust the page: the current version and its caveats (the "An early version" status line and its limits), when the information was last checked, and any limitation that changes how to use the tool. A fold's summary says what is inside and how many ("Show the 9 sources"). Folded content must print: the print styles hide the summary and show the contents.

## Tables, lists and grids

The same rules hold on GlassCase, LightKey and jayspudvilas.com. A shared
block in each site's `css/style.css` does the work, so a new table or list
needs no styles of its own.

- **Full width.** Every table, list, card grid and reference list fills the
  full width of the column it sits in. Never give one its own `max-width`.
- **One construction.** A heavy rule opens a list or table and means only
  that: "a list starts here". A light rule sits under every row. Prose
  sections and feature blocks get no opening rule: a heading and the space
  above it are enough. Colour does not replace the rule: a special item is
  marked with its pill, not a coloured rule.
- **One label column.** Every label-and-value list uses `--kv-label` (180px).
  On phones the label sits above the value.
- **Text reaches the edge.** Running text (any sentence that wraps) runs to
  the right edge of its section, table, box or fold. Never give it its own
  `max-width`, and never use `text-wrap: balance` on it: balance breaks a
  paragraph into short, even lines with half the page empty beside them.
  Balance is for headings and labels. This is a design rule, not an
  accessibility one. The 80-character limit belongs to Relaxed reading, below.
- **Relaxed reading.** It narrows text inside tables, boxes and sections to
  `--measure` too, so no line passes 80 characters there. That setting is how
  the sites meet WCAG 1.4.8, which allows a mechanism the reader chooses.
- **Check.** `node scripts/check-widths.js` opens every page with its folds
  open, at desktop and phone widths, and lists any table, list or grid that
  ends short of its column, any ruled row shorter than its list, and any
  table, box or fold whose text has been given its own narrower width.

## Footer and logs

- **Footer.** The same on all three sites: contact block; then three short
  columns (Site = the header's pages; More = Glossary, Corrections, Use,
  Privacy & Legal, Cookie Settings; Elsewhere = social links, or Pathways on
  LightKey); then the three-sites strip with "Back to top"; then the legal
  lines. Keep each column to six links or fewer. On phones the mark is hidden
  and the columns sit two across.
- **Logs.** Corrections and version histories are one row per item: the date
  (or version) as the label, a one-line summary, and the detail folded under
  "Show the N fixes". A link to a row opens its fold (js/folds.js).
- **Legal pages.** Each numbered section folds behind its heading and runs
  the full width of the page, like the "At a glance" box above it.

## Citing cases and law (22 December 2026)

The house style is the *Australian Guide to Legal Citation*, 4th edition (AGLC4). It applies to legal work. Education research uses APA 7, and the Work page gives both.

- **Read the judgment before citing a paragraph.** Never take a page or paragraph from memory, a search result or an automated summary. If a page cannot be confirmed, leave it out and record it under `unresolved` in `citations.json`.
- **The authorised report comes first.** Cite the Commonwealth Law Reports (CLR) or Federal Court Reports (FCR) where the case is reported, not the court's own number (`[2013] HCA 18`). Use the court's number only for a case that is not reported.
- **Give the page, then the paragraph:** `(2013) 249 CLR 332, 364 [68] (Hayne, Kiefel and Bell JJ)`. For a case that is not reported, the paragraph alone is enough.
- **Every case is in `citations.json` once.** Add a new case there first, with what was read and when. The copy in the glasscase repository is the master: copy the file to the other two sites when it changes.
- **The title is the link.** Web addresses show only on paper, after the citation.
- **Case names and Acts are in italics.** The jurisdiction after an Act, such as (Cth), is not. Bills are not in italics.
- **Leave alone** submissions as they were lodged, titles as they were published, and correction notes that repeat what was first printed. Education research on jayspudvilas.com stays in APA 7.
- **A fifth edition of the guide is coming, with no date announced.** When it is published, change the parts in `citations.json` and make one pass over the pages. Do not guess at its rules.
- **Check it:** `python3 scripts/check-citations.py` compares every citation with the register: the year, volume, report, first page, case name, paragraph and page. It runs on GitHub with the other checks. Passing means the citations are consistent. It never means that a case supports the point, or that a lawyer has reviewed the page.

## Privacy notice and practice

The legal page must describe what the site actually does. Check both together whenever either changes.

- **Email authentication.** jayspudvilas.com and glasscase.org publish SPF (Google only), DKIM (Google Workspace, selector "google") and DMARC at p=quarantine, with reports to Cloudflare DMARC Management; lightkey.org sends no email (SPF -all, DMARC p=reject). A test from jay@glasscase.org passed SPF, DKIM and DMARC with both aligned on 11 Dec 2026. The "email-checks" block in `shared-text.json` says fakes are put in spam: if DMARC moves to p=reject, change it to say they are refused. Any new service that sends email as one of these domains must be added to SPF and sign with DKIM first, or its mail will go to spam.
- **Facts check.** `python3 scripts/check-privacy-facts.py` fails if the notice's list of what is saved in the browser (the fold "The technical details of what is saved", rows marked `data-store` and `data-key`) does not match what the site's scripts save, or if the cookie lifetime in the notice is not the one `js/consent-gate.js` sets (`cookie_expires`, 60 days). Run it after any change to a script that uses `localStorage`, `sessionStorage` or cookies, and after any change to the notice.
- **Cookie lifetime is not data retention.** The cookies are set to expire 60 days after the last visit (a number of days in `js/consent-gate.js`). Google Analytics keeps visit details for 2 months (a setting in the property) and deletes them in a monthly clean-up. Totals in standard reports are kept longer. Keep the three apart in the notice.
- **History of changes to this page.** The notice has a fold "History of changes to this page" under "Changes to this notice". Add a dated row for every material change, newest first, and tag it as a change to what we do or to what we say. Use the Australian date the change went live.
- **Yearly complaints report (2 January 2027).** The notice promises a report each January on complaints from the year before, even if there were none. Each report is one paragraph under that promise in "How to complain", marked `data-complaints-year="2026"` with its own year, newest first. It gives the year, how many complaints there were, what they concerned and what changed, with no names or identifying details. The count comes from the person who reads the mail, not from an automated search of it. Add a history row when a report goes up. `check-privacy-facts.py` allows the whole of January and fails from 1 February if the report for the year before is missing. It cannot tell whether a count is right.
- **Every "Last updated" date needs its entry.** A page that shows "Last updated" must show, in its own history, a change with the same date: the legal page in "History of changes to this page", a guide in "What changed", the corrections page in its list. This covers small changes too, such as a renamed label. `scripts/check-updated-shown.py` fails the pull request when the date and the newest entry differ, when the text changed and no entry was added, or when a published entry was reworded or removed. The date of the last accessibility tests and the law-watch light are written by machines and do not move "Last updated".
- **Shared wording.** Paragraphs that say the same thing on all three sites (analytics, security grades, automated decisions, your rights, changes to the notice and the cookie-settings paragraph) are marked `data-shared="KEY"` and come from `shared-text.json`. The GlassCase copy is the master; each site keeps an identical copy. Change a block there, copy the file to the other two sites and run `python3 scripts/publish-text.py --write` on all three. Each site's line in that file sets its words for {We}, {Site}, {email} and so on (jayspudvilas.com writes "I", "me" and "my"). A paragraph that should differ between sites is left unmarked and edited on its page. `check-versions.py` fails if a marked paragraph or a copy of the file is out of step.

- **Before consent:** no third-party request, no cookie and nothing in browser storage. Settings are saved only when someone picks one.
- **Analytics:** `js/consent-gate.js` sets Google consent mode (ad storage, ad user data and ad personalisation denied) and `allow_google_signals: false`, `allow_ad_personalization_signals: false`. Keep them.
- **Google Analytics admin:** keep the GA4 property matching the settings listed under **Analytics review** below. If a setting changes, update the legal page's Google Analytics row and retention sentence the same day.
- **Typed text never goes in the address.** Search and filter boxes may put a chosen filter (a letter, a type, a state) in the address, never the words someone types: Google Analytics records page addresses.
- **Privacy Act coverage** (last reviewed 7 Dec 2026): the legal page gives a dated view that the Act does not cover the site, on two separate grounds. Review each on its own facts: (a) the site is not run in the course of a business (section 7B(1)). This is a question of substance: selling nothing does not settle it, and a site that is also a professional portfolio or a public project may be part of a business; (b) if it is a business, the person who runs it is a small business operator (section 6D). This turns on that person's annual turnover from all the business they carry on, not on what the site earns, and on the exceptions in sections 6D and 6E. Review each December, and before any of these: selling anything or taking payment; income, clients or staff tied to the project; turnover nearing $3 million; collecting health information; giving or getting personal information in return for a benefit (lists, sponsorship, data sharing); a government contract; a change to the small-business exemption (check the OAIC small business page). Change the date in the notice at each review. The commitments in the notice hold whatever the answer.
- **Readers under 18 (31 December 2026).** The site does not ask anyone's age, so every visitor gets the same protections. The legal page's part "If you are under 18" says so in words for a reader aged about 10 to 12: the blocks `young-read`, `young-analytics`, `young-write`, `young-ask` and `young-code` in `shared-text.json`, plus one unmarked sentence about who this site is written for. It replaced the sentence "not directed at children under 16". The *Privacy (Children's Online Privacy) Code 2026* (Cth) starts on 10 December 2027. It binds only APP entities (*Privacy Act 1988* (Cth) s 26GC(5)) and cannot cover what an individual does outside a business (ss 26GC(4), 7B(1)), so the Privacy Act coverage view above decides whether it applies. The site uses the Code as a guide and does not claim to meet it. Review this each December with the Privacy Act coverage, and whenever the site starts to collect anything new.
- **An acceptance of analytics lasts 12 months (31 December 2026).** `js/consent-gate.js` saves `accepted:<set-up date>:<day accepted>` and stops counting the acceptance a year on from that day: nothing loads, the Google Analytics cookies are removed and the banner asks again, saying that the previous choice has expired. It names no length of time, because an older save does not record when it was given. A save from before this change carries no day and is counted from the set-up date. A decline has no end. A page listed in `privacy-protected.json` never shows the banner by itself (`"banner": "only on request"`); Cookie Settings still brings it up. `scripts/check-consent-expiry.js` proves all of this in a browser with dates worked out from today, and `scripts/check-protected-pages.js` proves the quiet pages. Twelve months is the cap in the Children's Online Privacy Code s 18(4), used here for every visitor because the site asks no one's age. The legal page's storage table, "Your choice" and history must say the same.
- **The Court Observation Tool page is analytics-free and quiet (31 December 2026).** School students may use it with a class, so it is listed in `privacy-protected.json`. On this site a protected page does not open with the analytics banner (`"banner": "only on request"` in that file, `QUIET` in `js/consent-gate.js`); Cookie Settings still brings the banner up there. `scripts/check-protected-pages.js` checks both. The note "Using this for Legal Studies?" above the templates shows on screen only and stays off the printed templates.
- **Analytics review** (each December, with the Privacy Act review): Google Analytics 4 is the only analytics service; Ahrefs was removed on 8 December 2026. Check the GA4 property still matches the legal page: event and user data retention 2 months, reset user data on new activity off, Google signals off, granular location and device data off, ads personalisation off, account data-sharing options off, and enhanced measurement limited to page views and file downloads. `js/consent-gate.js` also sets `allow_google_signals: false`, `allow_ad_personalization_signals: false` and a 60-day `cookie_expires`. Change the `SETUP` date only if the analytics expand (a new service, more data, a new purpose or longer retention); reductions keep earlier acceptances valid.
- **Email retention:** the notice promises up to 24 months, longer only where work together or the law needs it, and deletion on request unless a record must be kept. Keep practice to that.
- **Storage:** list every key the site writes in the legal page's "Settings in your browser" row.

## Accessibility statement and practice

The accessibility statement on the legal page is a claim about the site as tested, with dates. Keep it true.

- **Before publishing a change:** run `node scripts/check-a11y.js` (every page, both themes, desktop and phone, folds closed and open; on a Level AAA site it also checks that Relaxed reading keeps lines to 80 characters). For a small change, pass the changed pages, such as `node scripts/check-a11y.js /legal/`.
- **The date of the automated tests.** A pass on every page writes its date to `scripts/a11y-last-run.json`. `scripts/check-dates.py`, which runs before every merge, fails if the statement shows a different date, or if any page changed after that pass. So the statement can only show the date of a real run, and it cannot fall behind the pages. `python3 scripts/check-dates.py --fix` copies the date into the statement.
- **The script must be able to run.** `check-a11y.js` opens pages with `bypassCSP: true`, because the site's content security policy blocks the test script otherwise. Without it the run stops with an error and no pass is recorded.
- **Once a year, and after a major change:** repeat the hand checks the statement lists, then update both dates in the paragraph that begins "This is a claim about the site as it was tested".
- **New outside services** (an embed, a widget, a font from elsewhere): test them before they go live, and say in the statement if they do not conform.

## Words a reader may not know (WCAG 3.1.3, 3.1.4, 3.1.5)

Every content change is also a vocabulary change. Before a change goes live, run:

```
python3 scripts/check-vocabulary.py     # every unusual word and abbreviation has a findable meaning
python3 scripts/check-reading.py        # every section reads at year 9 or under, or has a plain summary
```

Both read the pages through `scripts/page-text.js` (Playwright), so they see folds, every state view and the cookie notice. `check-vocabulary.py` also needs `pip install wordfreq`.

- **Explain the idea first, then name it.** "Your browser remembers some settings between visits. It keeps them in a place called local storage." Not the other way round.
- **A new word fails the check until someone decides.** The decision goes in `vocabulary.json`: in the glossary (B), explained where it is used (A, with the explaining words quoted, so the check fails if they are later removed), or ordinary with a reason (E).
- **After a page changes what it says, read the glossary entries for its legal words.** Does each meaning still fit how the page now uses the word, and does a new phrase have an entry? The check finds new single words only. It cannot tell when a meaning has gone out of date.
- **Add glossary entries with `python3 scripts/glossary-add.py changes.json`.** It keeps the alphabetical order, the list search engines read, the term count and the A to Z row in step.
- **A definition a reader cannot find does not count (2 January 2027).** The glossary search looks for the word a reader met, not only the letters of the term: other forms of a word (appeals, dismissed, filing) and the other words `vocabulary.json` sends to an entry (waived → Fee waiver, serve → Service of documents). Those other words are written onto the page as `data-also` by `python3 scripts/glossary-add.py --sync`. Never type them into the page by hand, so the search and the word check read one list. When a page uses a different word for a glossary term (a verb for a noun, a plain phrase for a technical one, an everyday word in a legal sense), add it to `vocabulary.json` as class B with the entry's id, then run `--sync`. An `entry` may be a list when one word has two meanings on the site. `check-vocabulary.py` types every such word that a page uses into the real search box and fails unless the entry is showing. It cannot tell whether a word nobody listed is being used in a special sense: a person has to spot that.
- **"No page uses it" means the whole site.** Where the word check covers only some pages (`scope`), a register word can be off those pages and still on the site. The check's note says which. Take a word out of the register, or an entry out of the glossary, only after searching every page, and retire an entry only when the idea has gone too, not just its name.
- **The right answer comes first, and a word with two meanings shows both (2 January 2027).** An outside review found the entry a reader typed could sit sixth on the screen, and that "correction", "consent" and "serve" each showed one meaning where the guides used another. A search now shows its results in one list, in the order `js/glossary.js` scores them: the heading typed, then other names for it, then headings that contain the word. The entries are moved into that list and go back to the two alphabetical lists when the search is cleared, so what is seen and what a screen reader reads stay in the same order. A word with two meanings on this site is sent to a list of entries in `vocabulary.json`. The first entry is the meaning most readers of this site need. `scripts/glossary-add.py` marks the others `data-after`, and they show below it. Give each such heading a label in brackets that says which meaning it is, and have each entry point to the other. What is typed is tried as it stands first, then without a full stop or quotation marks around it, then without a leading "a", "an" or "the".
- **`glossary-cases.json` is kept by hand.** One line for each thing a reader might type, with the entry that must come first and a page that uses the words. Do not build it from `vocabulary.json`: the search words come from that file, so a test built from it cannot notice a word it lacks. When a reviewer or a reader reports a search that failed, add it here first and watch it fail, then fix it. `check-vocabulary.py` also types every heading, alone and with a full stop after it, and fails unless that entry leads. `test-glossary-integrity.py` leaves the results in page order, stops tidying a copied full stop and takes the second-meaning marks away, and expects each to fail.
- **One meaning to an entry.** An abbreviation with two meanings on the site gets an entry for each fuller term ("IP address", "IP Australia") and never appears alone.
- **A section over year 9 needs a plain summary**: a paragraph with the class `plain-summary` and an id, recorded under `reading.summaries` in `vocabulary.json`. Nothing is removed from the full text.
- **A reading aid added to a published paper's web page is hidden from its PDF** (`.plain-summary, .reading-aid` in `scripts/build-position-pdf.js`), so the PDF stays as published.
- **The reading method is ours, not W3C's.** The score is the middle one of three formulas (Flesch-Kincaid, ARI, Coleman-Liau), with names removed. A section passes under 10.0, because a text written for year 9 scores 9.0 to 9.9. Parts under 40 words are judged together under their heading. A group still under 40 words is not judged, and the run lists any that score year 10 or above so a person reads them.
- **A summary is recorded only after someone reads it against the section.** `vocabulary.json` needs a `covers` note saying what the summary takes in. The check fails without it. It cannot tell whether the summary is faithful or complete.
- **Counting cannot find an everyday word used in a special sense** ("property" in Google Analytics, "determination" in a tribunal). Those go in `phrases` in `vocabulary.json` when a person spots them.
- **These checks find candidates. They do not show a reader understands.** A formula counts letters and full stops. Do not describe either check as a reading test with people, and do not move the date of the hand checks because they passed.

On 21 December 2026 `check-reading.py` found eight sections above year 9 with no plain summary. Seven now have an In short paragraph and one long sentence was split. Jay approves the wording of anything that describes his own work before it goes live.

## Search and sitemap rules (21 December 2026)

- **A sitemap date is the day the page's text last changed.** `python3 scripts/check-dates.py` fails a `<lastmod>` that is later than the page's last change of text, as well as one that is earlier. A menu, a style, a title or a daily automated reading does not move it.
- **Every page is reachable by ordinary links.** `node scripts/check-crawl.js` crawls from the home page and compares what it reaches with `sitemap.xml` and the files in the repository. `crawl.json` lists each thing left out on purpose, with the reason.
- **Nothing we want found may say "noindex".** `python3 scripts/redirects.py --check` runs on every push. It fails if a page in `sitemap.xml` tells search engines to leave it out, however the tag is written, or names another page as its main address. It fails if a rule in `_headers` or `robots.txt` does the same. It also fails if nobody can say: the file behind an address cannot be found, or the sitemap cannot be read. The sitemap is read as XML, so an address counts however it is written. **Write each address plainly all the same:** `<loc>https://…</loc>`. The checks for accessibility, dates, links and spacing look for that form, and any other would drop a page out of all of them, so the check fails on it. `scripts/test-redirects.py` plants each of these mistakes and expects the check to fail. The check reads our files, not the live site. The weekly search watch in the glasscase repository opens the live pages of all three sites, whole, and reads their tags, headers and `robots.txt`. The page-not-found page keeps the tag on purpose. Its own addresses, `/404`, `/404/` and `/404.html`, answer with that page and a real 404. They do not go to the home page: Google treats a missing address that goes to the home page as a soft 404. On 27 December 2026 Google sent an "Excluded by 'noindex' tag" email about jayspudvilas.com that did not name the address. The page-not-found page was the only public address found with the tag, and no page we want found was affected. Something left out on purpose needs no fix.
- **One searchable edition of each PDF.** Where a paper has a light and a dark PDF, the sitemap lists the light one, and `_headers` gives the dark one a `Link: <…>; rel="canonical"` header that names it.
- **The page-not-found page never loads analytics and does not pass its address on.** Its `<html>` carries the site's `data-…-no-analytics` mark, and its referrer policy is `no-referrer`. The privacy notice says so; keep the two in step.
- **The legal page gives two dates above the folded history.** The line marked `data-latest-change` says when what the site does last changed (the newest "do changed" entry) and when the page last changed (the newest entry of any kind). It is one line, not a copy of an entry: until 31 December 2026 it repeated the newest "do changed" entry under that entry's date, directly above a list that opened with a later date, and read as a mistake. After adding a history entry, run `python3 scripts/check-latest-change.py --write`; the plain command fails when the line and the history differ.
- **The legal page's jump links use the headings' own words (31 December 2026).** The links under "At a glance" and "On this page" open parts of the page further down. Each must read exactly as the heading or table caption it opens, so a reader lands where the link said. An "At a glance" link to a numbered section reads "Section N", with the heading after it for screen readers. `scripts/check-jump-links.py` fails the checks if a link and its heading part company, so change the heading and its links together. Before this, some links were shortened, and the last link ("Complaints, changes and contact") named what its section holds better than the heading did, so that heading became "Governing law, complaints, changes & contact" on all three sites.
- **The legal page on a narrow screen (2 January 2027).** "On this page" lists the section headings, and the sections below list them again. Wider than 1000px the list sits beside the summary and costs nothing. At 1000px and under the page is one column, so the list is not shown (`display: none`, which also takes it out of what a screen reader reads) and a reader meets each heading once. At 700px and under each section is one row: number, heading, plus sign. The number stays a separate element before the fold, sits over the start of the row and lets a tap through (`pointer-events: none`), so the whole row opens the section. The rules sit between `/* legal-rows:start */` and `/* legal-rows:end */` and apply to `screen` only, so print is unchanged. `js/folds.js` also opens a section from a click on a link to the fragment already in the address: no `hashchange` fires for that, so a section closed by hand used to stay closed. `node scripts/check-legal-rows.js --self-test` tests all of this in a browser at 390px, 768px and 1280px and breaks it twice on a copy.
- **Search titles say what the page covers.** The `<title>` is written for someone who has never heard of the site. The heading on the page keeps its formal name, edition and version.

- Status wording: never "Not yet a 1.0". A tool or guide that is not final says "An early version" in its Status row, then its limits in plain words.

## The footer

One footer design is shared by GlassCase, LightKey and jayspudvilas.com. Each site keeps its own colours, fonts, mark, links, heading weight and copyright start year. Sizes, small-text weights, spacing, alignment and layout are the same.

- The footer is built in one place per site, `js/components.js`. A page has only the empty element the script fills. Never write a footer into a page.
- The shared styles are the `footer-family` block at the end of `css/style.css`. It is the same, character for character, in all three repositories. Change it in all three together, then update `block_sha256` in `scripts/footer-spec.json`.
- `scripts/footer-spec.json` is also the same in all three. It holds the sizes and spacing, and each site's copyright and legal lines.
- A notice or licence that belongs to one page goes in `<footer class="page-notice" role="group" aria-label="Notice and licence for this page">`, directly before the footer's empty element. Its words stay in the page, so the release checks still read them.
- A licence is stated once. Where the page's own details already give it (the Licence row on a GlassCase tool page), the strip holds only the notice and is labelled `Notice for this page`.
- `node scripts/check-footer.js --self-test` opens every page at 1440, 1280, 1024, 768, 430, 390, 375 and 320 pixels (and in the dark theme at three of them) and fails if the footer changes shape between pages, drifts from the spec, or is written by hand. It runs on every pull request.
- The mark takes the same 76px square on every site, so "Get in touch" and the lines under it start at the same height. A site may scale its own drawing with `--footer-mark-scale` on `.site-footer`; that moves nothing.
- Between the phone layout and 1280px a column of links is at most 240px wide and long names wrap evenly. Without that, one long name squeezes all three columns.
- The link for the current page has a thicker underline. It is not bold: bold text is wider, and on 1 January 2027 that width pushed LightKey's link columns under "Get in touch" on some pages.

## The shared design outside the footer

The three sites keep their own colours, fonts and marks, and share proportions. `node scripts/check-design.js --self-test` holds the ones that had drifted. It opens every page at the same eight widths and fails if:

- the header is not 74.5px tall from 1280px and 72px below it;
- on a phone or tablet the page title does not start at the header's left edge;
- a page scrolls sideways;
- any text is set under 12px;
- a main button is not one of the shared sizes (50px tall with 28px at the sides, or 44px with 20px).

`scripts/check-design.js` and `scripts/design-spec.json` are the same in all three repositories. An exception goes in the spec with the page it applies to, never in the check. A pass is a pass of these measures. It does not show that a page looks good: look at the page.
