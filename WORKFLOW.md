# Workflow

## Commit + push after each change

Default rule for this repo: whenever a change is made, commit and push immediately (unless batching is explicitly requested, or push is blocked by authentication).

### Steps

1. `git status`
2. `git add <files>`
3. `git commit -m "<message>"`
4. `git push`

## Private-content boundary

- `/Users/jsp-16/github-projects/private` is the canonical private workspace.
- Do not move/copy JD/private study material into this public repo unless explicitly requested.
- Keep this repo limited to site/app content intended for this project.

## Consistency for new pages and elements

Every new page or element reuses what the site already has, so the sites look and behave the same everywhere.

- Start a new page from an existing page of the same kind. Keep the shared header and footer from `js/components.js`, the fonts, and `css/style.css` with the same `?v=` as the other pages.
- Use the shared components in `css/style.css` instead of page-only styles: buttons are `.btn` with `.btn-primary`, `.btn-secondary` or `.btn-compact`; pills, tags and status labels are `.pill` (with `.pill--sm`, `.pill--yellow`, `.pill--ink`).
- Never centre pill text by nudging padding or line-height. The "Pill labels: optical centring" part of `css/style.css` (section 13) trims every pill label to its cap height and centres it. If a page really needs a new pill class, add it there.
- Use regular same-tab links within and between jayspudvilas.com, glasscase.org and lightkey.org. Keep email, phone and download links native. For a link to another website, use `target="_blank" rel="noopener noreferrer" aria-describedby="new-tab-note" title="Opens in a new tab."`. The WCAG badge in the footer is the one exception: it links to W3C's explanation in the same tab, so no arrow sits beside the logo. Each page keeps one hidden `<span id="new-tab-note" hidden>Opens in a new tab.</span>`, and `css/new-tab.css` draws the arrow from `fonts/link-mark.woff2`; the accessibility statement explains the arrow, so pages carry no visible key. Apply the same rule to links created by scripts. GitHub Pages also publishes Markdown documents. Use the same HTML attributes for third-party links there. Run `python3 scripts/check-link-targets.py` after editing links.
- Add every new page to `sitemap.xml`.
- Menus: every site menu follows one order on all three sites: Home, then the header's pages in the header's order, then Glossary, Corrections and Use, Privacy & Legal, then the sister sites in the header's order. A site menu is the footer in `js/components.js` or any `<nav>` in a page that repeats two or more header links (the 404 page, a no-script menu), and it must hold every header link. Other links (a home-page section, a pathway, a social site) can sit anywhere. When a page is added to the header, add it to the footer, the 404 page and any no-script menu. `python3 scripts/check-link-targets.py` fails if a menu is out of order or missing a link.\n- Sitemap: `sitemap.xml` lists every page that is not marked noindex, and each `<lastmod>` is no earlier than the last change to that page. Change the date when you change a page. The same check fails if a page is missing or a date is stale.
- Before pushing a page change, run `node scripts/check-pills.js`. It serves the site locally, checks every pill on every page in the sitemap at desktop and phone widths, and fails if any label sits more than 0.25px off centre.


## The PDF CV

`/cv/jayden-spudvilas-powell-cv.pdf` is built from `_cv/cv.html` (the underscore keeps that folder off the published site).

- Edit `_cv/cv.html`, then run `node _cv/build.js`. It prints the page to A4 with Chrome and reports the page count; the CV is designed for two pages.
- When an entry changes, change it on `/cv/` and in `_cv/cv.html` in the same commit, and check `/work/` and the home page for the same item.

## Versions

- `versions.json` is the one list of current versions and DOIs for all three sites. The master is the copy in the GlassCase repo (served at glasscase.org/versions.json); LightKey and jayspudvilas.com keep identical copies.
- To release a new version: change it in `versions.json` on GlassCase, copy the file to the other two sites, then run `python3 scripts/check-versions.py` on all three and fix every line it lists. Rebuild any PDF it names.
- Every version number in a page must sit inside an element marked `data-version="ITEM"` (it states the current version; the check compares it with the list), `data-version-history` (a past version, a dated update box, a correction note or a corrections page) or `data-version-ignore` (not one of ours: WCAG 2.2, a book edition, a glossary example). An unmarked version number fails the check, so a new mention cannot slip through.
- A page that belongs to an item (its home page in `versions.json`) may name only that item's current version in its title, meta tags and JSON-LD.
- Every Zenodo DOI on the site must be an all-versions DOI in the list.

## Folding secondary material

Most readers skip references, source lists, citation lists, methodology detail and the detail of version changes. Keep them, but fold them so they don't push the main content down: use `details.figures` for a short list or table, `details.fold-more` for a "Show …" line inside a section, or `details.fold` for a whole section, with the section's heading in its summary. A link to anything inside a fold should open it: load `js/folds.js`. The same script turns a list of in-page links marked `data-tabs` into tabs that show one panel at a time (the Teaching Achievements years); without scripts every panel shows. Keep in view what a reader needs to trust the page: the current version and its caveats ("Not yet a 1.0"), when the information was last checked, and any limitation that changes how to use the tool. A fold's summary says what is inside and how many ("Show the 9 sources"). Folded content must print: the print styles hide the summary and show the contents.

## Tables, lists and grids

The same rules hold on GlassCase, LightKey and jayspudvilas.com. A shared
block in each site's `css/style.css` does the work, so a new table or list
needs no styles of its own.

- **Two widths.** Anything made of running text (paragraphs, label-and-value
  tables, step lists, logs, version histories, boxes that hold only text) is
  the reading width, `--measure` (43rem), so its lines stop where its text
  stops and every right edge lines up. Things set side by side (card grids,
  two-column references, wide data tables, diagrams) use the full width of
  their column. Legal pages put "On this page" beside a reading-width column.
- **One construction.** A heavy rule opens a list or table and means only
  that: "a list starts here". A light rule sits under every row. Prose
  sections and feature blocks get no opening rule. Colour does not replace
  the rule: a special item is marked with its pill, not a coloured rule.
- **One label column.** Every label-and-value list uses `--kv-label` (180px).
  On phones the label sits above the value.
- **One measure, in rem.** `--measure` is in rem, not ch, so a paragraph and
  a table beside it end at the same edge whatever their type size. Relaxed
  reading narrows it so no line passes 80 characters (WCAG 1.4.8).
- **Check.** `node scripts/check-widths.js` opens every page with its folds
  open, at desktop and phone widths, and lists any table, list or grid that
  ends short of its column without stopping at the reading width, any ruled
  row shorter than its list, and any ruled list or text box whose lines run
  well past its text.

## Footer and logs

- **Footer.** The same on all three sites: contact block; then three short
  columns (Site = the header's pages; More = Glossary, Corrections, Use,
  Privacy & Legal, Cookie settings; Elsewhere = social links, or Pathways on
  LightKey); then the three-sites strip with "Back to top"; then the legal
  lines. Keep each column to six links or fewer. On phones the mark is hidden
  and the columns sit two across.
- **Logs.** Corrections and version histories are one row per item: the date
  (or version) as the label, a one-line summary, and the detail folded under
  "Show the N fixes". A link to a row opens its fold (js/folds.js).
- **Legal pages.** Each numbered section folds behind its heading and runs
  the full width of the page, like the "At a glance" box above it.
