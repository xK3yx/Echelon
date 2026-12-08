---
name: Echelon
description: A career recommender drawn as a night star chart, where the person is the pole and every star sits where the engine placed it.
colors:
  ground: "#0e1f3a"
  panel: "#0b1930"
  rule: "#2a3d5e"
  ringline: "#3c5278"
  edge: "#5b6e8f"
  ink-2: "#aab6c8"
  ink: "#dce3ec"
  white: "#ffffff"
  coral: "#ff8a70"
typography:
  heading:
    fontFamily: "EB Garamond, Georgia, serif"
    fontSize: "2.5rem"
    fontWeight: 600
    lineHeight: 1.15
  tier-name:
    fontFamily: "EB Garamond, Georgia, serif"
    fontStyle: italic
    fontWeight: 400
  label:
    fontFamily: "EB Garamond, Georgia, serif"
    fontSize: "13px"
    fontWeight: 400
    letterSpacing: "0.08em"
  body:
    fontFamily: "Hanken Grotesk, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  sm: "2px"
spacing:
  hit-target: "44px"
  header: "64px"
  panel-width: "360px"
components:
  button-default:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ground}"
    rounded: "{rounded.sm}"
    height: "44px"
    padding: "12px 16px"
  button-steer:
    backgroundColor: "{colors.coral}"
    textColor: "{colors.ground}"
    rounded: "{rounded.sm}"
    height: "44px"
    padding: "12px 16px"
  button-outline:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    height: "44px"
    padding: "12px 16px"
---

# Design System: Echelon

## Overview

**Creative North Star: "The Atlas Plate"**

Results are drawn as a real atlas plate. The person is the pole, three measured rings are the tiers, eight sectors are the career families, and each career is a star placed exactly where the engine put it. The frontend never re-ranks, jitters or re-spaces a star. The system refuses the category default, a ranked stack of match-percentage cards. Structure comes from hairlines and type; there are no shadows, gradients, glass or rounded cards.

The feel is quiet and exact: one fixed night palette, a serif for the atlas voice and a grotesque for reading. There is no light mode (`next-themes` was removed); the palette was chosen for the chart and is the same everywhere on screen. Print is the single exception (see Colors, "The Paper Exception").

**Key Characteristics:**
- One fixed night palette, one coral, used almost nowhere.
- Nothing unlabelled; no numbers on screen unless they are evidence.
- A list view that is the full accessible equivalent of the chart.
- One motion per surface, all off under `prefers-reduced-motion`.
- Rectangular: nothing rounder than 2 px except circles.

## Colors

A deep navy ground with silver and white stars, hairline structure, and a single coral. Values live in `frontend/src/lib/tokens.ts` (the one source; Tailwind reads it).

