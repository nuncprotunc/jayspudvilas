# Jay Spudvilas

**Fairness by Design.**

Personal site of Jay Spudvilas — administrative law and governance practitioner, founder of [GlassCase](https://glasscase.org) and [LightKey](https://lightkey.org), University of Melbourne JD (2026–2028). This repository contains the source for [jayspudvilas.com](https://jayspudvilas.com).

## What's here

- `index.html` — Homepage
- `/education/` — Teaching Achievements; `/education/curriculum/` — Curriculum Design; `/education/methods/` — Measures, Methods and Sources
- `/work/`, `/cv/` — Selected work and CV; `/_cv/` — the source of the CV PDF (kept off the published site)
- `/work/court-observation/` — Court Observation Tool: fill-in templates that save in the browser's local storage (`/js/court-observation.js`), a worked example and a courts guide. `/_court-observation/` builds the template PDFs (`build.js`) and the guide PDF for Zenodo (`build-guide.js`)
- `/glossary/` — Glossary of terms and abbreviations
- `/css/style.css` — The "Overprint" design system: one stylesheet for every page (light and Midnight dark themes)
- `/js/components.js` — Shared header, footer and the mark; theme and Relaxed reading toggles
- `/js/consent-gate.js`, `/data/` — Analytics consent gate and data
- `/legal/` — Use, Privacy & Legal
- `/fonts/`, `/badges/`, `/new-logos/` — Self-hosted fonts, badges and the mark
- `/scripts/` — Check scripts (see WORKFLOW.md)
- `versions.json` — Current versions and DOIs of GlassCase, LightKey and Court Observation Tool work (see below)
- `portrait.jpg`, `portrait.png`, `favicon.svg`, `og-image.png` — Identity assets
- `404.html`, `sitemap.xml`, `robots.txt`, `_layouts/` — Site infrastructure
- `WORKFLOW.md` — Internal build notes

## Versions and DOIs

`versions.json` lists the current version and Zenodo DOI of every GlassCase and LightKey tool, paper and pathway, and of the Court Observation Tool. The master copy is [glasscase.org/versions.json](https://glasscase.org/versions.json), and each of the three sites keeps an identical copy. `python3 scripts/check-versions.py` checks every page, PDF and DOI on the site against it. Every DOI on the site is the Zenodo "all versions" DOI, which always opens the latest deposit.

## License

Code: MIT (see [LICENSE](LICENSE)). Content: CC BY 4.0, except the Court Observation Tool, which is CC BY-NC-SA 4.0 (see [LICENSE-CONTENT.md](LICENSE-CONTENT.md)). Personal photographs and material owned by others are excluded — see LICENSE-CONTENT.md.

## Author

Jay Spudvilas (Jayden Spudvilas-Powell) — ORCID [0009-0000-0945-0380](https://orcid.org/0009-0000-0945-0380)

Jay decides what work is done, approves what goes live and is responsible for what this site says. AI tools, including Claude by Anthropic, help build, check and update the site at Jay's direction. See [How I use AI](https://jayspudvilas.com/legal/#ai).

Commits that Claude pushed between 30 November and 24 December 2026 list Claude as the author. That was the default setting of the workspace they were pushed from. It shows which tool made the commit, not who directed or approved the work. Since then the author is Jay and the commit says "Assisted-by: Claude".
