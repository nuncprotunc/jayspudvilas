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
- Add every new page to `sitemap.xml`.
- Before pushing a page change, run `node scripts/check-pills.js`. It serves the site locally, checks every pill on every page in the sitemap at desktop and phone widths, and fails if any label sits more than 0.25px off centre.


## The PDF CV

`/cv/jayden-spudvilas-powell-cv.pdf` is built from `_cv/cv.html` (the underscore keeps that folder off the published site).

- Edit `_cv/cv.html`, then run `node _cv/build.js`. It prints the page to A4 with Chrome and reports the page count; the CV is designed for two pages.
- When an entry changes, change it on `/cv/` and in `_cv/cv.html` in the same commit, and check `/work/` and the home page for the same item.
