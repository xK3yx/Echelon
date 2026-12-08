---
version: 1
slug: "results"
primary_target: "frontend/src/app/results/[id]/page.tsx"
related_targets: ["frontend/src/components/results/EvidencePanel.tsx", "frontend/src/components/results/ResultsList.tsx", "frontend/src/components/results/ViewToggle.tsx", "frontend/src/components/results/StepNav.tsx", "frontend/src/components/chart/StarChart.tsx", "frontend/src/components/chart/geometry.ts", "frontend/src/components/Vantage.tsx", "frontend/src/components/ui/button.tsx", "frontend/src/app/layout.tsx", "frontend/src/app/globals.css", "frontend/tailwind.config.ts", "frontend/src/lib/tokens.ts"]
---

# Results: the star chart

**Mode: Operate.** The person reads their sky, steps through careers, steers, and opens one. Scanability, keyboard parity and consistency outrank expression; the brand lives in the chart's precision.

This file holds the **direction contract for the whole Phase 3 world** (section "World contract" below). Every other surface brief (landing, profile, detail, share, pdf) points here instead of copying it. When a rule here and a surface brief disagree, this file wins on the world; the surface brief wins on that surface's strategy.

Sources: spec `docs/superpowers/specs/2026-12-05-echelon-rebuild-design.md` (Phase 3), addendum `docs/superpowers/specs/2026-12-07-echelon-routes-and-openings-addendum.md` ("Fit with the star-chart world"), boards in `docs/design/echelon-mockups/` (`Starchart`, `StarchartList`, `StarchartPhone`; reference, not code), `PRODUCT.md`.

## Direction contract

THESIS: Results are a real atlas plate: the person is the pole, tiers are measured rings, families are sectors, and every star sits exactly where the engine placed it. It refuses the category default, a ranked stack of match-percentage cards.

OWN-WORLD: Night ground `#0e1f3a`, panel `#0b1930`, hairline rules `#2a3d5e`, ring strokes `#3c5278`; white and silver stars; one coral `#ff8a70` for the career in focus and the person's own steering, nothing else. EB Garamond tracked uppercase on the rim, italic tier names, Hanken Grotesk for reading. No shadows, no gradients, no glass, no rounded cards: hairlines and type do the structure.

STORY: The person sees their whole sky at once, understands why the brightest star is brightest (evidence, not a score), steps through careers in fit order, says "more like this" or "not for me", watches the sky re-settle, and opens one career to read its routes in.