### Primary
- **Star White** (#ffffff): headings, career titles, bold evidence terms, the strongest stars, focus rings, the filled default button.

### Secondary
- **Focus Coral** (#ff8a70): see The Coral Rule. 7.2:1 on ground; text placed on coral is ground.

### Neutral
- **Night Ground** (#0e1f3a): page background on every screen surface.
- **Panel Night** (#0b1930): evidence panel, sticky phone bar, popovers, Vantage sheet.
- **Hairline Rule** (#2a3d5e): 1 px dividers between regions and rows, sector lines. Decorative only; never the sole boundary of a control.
- **Ring Stroke** (#3c5278): tier rings and constellation lines (dashed `3 4`). Decorative and always paired with a text label.
- **Control Edge** (#5b6e8f): outline of buttons, inputs and toggles. 3.2:1 on ground, meeting the 3:1 UI-boundary rule.
- **Secondary Silver** (#aab6c8): meta lines, codes, family names, fine print, placeholders (8.0:1 on ground).
- **Reading Silver** (#dce3ec): reading text, links, unfocused stars (12.7:1 on ground).

### Named Rules
**The Coral Rule.** Coral marks exactly two things: the career in focus (its star and halo, its label, the focused list row's 3 px left edge, its tier kicker) and the person's own steering action (the single filled "More like this" button, `variant="steer"`). Never links, headings, tabs, the landing "Start", the phone bar's "Open", errors, rings, Routes, Openings, Vantage or the PDF. A test greps the frontend for coral classes against an allowlist.

**The AA Rule.** Every text pair meets WCAG AA (4.5:1, or 3:1 at 24 px and up). No other colours appear on screen. Errors are said in words with an icon and `role="alert"`, not coloured.

**The Focus Ring Rule.** Keyboard focus is a 2 px white outline offset 2 px. Never coral: coral marks a career, not a keyboard position.

**The Paper Exception.** The PDF alone uses a light ground, because it is printed: paper `#ffffff`, ink `#0e1f3a`, secondary ink `#4a5b78`, ring and constellation strokes `#8494ad`, hairlines `#c9d2de`, no coral, fonts embedded locally. Same rings, sectors, labels and type roles. Find openings is excluded from the PDF.

## Typography

**Display Font:** EB Garamond (Georgia fallback), self-hosted via `next/font/google` at build; no runtime Google request.
**Body Font:** Hanken Grotesk (system-ui fallback), self-hosted the same way.

**Character:** An atlas serif for naming and a plain grotesque for reading. Two faces only.

### Hierarchy
- **Heading** (EB Garamond 600, 34 px phone / 40 px desktop, white): page headings and the career title in the panel; section heads at 24 px.
- **Tier name** (EB Garamond italic 400): Strong fit, Stretch, Wildcard, and Routes level names. Always italic.
- **Label** (EB Garamond real uppercase, 12 px minimum, 0.1em tracking): sector names on the rim (12 px), Routes ladder step names and other label headings (14-15 px). EB Garamond has no true small caps and the browser would fake them, so labels are plain `uppercase` text, set smaller and tracked 0.08-0.12em. The wordmark "Echelon" is uppercase at 20 px, 0.12em.
- **Body** (Hanken Grotesk 400, 15 px / 1.5 in the panel, 16 px on reading pages): reading text, buttons (14 px, 700), inputs, list rows, evidence lines, Vantage. Meta lines 13 px.

### Named Rules
**The Tracked-Capitals Voice Rule.** Tracked uppercase serif is the label voice. No synthesised small caps, no tracked all-caps sans labels, no third face, nothing below 12 px (rim labels 12 px).

**The Tabular Rule.** Numbers that line up ("1 of 8") use tabular figures.

## Layout

Results at desktop (1280 x 800): a 64 px header (wordmark left, Chart/List toggle and Share right), then a two-column grid. The chart fills the left column with the pole at its centre; a 360 px evidence panel on Panel Night with a left hairline holds the focused career, with "More like this" and "Not for me" at its foot. The Chart/List state lives in the URL (`?view=list`).

Below 768 px the chart (square, full width) sits above the list, with a sticky bottom bar on Panel Night: "Ask Vantage" (outline) and "Open <career>" (white fill). The layout works at 360 px with no horizontal scroll. Touch targets are at least 44 x 44 px (buttons are `h-11`). The body adds `env(safe-area-inset-left/right)` padding, the sticky bar and skip links respect the top, bottom and left insets, and an open Vantage panel subtracts the left inset from its width.

Regions are divided by hairlines, never by boxed or nested cards.

## Elevation & Depth

Flat. There are no shadows and no gradients. Depth is conveyed by two grounds (Night Ground and the darker Panel Night) separated by a 1 px Hairline Rule. The only emphasis devices are tone (white over silver) and, for the focused career, coral.

## Shapes

Rectangular. Every radius token (`sm` to `2xl`) resolves to 2 px; only circles (stars, rings, the pole) are round. The chart's own geometry: ring boundaries at 0.335, 0.665 and 1.0 of the engine's `ring` range for Strong fit, Stretch and Wildcard, mapped through the pole rule (the `ring` range is laid out from `POLE` = 0.08 of the radius, at least 13 px, out to the rim, so the brightest Strong career sits clear of "You"); star radius 2.5 to 7 px, linear in fit; star opacity 0.45 to 1.0, linear in fit.

## Components

### Buttons
- **Shape:** rectangular (2 px), 44 px high, 12 x 16 px padding, Hanken Grotesk 14 px bold.
- **Default:** white fill, ground text. "Start", "Open <career>".
- **Steer:** coral fill, ground text. Only "More like this"; one per screen.
- **Outline:** transparent, 1 px Control Edge, Reading Silver text. "Not for me", "Restore", "Ask Vantage". Hover adds Panel Night fill and white text.
- Destructive is also outline: errors are words, not colour.

### Inputs / Fields
- Transparent on ground, 1 px Control Edge, Reading Silver text, Secondary Silver placeholder, white focus ring.

### Links
- Reading Silver with an underline; hover to white. Never coral.

### The Star Chart (signature component)
The person is the pole, labelled "You". Three rings are the tier boundaries, labelled in italic serif. Eight sectors are the career families, divided by hairline lines from the pole and named in tracked uppercase on the rim. Position comes from `ring` and `angle` as the API returns them (0 deg at 12 o'clock, clockwise), with `ring` mapped linearly into [`POLE`, 1] of the radius (`POLE` 0.08, 13 px minimum) so that ring 0 sits just off the pole; the ring boundaries are drawn through the same map. Star size and brightness come from `fit`, which is itself never printed. Constellation lines come only from the API's `constellations`, dashed in Ring Stroke. Dismissed and reserve careers are not drawn. Every ring, sector and star is named: at desktop each shown star carries its title; below 768 px the chart labels the focused star and the Strong stars, and the list beneath names the rest.

**No numbers on screen unless they are evidence.** Never shown: fit, components, confidence, ring, angle. Allowed: the O*NET code, the "n of N" step position ("1 of 8"), the count in "N careers in your sky", and Routes shares and years with their source label. No week counts or invented durations anywhere.

### The List (accessible equivalent)
The list view is the full equivalent of the chart for keyboard and screen readers: "N careers in your sky, brightest first", grouped by tier (italic serif heads), each row a star marker sized by fit, the title, one line of evidence and the family. The focused row has a 3 px coral left edge. Then Show more with reserve search per tier, and Dismissed with Restore. The chart itself is a `role="group"` wrapper (`tabIndex=0`, `aria-roledescription="star chart"`) around an `role="img"` SVG with a label, title and description. Arrow keys step in fit order, Home and End jump to brightest and faintest, and a polite live region announces "<title>, <tier>, <family>". Stars are `aria-hidden`.

### Evidence Panel
Tier kicker (italic serif), title, O*NET code and family, evidence lines, "n of N" stepping, steering buttons, and a link to the detail page. For Routes it holds only the headline ("Usually: Bachelor's · Master's") and a "Routes in" link.

### Routes in and Find openings
Both live on the career detail page and the share page (Find openings collapsed there); the PDF carries Routes only. They are never coral, never drawn on the chart and never badges on list rows. Only data-backed lines or fixed sentences appear: never universities or programmes. Every number names its source ("O*NET, US data" or "US programmes"). Ladder step names are tracked uppercase serif, level names italic serif, all else Hanken Grotesk, links Reading Silver with underline. Every Routes section ends with: "Based on US data (O*NET). Degree names and routes differ by country." Find openings is links only, `target="_blank"` with `rel="noopener noreferrer"`, and nothing about the person is sent. Neither section animates open or closed.

### Motion
One purposeful motion per surface, all removed under `prefers-reduced-motion: reduce` (final values render with no transition).
- **Results:** the sky settling. On mount the sky rotates from -12 deg to 0 over 1.2 s while stars brighten in tier order; when steering changes the careers, the same motion runs as a 600 ms position and opacity transition. View toggle, stepping, panel content and Show more are instant.
- **Landing:** the sample sky turning into place (same -12 deg, 1.2 s).
- **Profile:** the forming sky; one star fades in (400 ms or less) as each step completes. Its stars are decorative, hidden from assistive tech, and the sky is labelled once as a whole.
- **Share:** the sky turning into place on load; no re-settle.
- **Detail and PDF:** none.
Loading spinners stop turning under reduced motion and stay as static icons beside their text.

## Do's and Don'ts

### Do:
- **Do** take colours from `frontend/src/lib/tokens.ts` and keep text pairs at 4.5:1 or better.
- **Do** place every star from `ring` and `angle` as returned, and size it from `fit`.
- **Do** name every ring, sector and star; give the list full parity with the chart.
- **Do** label each Routes number with its source and end each Routes section with the US-data footer.
- **Do** respect `prefers-reduced-motion` for every transition.
- **Do** keep 44 px touch targets and check 360 px and the safe-area insets.

### Don't:
- **Don't** use coral for anything but the focused career and the steer button.
- **Don't** print fit, components, confidence, ring or angle, or any week count or invented duration.
- **Don't** add shadows, gradients, glass, rounded cards, nested cards or a light mode.
- **Don't** put Routes or Openings on the chart or list rows, or name universities or programmes.
- **Don't** add a third typeface or tracked all-caps sans labels.
- **Don't** colour errors; say them in words with `role="alert"`.
- **Don't** carry the night ground into the PDF; print uses the paper palette.
