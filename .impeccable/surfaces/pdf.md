---
version: 1
slug: "pdf"
primary_target: "backend/templates/report.html"
related_targets: ["backend/app/routers/export.py"]
---

# PDF export

**Mode: Read.** A printable record of the results on a light paper ground, in the same world.

World rules (type, chart discipline, Routes rules, what coral may mark): see `.impeccable/surfaces/results.md`, section "World contract". This brief only sets the paper adaptation; the screen palette's ground does not apply to paper.

## Direction contract

THESIS: The star chart printed as a plate on paper: the same rings, sectors and stars, inked on white, followed by each career's evidence and Routes in. It refuses the default of a coloured dashboard screenshot.

OWN-WORLD: Paper ground `#ffffff` (no cream). Ink `#0e1f3a` (the night ground becomes the ink; 16.5:1) for text, titles and stars. Secondary ink `#4a5b78` (6.9:1) for meta and fine print. Ring strokes and constellation lines `#8494ad` (3.1:1). Hairline rules `#c9d2de` (decorative only). No coral anywhere in the PDF: there is no focus or steering on paper, and coral on white is 2.3:1. EB Garamond and Hanken Grotesk embedded from local font files via `@font-face` (no network fetch at render), same roles as on screen.

STORY: A reader sees the sky as a static plate, then reads each shown career's tier, evidence and Routes in, with the data's source and the US-data footer.

FIRST VIEWPORT: Page 1 (A4): wordmark "Echelon" in EB Garamond tracked uppercase, the date in Secondary ink, then the chart drawn server-side as inline SVG from `ring` and `angle` (same geometry as `polar()`), rings labelled in italic serif, sectors named in tracked uppercase; then the careers begin, grouped by tier.

FORM: Print plate plus typeset entries; seed: none (pinned) — "The PDF is printable, with a light ground for paper." (spec, Phase 3 surfaces).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Surface strategy

- Routes per career, typeset as on screen (step names tracked uppercase, level names italic), with source labels and the footer "Based on US data (O*NET). Degree names and routes differ by country."
- Find openings is excluded: no job-site names or URLs (Task 10 tests "no linkedin.com").
- Chart discipline holds on paper: stars sized (2.5–7 px) and toned by fit, nothing unlabelled, no fit numbers. Dismissed and reserve careers are not drawn.
- Static; no motion.
- Keep the `.impeccable/config.json` tiny-text ignore for this file (print sizes in pt are deliberate); body stays ≥ 9.5 pt.
