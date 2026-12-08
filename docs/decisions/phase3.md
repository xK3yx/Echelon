# Phase 3 decision log

Decisions taken while building Phase 3: the star chart, Routes in, and Find openings (PR #4). R1 to R11 were pre-flight clarifications of the plan and are left out here. Each line gives the decision, the reason, and the commit where it landed.

- **R12** — Apprenticeship years are null, so no duration is shown. Why: the RAPIDS crosswalk has no programme hours, and nothing may be invented. (87a9fbb, ebabc90)
- **R13** — Routes gains a `distribution` field with every education level that has a share above zero, for the expanded view. `levels` stays the headline. Why: the spec keeps shares under 10% in the expanded view. (54cf929)
- **R14** — The job-site link check fails a site on a DNS or connection error, a timeout, a 404/410, or a 5xx. A 401/403/429/999 counts as reachable, with a warning. Why: LinkedIn, Indeed and others block bots, which would cause false failures. (f100e6c)
- **R15** — Search titles are ranked with My Next Move's titles first, then Job Titles by word overlap with the occupation. Why: Sample of Reported Titles is alphabetical (Electricians came out as "Control Electrician"), and some careers have no sample titles. (d25644b)
- **R16** — General job boards come after the family-specific and remote sites. Why: the spec says "international and remote-friendly sites first, then the big general boards". (d25644b)
- **R17** — The link check retries with GET when HEAD raises. Why: without the retry, the weekly job reports false failures. (d25644b)
- **R18** — Added an edge colour, `#5b6e8f`, for control outlines. Why: the rule and ring colours fail WCAG 1.4.11's 3:1 contrast for non-text elements. (7f18d10)
- **R19** — Small caps were synthesised by the browser. Why: the self-hosted EB Garamond subset has no real small caps. Superseded by R33. (7f18d10)
- **R20** — The focused list row keeps a 3 px coral left edge. Why: it is in the approved mockup and direction contract, which override the generic one-sided-bar rule. (96da081)
- **R21** — The chart maps ring positions into [0.08, 1] of the radius, with a 13 px minimum. Why: the engine puts the brightest Strong career at ring 0.0, exactly on the "You" pole. (64b124e)
- **R22** — The compact label policy follows the layout (a `compact` prop, below 768 px), not the chart size. Why: the chart is sized differently on each surface, and the contract's breakpoint is 768. (ecd4a1c)
- **R23** — The re-settle tween is keyed on ring and angle, not pixels. The click layer is painted in star order. Why: a resize must not restart the motion, and the brightest visible star should win the click. (ecd4a1c)
- **R24** — Previous and Next still work when the focused career is a reserve. The list star scale matches the chart. Why: without it, keyboard navigation dead-ends. (4b6da96)
- **R25** — With no education data, Routes still shows the apprenticeship and training lines. Why: they are data-backed, and the spec only forbids hiding the section silently. (c7ed185)
- **R26** — The share page drops the per-gap course-length totals. The gate sentence's job-zone fallback uses O*NET's job-zone education wording. Why: no invented durations, and "needs a Considerable preparation needed" did not read. (8da9bc4, 5c50552)
- **R27** — The PDF keeps LinkedIn Learning course links and excludes only job-site links. Why: the spec excludes Find openings from the PDF, not courses. (9225472)
- **R28** — Every education phrase in the gate sentence carries its own article ("a bachelor's degree"). Why: bare bucket labels read wrongly after "needs". (9225472, e6cd1a0)
- **R29** — Apprenticeship titles are cleaned before taking the top 3:
  - drop titles with military specialty codes and "(Mil Only)";
  - strip "(Nof)";
  - merge case-only and comma-reversed duplicates.

  Why: these are raw RAPIDS artefacts that read as errors to a civilian. Crosswalk mappings stay as they are. (c52706b, 170f335)
- **R30** — The gate sentence names the most common education level above the person's own (shares of 10% or more first). Otherwise it falls back to the job-zone phrase. Why: the gate fires on job zone, so naming the person's own level contradicted itself. (acf0b77)
- **R31** — `OpeningSite` gains `general`, and the UI shows the general boards as a final group. Why: grouping by scope in the UI had undone R16. (a6cbb8a)
- **R32** — The merge commit e47eff6 stays as it is. Why: it came from merging the plan branch as instructed, and rewriting history was not worth one non-conventional subject. (none)
- **R33** — Labels use real uppercase with letter spacing instead of synthesised small caps, and rim labels are kept from overlapping. Why: the owner's request. Known cost: the chart is cramped at 360 px (smaller rings, and the focus label sits tight to a rim label). (3ddffc0, 3b9aa1c)
