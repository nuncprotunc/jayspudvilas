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

- **Full width.** Every table, list, card grid and reference list fills the
  full width of the column it sits in. Never give one its own `max-width`.
- **One construction.** A heavy rule opens a list or table and means only
  that: "a list starts here". A light rule sits under every row. Prose
  sections and feature blocks get no opening rule. Colour does not replace
  the rule: a special item is marked with its pill, not a coloured rule.
- **One label column.** Every label-and-value list uses `--kv-label` (180px).
  On phones the label sits above the value.
- **Text reaches the edge.** Text inside a table, box, fold or legal section
  runs to the right edge of its row or box. Never shrink a table or box to fit
  its text, and never hold text back inside one. Only standalone intro
  paragraphs keep the reading measure (`--measure`).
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
  Privacy & Legal, Cookie settings; Elsewhere = social links, or Pathways on
  LightKey); then the three-sites strip with "Back to top"; then the legal
  lines. Keep each column to six links or fewer. On phones the mark is hidden
  and the columns sit two across.
- **Logs.** Corrections and version histories are one row per item: the date
  (or version) as the label, a one-line summary, and the detail folded under
  "Show the N fixes". A link to a row opens its fold (js/folds.js).
- **Legal pages.** Each numbered section folds behind its heading and runs
  the full width of the page, like the "At a glance" box above it.

## Privacy notice and practice

The legal page must describe what the site actually does. Check both together whenever either changes.

- **Before consent:** no third-party request, no cookie and nothing in browser storage. Settings are saved only when someone picks one.
- **Analytics:** `js/consent-gate.js` sets Google consent mode (ad storage, ad user data and ad personalisation denied) and `allow_google_signals: false`, `allow_ad_personalization_signals: false`. Keep them.
- **Google Analytics admin** (checked 7 Dec 2026): Google signals off, no Google Ads links, enhanced measurement on (page views, scrolls, outbound clicks, site search, form interactions, video, file downloads). If a setting changes, update the legal page's Google Analytics row and retention sentence the same day.
- **Typed text never goes in the address.** Search and filter boxes may put a chosen filter (a letter, a type, a state) in the address, never the words someone types: Google Analytics records page addresses.
- **Privacy Act coverage** (last reviewed 7 Dec 2026): the legal page gives a dated view that the Act does not cover the site, on two separate grounds. Review each on its own facts: (a) the site is not run in the course of a business (section 7B(1)). This is a question of substance: selling nothing does not settle it, and a site that is also a professional portfolio or a public project may be part of a business; (b) if it is a business, the person who runs it is a small business operator (section 6D). This turns on that person's annual turnover from all the business they carry on, not on what the site earns, and on the exceptions in sections 6D and 6E. Review each December, and before any of these: selling anything or taking payment; income, clients or staff tied to the project; turnover nearing $3 million; collecting health information; giving or getting personal information in return for a benefit (lists, sponsorship, data sharing); a government contract; a change to the small-business exemption (check the OAIC small business page). Change the date in the notice at each review. The commitments in the notice hold whatever the answer.
- **Analytics review** (each December, with the Privacy Act review): Google Analytics 4 is the only analytics service; Ahrefs was removed on 8 December 2026. Check the GA4 property still matches the legal page: event and user data retention 2 months, reset user data on new activity off, Google signals off, granular location and device data off, ads personalisation off, account data-sharing options off, and enhanced measurement limited to page views and file downloads. `js/consent-gate.js` also sets `allow_google_signals: false`, `allow_ad_personalization_signals: false` and a 60-day `cookie_expires`. Change the `SETUP` date only if the analytics expand (a new service, more data, a new purpose or longer retention); reductions keep earlier acceptances valid.
- **Email retention:** the notice promises up to 24 months, longer only where work together or the law needs it, and deletion on request unless a record must be kept. Keep practice to that.
- **Storage:** list every key the site writes in the legal page's "Settings in your browser" row.

## Accessibility statement and practice

The accessibility statement on the legal page is a claim about the site as tested, with dates. Keep it true.

- **Before publishing a change:** run `node scripts/check-a11y.js` (every page, both themes, desktop and phone, folds closed and open; on a Level AAA site it also checks that Relaxed reading keeps lines to 80 characters). For a small change, pass the changed pages, such as `node scripts/check-a11y.js /legal/`.
- **Once a year, and after a major change:** repeat the hand checks the statement lists, then update both dates in the paragraph that begins "This is a claim about the site as it was tested".
- **New outside services** (an embed, a widget, a font from elsewhere): test them before they go live, and say in the statement if they do not conform.