FIRST VIEWPORT: Desktop 1280×800 (board `Starchart`): 64 px header (wordmark "Echelon" in EB Garamond uppercase 20 px, 0.12em tracking, left; Chart/List toggle and Share right); below, a two-column grid: the chart fills the left column, centred, pole at its centre; a 360 px evidence panel on `#0b1930` with a left hairline holds the focused career (tier kicker in italic serif, title in EB Garamond 600 at 40 px white, code and family in 13 px secondary text, evidence lines, "n of N" with Previous/Next, then "More like this" (coral, filled) and "Not for me" pinned to the panel's foot). The primary action is "More like this" in the panel. Phone 390×844 (board `StarchartPhone`): chart above, list below, sticky bottom bar "Ask Vantage" / "Open <career>".

FORM: Polar star chart with a list equivalent and an evidence panel, direction B as drawn on the boards; seed: none (pinned) — "Visual direction B (polar star chart), with a list view and phone layout as drawn." (spec, section 6, decided by the owner).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

## World contract (binding on every surface)

### Palette (one fixed night palette; no light mode; `next-themes` removed)

| Role | Hex | Use | Contrast |
|---|---|---|---|
| Ground | `#0e1f3a` | page background everywhere on screen | — |
| Panel | `#0b1930` | evidence panel, sticky phone bar, popovers, Vantage sheet | — |
| Rules | `#2a3d5e` | 1 px hairlines between regions and rows; sector lines | decorative only (1.5:1), never the sole boundary of a control |
| Ring strokes | `#3c5278` | tier ring circles, constellation lines (dashed `3 4`) | 2.1:1; always paired with a text label, never the only carrier of meaning |
| Control edge | `#5b6e8f` | outline of buttons, inputs, toggles (taken from the boards' outline buttons) | 3.2:1 on ground, meets 3:1 for UI boundaries |
| Secondary text | `#aab6c8` | meta lines, codes, family names, fine print, placeholders | 8.0:1 ground, 8.6:1 panel |
| Text | `#dce3ec` | reading text, labels, unfocused stars' fill | 12.7:1 ground, 13.6:1 panel |
| Emphasis | `#ffffff` | headings, career titles, bold evidence terms, Strong-tier stars | 16.5:1 |
| Coral | `#ff8a70` | see "What coral may mark" | 7.2:1 on ground; text on coral is ground `#0e1f3a` (7.2:1) |

- Every text pair meets WCAG AA: 4.5:1, or 3:1 at 24 px and up. No other colours on screen. Errors and warnings are not coloured: they are said in words, in Text or Emphasis, with an icon and `role="alert"`.
- Star brightness steps use white/`#dce3ec` at reduced opacity on the ground; a star's opacity never drops below 0.45.
- Focus rings: 2 px Emphasis white outline, offset 2 px. Never coral (coral would mark a career, not a keyboard position).

### What coral may mark (exhaustive)

1. The career in focus: its star on the chart (fill, plus a thin halo ring) and that star's label; the focused row's 3 px left edge in the list; the evidence panel's tier kicker for that career (via the `focused` state only).
2. The person's own steering action: the button `variant="steer"` ("More like this"). "Not for me" and "Restore" are steering too but stay outline (Control edge + Text), as on the boards, so coral stays one filled control per screen.

Never coral: links, headings, the landing "Start" button, the phone bar's "Open <career>", tabs or toggles, selected chips in the profile flow, errors, charts' rings or lines, Routes, Openings, Vantage, the PDF. The coral grep test (R1, Task 5) enforces an allowlist: `variant="steer"`, the `focused` state, the chart's focused star (Task 6), the list's focused row (Task 7). Each task extends that same allowlist; nothing else may add coral.

### Type

- **EB Garamond** (via `next/font/google`, self-hosted at build, no runtime Google request): weights 400, 500, 600 and italic 400. Uses: wordmark (uppercase, 20 px, `0.12em`); page headings and career titles (600, white; 40 px panel title, 34–40 px page headings, 24 px section heads); tier names always italic (Strong fit, Stretch, Wildcard); chart labels and Routes ladder step names in real uppercase (`uppercase`, 12 px on the rim and 14-15 px elsewhere, `0.1em` tracking; never synthesised tracked uppercase); level names in Routes italic.
- **Hanken Grotesk** (`next/font/google`): 400, 500, 700. All reading text, buttons, inputs, list rows, evidence lines, Vantage. Body 15 px / 1.5 in the panel, 16 px on reading pages; meta 13 px; nothing on screen below 12 px (rim labels at 12 px uppercase minimum; the boards' 11 px is not shipped).
- Numbers in Hanken Grotesk use tabular figures where they line up ("1 of 8").
- No third face. No all-caps tracked sans labels: tracked uppercase serif is the label voice.

### Chart discipline

- The person is the pole, labelled "You".
- Three rings are the tier boundaries, labelled in italic EB Garamond: Strong fit, Stretch, Wildcard. They are drawn as a measured scale (concentric circles at the tier edges), not as decoration.
- The 8 sectors are the families, divided by Rules-colour lines from the pole, each named in tracked uppercase on the rim.
- Each star's position comes from `ring` and `angle` exactly as the API returns them (`polar(ring, angle, R)`, 0° at 12 o'clock, clockwise). The frontend never re-ranks, jitters or re-spaces stars.
- Star radius 2.5–7 px, linear in `fit`; brightness (opacity 0.45–1.0) from `fit` too. Fit itself is never printed.
- Constellation lines come only from `constellations`, dashed `3 4` in Ring strokes.
- Nothing unlabelled: every ring, sector and star has a name. At desktop every shown star carries its title label (left/right placement from `labelLayout`). Below 768 px, where labels would collide, the chart shows the focused star's label and the Strong labels; the list directly beneath names every star, so nothing is unnamed on the screen.
- Dismissed careers and reserves are not drawn.
- Carve-out: the profile flow's forming sky (`profile.md`) is not a chart of careers. Its stars are decorative progress marks, not placed by data: they are hidden from assistive tech and the sky is labelled once, as a whole ("Your sky is forming: 2 of 3 steps done").
- No numbers on screen unless they are evidence. Never shown: fit, components, confidence, ring, angle. Allowed: counts of evidence ("8 of 9 core skills transfer"), the O*NET code, "n of N" stepping position, and Routes shares/years with their source label.
- No week counts or invented durations anywhere (the boards' "about 2 months" / "about 6 months" are illustrative and must not ship).
- Accessibility (R6): a wrapper `div` with `role="group"`, `tabIndex={0}`, `aria-roledescription="star chart"` and the keyboard handler (←/→ previous/next in fit order, Home/End brightest/faintest) contains the SVG with `role="img"`, an `aria-label` summarising counts per tier, and `<title>`/`<desc>`. Stars are `aria-hidden`. A polite live region announces "<title>, <tier>, <family>". The list view is the full equivalent for keyboard and screen-reader users.

### Motion budget

One purposeful motion per surface; all of it is off under `prefers-reduced-motion: reduce` (positions and opacities render at their final values, no transition classes).

| Surface | The one motion | Everything else |
|---|---|---|
| Results | **The sky settling.** On mount the sky rotates −12° → 0° over 1.2 s and stars brighten in tier order (Strong, Stretch, Wildcard). When steering changes the careers, the same settling runs as a 600 ms position/opacity transition to the new places (R3). Mount and re-settle are one motion: the sky finding its place. | View toggle, stepping, panel content, Show more, dismissed list: instant. No hover lifts, no panel slides. |
| Landing | The sample sky turning into place (same −12° → 0°, 1.2 s, tier brightening). | Static. |
| Profile | The forming sky: one faint star fades in (≤ 400 ms opacity) as each step is completed. | Step changes are instant. |
| Detail | None. | Routes and Find openings open and close with no animation. |
| Share | The sky turning into place on load, as Results; no re-settle (no steering). | Routes and Find openings: no animation. |
| PDF | None (static print). | — |

Loading spinners are status, not motion: under reduced motion they become static text ("Loading…").

### Routes in and Find openings (in this world)

- Never coral; never drawn on the chart; nothing on list rows (no badges, no "degree needed" marks).
- The evidence panel holds only the Routes headline ("Usually: Bachelor's · Master's") and a "Routes in" link to the detail page. The full Routes and Find openings sections live on the detail page (and on the share page and, Routes only, the PDF).
- Only data-backed lines or the addendum's fixed sentences; never universities or programmes.
- Every number carries its source: "O*NET, US data" (shares, training lines) or "US programmes" (apprenticeship years).
- Footer on every Routes section: "Based on US data (O*NET). Degree names and routes differ by country."
- Ladder step names in EB Garamond tracked uppercase; level names in italic serif; everything else Hanken Grotesk. Links are Text colour with an underline. The gate reason line ("This usually needs a <bucket>; you've told us <your level>.") is Text, not coral.
- Openings: links only, `target="_blank"` with `rel="noopener noreferrer"`, nothing about the person sent anywhere. Excluded from the PDF; included on the share page (collapsed).
- No open/close animation.

### Component language

- Buttons: rectangular (radius ≤ 2 px), 14 px Hanken Grotesk 700, 12×16 px padding. `steer`: coral fill, ground text. Default/outline: transparent, 1 px Control edge, Text. Primary non-steer (e.g. "Start", "Open <career>"): white fill, ground text.
- Inputs: transparent on ground, 1 px Control edge, Text; placeholder in Secondary text.
- Regions are divided by 1 px Rules hairlines, never by boxed cards with shadows. No card nesting.
- Links: Text with underline; hover to white.
- Hit targets ≥ 44×44 px on touch layouts; works at 360 px with no horizontal scroll.

## Results surface strategy

- Audience and task: someone who just finished their profile, alone and reflective, deciding which directions are worth a closer look.
- Layout as in FIRST VIEWPORT. Chart/List toggle state lives in the URL (`?view=list`). `StepNav` starts at the brightest Strong career; Next from the last Strong goes to the first Stretch.
- List view (board `StarchartList`): heading "N careers in your sky, brightest first"; grouped by tier (italic serif tier heads); each row = star marker sized by fit, title (white), one line of evidence, family (Secondary). Focused row: coral left edge. Then "Show more" + reserve search per tier, then Dismissed with Restore.
- Evidence panel: tier (italic serif), O*NET code, family; skills that transfer, interest match, styles aligned, the gap (no duration); the explanation; More like this / Not for me; link to the detail view; Routes headline + "Routes in" link (Task 8, R7).
- Sparse-profile notice (existing copy) sits between the heading and the chart/list, as a plain Text paragraph with a hairline, not a coloured alert.
- Steering: on success the sky re-settles (600 ms, R3) and focus stays on the same career if still shown.
- Phone < 768 px: chart (square, full width) above the list; sticky bottom bar on Panel with "Ask Vantage" (outline) and "Open <career>" (white fill).
- Vantage: restyled into the world (Panel ground, Hanken Grotesk, Control edge inputs), behaviour unchanged; never coral.
- O*NET attribution line in Secondary text at the foot.

## Unresolved

- The exact phone label policy (focused + Strong labels on the chart) should be checked in the Task 11 finish review at 360 px.
