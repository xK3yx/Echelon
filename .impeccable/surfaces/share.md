---
version: 1
slug: "share"
primary_target: "frontend/src/app/r/[id]/page.tsx"
related_targets: []
---

# Share page (`/r/[id]`)

**Mode: Read.** Someone the person shared with (or the person on another device) understands the results without being able to change them.

World, palette, type, chart discipline, coral rules, Routes/Openings rules and motion budget: see `.impeccable/surfaces/results.md`, section "World contract". The PDF has its own brief: `.impeccable/surfaces/pdf.md`.

## Direction contract

THESIS: The same sky, read-only: the chart and its list equivalent with each career's evidence and Routes in, so a reader sees what the person saw without the controls. It refuses the default of a flattened plain-text summary.

OWN-WORLD: As `results.md` "World contract". Coral appears only on the chart's focused star and the list's focused row (keyboard browsing); there are no steer buttons, so no coral buttons.

STORY: The reader sees the sky, steps through careers in fit order, reads each career's evidence and Routes in, can open Find openings for one, and understands where the data comes from.

FIRST VIEWPORT: The same header as Results (wordmark left), a line saying these are shared results, then the chart with the list beneath it (or beside it on desktop, as on Results with a read-only evidence panel). No Share, steering, dismissed list or Vantage controls.

FORM: Read-only results plate; seed: none (pinned) — "Share page (`/r/[id]`) and PDF export in the same world." (spec, Phase 3 surfaces).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Surface strategy

- Shows: chart + list + evidence + Routes per career. No steering, no Vantage, no dismissed careers, no reserve search.
- R9: the share page includes Find openings, collapsed, as well as Routes. (The PDF excludes openings.)
- Routes and Find openings follow `results.md` "Routes in and Find openings" in full, including the footer and source labels.
- Motion: the sky turning into place on load (as Results); no re-settle. Off under reduced motion. Disclosures do not animate.
- Chart accessibility (R6) and the list's full equivalence apply as on Results.
- No id on this page unlocks an owner endpoint (existing rule).
