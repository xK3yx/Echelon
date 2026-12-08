---
version: 1
slug: "detail"
primary_target: "frontend/src/app/results/[id]/career/[code]/page.tsx"
related_targets: ["frontend/src/components/routes/RoutesSection.tsx", "frontend/src/components/routes/OpeningsSection.tsx", "frontend/src/components/results/EvidencePanel.tsx"]
---

# Career detail

**Mode: Read.** The person understands one career in full: why it fits, what is missing, how people get in, and where to look for work. Structure for comprehension, then make it worth staying in.

World, palette, type, coral rules, Routes/Openings rules and motion budget: see `.impeccable/surfaces/results.md`, section "World contract".

## Direction contract

THESIS: One career read like an atlas entry: a title, its place in the person's sky, then the evidence, the gap, the routes in and where to look, in that order. It refuses the default of a tabbed dashboard of widgets.

OWN-WORLD: As `results.md` "World contract": night ground, Hanken Grotesk reading text at 16 px / 1.6 in a ~68-character column, EB Garamond headings, Routes ladder step names in tracked uppercase and level names in italic serif, hairline rules between sections. No coral on this page except the steer button if steering is offered.

STORY: The person learns why this career fits (skills that transfer, interest match, styles aligned), what the gap is and its preparation level in plain words, the courses that close it, the usual routes in (levels, ladder, apprenticeship, training), and where to search; they can ask Vantage about this career.

FIRST VIEWPORT: A back link to the sky; the tier in italic serif, the title in EB Garamond 600 white at 40 px, the O*NET code and family in Secondary; then the evidence section beginning in a single reading column. On desktop a narrow right rail may hold the Routes headline and "Find openings" jump links; on phones everything is one column.

FORM: Long-form reading page with disclosure sections; seed: none (pinned) — "Career detail: the full evidence, gap, preparation level, course suggestions, and Vantage scoped to that career." (spec, Phase 3 surfaces).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## Surface strategy

- Order: full evidence; gap and preparation level (job-zone label in plain words); learning path with courses (restyled); **Routes in**; **Find openings** (collapsed); Vantage scoped to the career.
- Routes in follows `results.md` "Routes in and Find openings" exactly, in the addendum's order: usual level, ladder (foundation, fields, specialisations; research experience on the PhD step per R10), apprenticeship (titles, "about X–Y years in US programmes", the local-names sentence), training lines, licence note when true, the footer. Empty data shows "No education data for this career in O*NET." plus the footer.
- When the career is Stretch because the education gate blocked Strong (`routes_open`), Routes is open by default and starts with "This usually needs a <bucket>; you've told us <your level>." (R11 wording), in Text colour.
- Find openings: the 3 titles as chips, sites grouped International, Remote, Regional; each link "Search "<title>" on <site>" or "<site>: search there for "<title>"", `target="_blank" rel="noopener noreferrer"`. Collapsed by default.
- Disclosures (Routes, Openings) are native `<details>`/button + region with `aria-expanded`; no open/close animation. This surface has no motion at all.
- Course lengths may show only as the provider gives them; no total time to close a gap.
- Vantage gets the career's code (R4) so its Routes headline is in context; restyled, behaviour unchanged.
