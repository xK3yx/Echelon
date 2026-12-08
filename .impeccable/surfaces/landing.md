---
version: 1
slug: "landing"
primary_target: "frontend/src/app/page.tsx"
related_targets: ["frontend/src/data/sample-result.json", "backend/scripts/make_sample_result.py"]
---

# Landing

**Mode: Persuade.** A first-time visitor decides to start. Full commitment inside the world; no generic hero.

World, palette, type, chart discipline, coral rules and motion budget: see `.impeccable/surfaces/results.md`, section "World contract". Nothing here overrides it.

## Direction contract

THESIS: The landing page proves the idea by showing it: a live star chart drawn from a labelled sample profile is the hero, with the promise in one line beside it. It refuses the category default of a headline, three feature tiles and a stock illustration.

OWN-WORLD: As `results.md` "World contract": night ground `#0e1f3a`, white and silver stars, ring strokes `#3c5278`, EB Garamond tracked uppercase and italic tier names, Hanken Grotesk reading text. Coral appears only on the sample's focused star (the chart's own focus state). "Start" is a white-filled button with ground text, never coral.

STORY: In seconds the visitor sees a real sky of careers placed by data, understands that Echelon shows where they could thrive and why, believes it because the chart is labelled and evidenced, and presses "Start" to build their own.

FIRST VIEWPORT: At 1280×800 and at 390×844 the one-line promise (EB Garamond 600, white, 40–56 px desktop, 32 px phone), a one-sentence explanation in Hanken Grotesk, and a working "Start" link to `/profile` are all visible without scrolling. Desktop: promise and Start in the left third, the sample chart filling the right two thirds at full plate scale. Phone: promise and Start first, the chart directly below (it may run past the fold; Start may not). The chart carries the label "Sample profile: <persona one-liner>" in Secondary text directly under it.

FORM: The results plate reused as a hero, direction B; seed: none (pinned) — "Landing (Persuade): the promise in one line, a working "Start" action in the first viewport, and a live chart drawn from a labelled sample profile so the idea is visible before any input." (spec, Phase 3 surfaces).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Surface strategy

- Audience: students/fresh grads and career switchers, equally (PRODUCT.md). Both arrive unsure.
- Proof: the sample chart is the only proof. It is labelled as a sample. No testimonials, usage counts or outcome numbers (none exist; none may be invented).
- Data: `frontend/src/data/sample-result.json`, generated from a labelled sample persona by `backend/scripts/make_sample_result.py` (Task 9). The chart draws it with the same `StarChart` component and rules as Results.
- Motion: the one motion is the sample sky turning into place (−12° → 0°, 1.2 s, tiers brightening); off under reduced motion.
- Below the fold (optional, quiet): how it works in three plain sentences (profile, sky, evidence) and the O*NET attribution. No feature-tile grid.
- Copy is plain: no hype, no "AI-powered". The AI only explains; the data places.
