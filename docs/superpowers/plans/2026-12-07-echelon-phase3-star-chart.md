# Echelon Phase 3: Star Chart Redesign, Routes In and Find Openings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild every Echelon surface in the chosen world (direction B, the polar star chart), and add "Routes in" (degrees, specialisations, apprenticeships, training, experience) and "Find openings" (job-site links) to every career.

**Architecture:**
- **Backend:** the snapshot builder gains five more O*NET files. New tables are loaded on start like the existing ones. Two deterministic endpoints (`/careers/{code}/routes`, `/careers/{code}/openings`) are served from them, and a curated `job_sites.yaml` drives openings.
- **Frontend:** the existing Next.js app and API stay. A token layer (Tailwind theme + `next/font`) carries the night palette and type. An SVG `StarChart` draws from the `ring`, `angle`, `fit` and `constellations` phase 2 already returns. Results, detail, landing, profile flow, share page, PDF and Vantage are rebuilt in the world.
- **Process:** Impeccable's new-work flow (direction contract → code-led build → detector → finish review → `DESIGN.md`).

**Tech Stack:** FastAPI, SQLAlchemy async, Alembic, Postgres; Next.js 14.2 (App Router), React 18, Tailwind 3, TanStack Query, `next/font`; Vitest + Testing Library (new, frontend); WeasyPrint (PDF).

**Specs:**
- `docs/superpowers/specs/2026-12-05-echelon-rebuild-design.md` (Phase 3 section)
- `docs/superpowers/specs/2026-12-06-echelon-phase2-scoring-addendum.md`
- `docs/superpowers/specs/2026-12-07-echelon-routes-and-openings-addendum.md`
- Mockups: `docs/design/echelon-mockups/` (`Starchart`, `StarchartList`, `StarchartPhone`)

## Global Constraints

- **Branch:** `feat/phase3-star-chart` from `main` (after PR #3 is merged); one PR into `main`. Commits by xK3yx, conventional commits (`style:` allowed), no AI trailers.
- **Palette** (one fixed night palette, no light mode, `next-themes` removed):

| Role | Value |
|---|---|
| Ground | `#0e1f3a` |
| Panel | `#0b1930` |
| Rules | `#2a3d5e` |
| Ring strokes | `#3c5278` |
| Secondary text | `#aab6c8` |
| Text | `#dce3ec` |
| Emphasis | white |
| Coral `#ff8a70` | only the career in focus and the person's own steering actions |

  Every text pair meets WCAG AA (4.5:1; 3:1 at 24 px+).
- **Type:** EB Garamond (small caps for chart labels, italic for tier names, headings) and Hanken Grotesk (reading text), self-hosted via `next/font/google`, so there's no runtime Google request.
- **Chart discipline:**
  - the person is the pole; the rings are the tier boundaries (Strong fit, Stretch, Wildcard), labelled;
  - the 8 sectors are the families, named on the rim;
  - star radius and brightness come from `fit`; position from `ring` and `angle` exactly as the API returns them;
  - constellation lines come from `constellations`;
  - nothing is unlabelled. No numbers on screen unless they're evidence (phase 2 rule: fit, components and confidence are never shown).
- **Motion:** one purposeful motion per surface, all of it off under `prefers-reduced-motion`.
- **No week counts or invented durations** anywhere (the existing guard and rules stay).
- **Routes:**
  - only data-backed lines or the fixed sentences in the addendum;
  - never universities or programmes;
  - the footer "Based on US data (O*NET). Degree names and routes differ by country." on every Routes section.
- **Openings:**
  - links only, `rel="noopener noreferrer"`, new tab, nothing sent;
  - excluded from the PDF, included on the share page.
- **Accessibility:**
  - the list view is the full equivalent of the chart for keyboard and screen readers;
  - Lighthouse accessibility ≥ 95 on landing, profile, results, detail and share;
  - works at 360 px.
- **Unchanged:** the backend scoring, tiers, steering and API shapes (only additions).
- **Routes and Openings in the world** (addendum, "Fit with the star-chart world"):
  - never coral and never drawn on the chart or the list rows;
  - every number labelled with its source ("O*NET, US data" / "US programmes");
  - the evidence panel shows only the headline and a link;
  - step names in serif small caps;
  - no open/close animation.
  
  Tests in Task 8 assert the no-coral and source-label rules.

## Review Focus

1. **A results set with all careers in one family:** the stars spread across that sector's arc without overlapping labels; the other 7 sectors still show their names; nothing renders outside the chart.
2. **A career with no RL data, no CIP links and no RAPIDS link:** Routes shows "No education data for this career in O*NET." plus the footer; it never errors and never shows an empty ladder.
3. **Keyboard only:** Tab reaches the Chart/List toggle, every star (or its list row), Previous/Next, steering and Routes/Openings; focus is always visible on the night ground; arrow keys step between stars in the chart.
4. **Steering on a phone (360 px):** "Not for me" on the focused career re-settles the chart without the page jumping; the dismissed career moves to the dismissed list with Restore.
5. **Old stored results** (created before the reserves and hints fields existed): the results page renders without the search box and the sparse notice, and doesn't crash.

---

### Task 1: Load education, training, crosswalk and job-title data

**Files:**
- Modify: `backend/scripts/build_onet_snapshot.py`, `backend/data/onet/onet_snapshot.json.gz` (regenerated), `backend/data/onet/ATTRIBUTION.md` (add the CIP crosswalk from NCES and the RAPIDS crosswalk from US DOL Apprenticeship, both public domain)
- Modify: `backend/app/models/onet.py`, `backend/app/engine/load.py`
- Create: `backend/alembic/versions/0012_routes_data.py`
- Test: `backend/tests/engine/test_routes_data.py`, `backend/tests/fixtures/onet_small.json.gz` (regenerate with the new sections for the fixture codes)

**Interfaces:**
- **Tables:**
  - `onet_education(code, category int, share float)`: RL, categories 1–12
  - `onet_training(code, scale text CHECK IN ('RW','PT','OJ'), category int, share float)`
  - `cip_programs(cip_code text PK, title text)`
  - `onet_cip(code, cip_code)`
  - `onet_apprenticeship(code, rapids_code, title, term_hours int NULL)`
  - `onet_titles(code, title, rank int)`: from Sample of Reported Titles in file order, falling back to Alternate Titles when an occupation has none
- **Snapshot keys:** `education`, `training`, `cip_programs`, `cip_links`, `apprenticeships`, `titles`. Confirm each source file's exact name and columns in release 31.0 before parsing, and note them in the builder's docstring. `ATTRIBUTION.md` lists the new sources.
- **Loading:** `load_onet_if_empty` also fills the new tables; an existing database with phase 2 data gets them loaded by the migration's data step or a bootstrap check on empty tables. **Snapshot size:** stays under the previous size + 1 MB (assert in the test).

- [ ] **Step 1: Write failing tests** (fixture DB)
  - Electricians (47-2111.00) has ≥ 1 apprenticeship row with `term_hours` > 0
  - Data Scientists (15-2051.00) has CIP links including a Data Science or Statistics programme title
  - RL shares for any fixture code sum to 100 ± 1
  - `onet_titles` for Electricians includes "Electrician"
  - the snapshot size budget holds
  - the migration upgrade and downgrade both run
- [ ] **Step 2–4:** FAIL → implement → PASS (`pytest backend/tests/engine -q`).
- [ ] **Step 5: Commit** `feat(engine): education, training, CIP, apprenticeship and job-title data`

### Task 2: Routes in, backend

**Files:**
- Create: `backend/app/engine/routes.py`, `backend/app/schemas/routes.py`
- Modify: `backend/app/routers/careers.py`, `backend/app/engine/pipeline.py` (add `routes_open: bool` to each career result when the education gate demoted it), `backend/app/services/chat/service.py` (Routes summary in Vantage's context for the scoped career)
- Test: `backend/tests/engine/test_routes.py`, `backend/tests/engine/test_careers_api.py`

**Interfaces:**
- `BUCKETS`: maps RL category to a display bucket exactly as the addendum's table.
- `build_routes(code, db) -> Routes` with `Routes = {levels: list[{bucket, share}], ladder: list[{step, fields?: list[str], specialisations?: list[{series_title, programs: list[str]}], note?: str}], apprenticeship: {titles: list[str], years_min: float, years_max: float} | None, training: {on_the_job: str|None, on_site: str|None, experience: str|None}, licence_note: bool, source_note: str, empty: bool}`.
- **Rules** (from the addendum):
  - headline levels are the top 2 buckets ≥ 10%;
  - the ladder is built from buckets ≥ 10%, in level order;
  - the foundation step comes first when Bachelor's is present;
  - fields: the top 6 CIP titles (by CIP code order), grouped into specialisations when they span more than one 4-digit series;
  - the PhD step adds "research experience" when the RW mode is above "over 4 years" or the family is Engineering and science;
  - apprenticeship years = `term_hours / 2000`, min–max over links, rounded to 0.5;
  - the training lines use the modal category's plain wording (a fixed map from O*NET category text to short phrases);
  - `licence_note` = an apprenticeship exists AND the family is "Trades, services and technical";
  - `empty` = no RL rows.
- **Endpoint:** `GET /api/careers/{code}/routes` → `Routes` (404 for an unknown code; cached in-process per code).
- **Gate tie-in:** when the education gate demoted a career from Strong, the pipeline sets `routes_open=true` and `routes_reason={needed_bucket, your_level}`.

- [ ] **Step 1: Write failing tests**
  - the bucket map covers 1–12
  - Data Scientists' ladder starts with the foundation step and has Bachelor's with fields
  - Electricians has an apprenticeship with years_min ≥ 3 and `licence_note` true
  - a code with no RL → `empty` true and the ladder `[]`
  - a fixture career gated by education → `routes_open` true with a reason
  - `GET /routes` 200 for a known code, 404 for an unknown one
  - Vantage's context for a scoped career includes the Routes headline
  - the time guard still rejects an invented duration that isn't in that context
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5: Commit** `feat(engine): routes in from O*NET education, CIP and apprenticeship data`

### Task 3: Find openings, backend

**Files:**
- Create: `backend/data/job_sites.yaml`, `backend/app/engine/openings.py`, `backend/scripts/check_job_sites.py`
- Modify: `backend/app/routers/careers.py`, `.github/workflows/ci.yml` (a weekly `schedule` job running the link check)
- Test: `backend/tests/engine/test_openings.py`

**Interfaces:**
- **YAML:** `sites: [{name, url, search_url_template?: str with "{q}", scope: international|remote|regional, families: [family names] | ["*"]}]`. Fill it from the addendum's candidate list. **Check each candidate is live, free to search and usable outside the US before adding it, and drop any that fail.** Record a `checked: YYYY-MM-DD` per site.
- `openings_for(code, family, db) -> {titles: list[str] (top 3 from onet_titles), sites: list[{name, url, search_url: str|None, scope}]}`:
  - sites for the family plus `"*"`, ordered international → remote → regional;
  - `search_url` = the template with the first title URL-encoded.
- `GET /api/careers/{code}/openings`.
- `check_job_sites.py` runs HEAD/GET on every `url` with a 10 s timeout and exits 1 on any failure.

- [ ] **Step 1: Write failing tests**
  - the YAML validates against the schema
  - every family has ≥ 2 sites
  - Data Scientists' openings have a LinkedIn search URL containing `Data%20Scientist` (or the first reported title)
  - a site without a template → `search_url` None
  - the check script with a mocked 404 → exit 1
- [ ] **Step 2–4:** FAIL → implement → PASS. Run `python backend/scripts/check_job_sites.py` for real. Expected: all OK.
- [ ] **Step 5: Commit** `feat(engine): find openings from a curated, link-checked job-site list`

### Task 4: Direction contract and frontend test setup

**Files:**
- Create: `frontend/vitest.config.ts`, `frontend/src/test/setup.ts`, `.impeccable/surfaces/results.md` (and landing, profile, detail, share: one brief each)
- Modify: `frontend/package.json` (devDeps `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `@testing-library/user-event`, `jsdom`; script `"test": "vitest run"`), `.github/workflows/ci.yml` (run frontend tests)

- [ ] **Step 1:** Run the Impeccable setup (`impeccable context`). Write each surface brief with its mode (Landing = Persuade; Profile and Results = Operate; Detail, Share and PDF = Read) and the direction contract: palette, type, chart discipline, motion budget, and what coral may mark. Base these on the spec's Phase 3 section and the mockup README. No code yet.
- [ ] **Step 2:** Add Vitest with one smoke test (`renders <TieredResults> with a fixture result`). Run `npm test`. Expected: PASS. Run `npm run build`. Expected: OK.
- [ ] **Step 3: Commit** `docs(design): phase 3 direction contract and surface briefs` and `test(frontend): add Vitest and Testing Library`

### Task 5: Tokens, fonts and the night shell

**Files:**
- Modify: `frontend/tailwind.config.ts` (colors `ground`, `panel`, `rule`, `ringline`, `ink`, `ink-2`, `coral`; fonts `serif`=EB Garamond, `sans`=Hanken Grotesk), `frontend/src/app/layout.tsx` (`next/font`, night background, skip link), `frontend/src/app/globals.css`
- Delete: `frontend/src/components/theme-provider.tsx`, `theme-toggle.tsx`; remove `next-themes`
- Modify: `frontend/src/components/ui/*` (button, card, badge, input, slider, accordion restyled to tokens; coral only on a `variant="steer"` and a `focused` state)
- Test: `frontend/src/test/contrast.test.ts`

**Interfaces:**
- `TOKENS` exported from `frontend/src/lib/tokens.ts` (the hex values above). `contrast(a, b) -> number` (WCAG formula).

- [ ] **Step 1: Write failing tests**
  - `contrast(ink, ground) ≥ 4.5`; `contrast(ink-2, ground) ≥ 4.5`; `contrast(ink-2, panel) ≥ 4.5`
  - coral on ground ≥ 3 (it's used only for marks and large text; assert that and add a comment)
  - the button `variant="steer"` renders with the coral class and nothing else uses it (grep test over `src/`)
- [ ] **Step 2–4:** FAIL → implement → PASS. Run `npm run build`. Expected: OK, no Google Fonts network request at runtime (check the built HTML has no `fonts.googleapis.com`).
- [ ] **Step 5: Commit** `feat(frontend): night palette, self-hosted fonts and restyled primitives`

### Task 6: StarChart

**Files:**
- Create: `frontend/src/components/chart/StarChart.tsx`, `frontend/src/components/chart/geometry.ts`, `frontend/src/components/chart/StarChart.test.tsx`, `frontend/src/components/chart/geometry.test.ts`

**Interfaces:**
- `polar(ring: number, angleDeg: number, R: number) -> {x, y}` (ring 0..1 from the pole; angle 0° at 12 o'clock, clockwise).
- `starRadius(fit, minFit, maxFit) -> number` (2.5–7 px, linear).
- `labelLayout(stars) -> stars with labelSide`: left/right, nudged to avoid overlap within a sector.
- `<StarChart careers constellations families focusedCode onFocus(code) size />` renders SVG with:
  - `role="img"`, an `aria-label` summarising counts per tier, and `<title>`/`<desc>`;
  - 3 ring circles labelled in italic serif (Strong fit, Stretch, Wildcard);
  - 8 sector lines plus the family names in small caps on the rim;
  - stars as plain `<circle>` elements with `aria-hidden="true"`.
- **Keyboard:** the chart itself is one focusable group (`tabIndex={0}`, `aria-roledescription="star chart"`). ←/→ step to the previous/next star in fit order, and Home/End jump to the brightest/faintest. Each step calls `onFocus`, and a polite `aria-live` region announces "<title>, <tier>, <family>". Clicking a star also focuses it. The list view stays the full equivalent for screen readers.
- **Also drawn:**
  - dashed constellation lines; the focused star in coral with its label always shown.
  
  Dismissed careers and reserves are not drawn.
- **Motion:** on mount, the sky rotates from −12° to 0° over 1.2 s and stars fade in by tier; disabled under reduced motion (test with `matchMedia` mocked).

- [ ] **Step 1: Write failing tests**
  - `polar(0, θ)` is the centre; `polar(1, 90)` is the right edge
  - star count = non-dismissed tiered careers
  - each family name is rendered
  - the focused star has the coral class and its label
  - ArrowRight moves focus to the next-brightest star and calls `onFocus`
  - with reduced motion there's no `animate`/transition class
  - a single-family fixture renders all stars within that sector's angle range
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5: Commit** `feat(frontend): polar star chart drawn from engine placement`

### Task 7: Results surface (chart, list, panel, steering, reserves, notice)

**Files:**
- Rewrite: `frontend/src/app/results/[id]/page.tsx`
- Create: `frontend/src/components/results/EvidencePanel.tsx`, `ResultsList.tsx`, `ViewToggle.tsx`, `StepNav.tsx`
- Modify or replace: `frontend/src/components/TieredResults.tsx`, `CareerCard.tsx` (fold their logic into the new components; keep `careerSearch.ts` for reserves)
- Test: `frontend/src/components/results/*.test.tsx`

**Interfaces:**
- **Desktop layout** follows `Starchart.dc.html`:
  - the chart on the left and a 360 px `EvidencePanel` on the right;
  - the Chart/List toggle in the header (state kept in the URL `?view=list`);
  - `StepNav` "n of N" with Previous/Next, starting from the brightest Strong.
- **`EvidencePanel`:**
  - tier (italic serif), O*NET code, family;
  - skills that transfer, interest match, styles aligned, the gap;
  - the explanation;
  - "More like this" (coral steer) and "Not for me";
  - a link to the detail view, and the collapsed Routes summary line (`levels` headline) once Task 8 lands.
- **`ResultsList`** follows `StarchartList.dc.html`:
  - grouped by tier, brightest first; each row has a star marker sized by fit, the title, one line of evidence and the family;
  - the focused row has a coral left edge;
  - then "Show more" plus the reserve search per tier (existing behaviour, restyled);
  - then the dismissed list with Restore.
- **Sparse notice** (existing copy) between the heading and the chart/list, restyled.
- **Phone (< 768 px)** follows `StarchartPhone.dc.html`: the chart above the list, and a sticky bottom bar with "Ask Vantage" and "Open <career>".
- Steering calls the existing `api.steer`. On success the chart re-settles (Task 6's transition, 600 ms) and focus stays on the same career if it's still shown.

- [ ] **Step 1: Write failing tests** (fixture `ResultsV2` with reserves and hints)
  - the toggle switches views and updates `?view`
  - Next from the last Strong goes to the first Stretch
  - "Not for me" calls `api.steer(id, code, 'less')` and moves the career to dismissed; Restore calls `restore`
  - the reserve search finds "Electricians" in a fixture
  - the sparse notice shows only when `profile_hints` is non-empty
  - an old-shape result (no reserves or hints) renders
  - the phone layout (window width 360) shows the sticky bar
- [ ] **Step 2–4:** FAIL → implement → PASS. Use the `impeccable` skill for the build (load `craft-floor.md` before editing UI).
- [ ] **Step 5: Commit** `feat(frontend): star chart results with list view, evidence panel and steering`

### Task 8: Career detail view, Routes in and Find openings UI

**Files:**
- Create: `frontend/src/app/results/[id]/career/[code]/page.tsx`, `frontend/src/components/routes/RoutesSection.tsx`, `frontend/src/components/routes/OpeningsSection.tsx`
- Modify: `frontend/src/lib/api.ts` (`getRoutes(code)`, `getOpenings(code)`), `frontend/src/lib/types.ts`, `frontend/src/components/Vantage.tsx` (scoped to the career on this page)
- Test: `frontend/src/components/routes/*.test.tsx`

**Interfaces:**
- **Detail page** (Read mode):
  - full evidence;
  - gap and preparation level (job zone label in plain words);
  - the learning path with courses (existing, restyled);
  - **Routes in** (open by default when `routes_open`, with the reason line "This usually needs a <bucket>; you've told us <your level>.");
  - **Find openings** (collapsed by default);
  - Vantage scoped to the career.
- **`RoutesSection`** renders exactly the `Routes` fields in the addendum's order: usual level, ladder steps (foundation, fields, specialisations), apprenticeship (titles + "about X–Y years in US programmes" + the local-names sentence), the training lines, the licence note when true, and the footer. When `empty`, it shows the empty sentence plus the footer.
- **`OpeningsSection`:**
  - the 3 titles as chips;
  - sites grouped as International, Remote, Regional;
  - each item is "Search "<title>" on <site>" or "<site>: search there for "<title>"";
  - every link has `target="_blank" rel="noopener noreferrer"`.

- [ ] **Step 1: Write failing tests**
  - the Data Scientists fixture shows "Foundation / pre-university" first and Bachelor's fields
  - the Electricians fixture shows the apprenticeship years and the licence note
  - `empty` shows the empty sentence
  - every Routes render includes the footer
  - every openings link has `noopener noreferrer`
  - a gated career renders Routes open with the reason line
  - no element in RoutesSection or OpeningsSection has a coral class
  - every percentage and year in RoutesSection sits next to its source label
  - the evidence panel shows only the Routes headline and a link
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5: Commit** `feat(frontend): career detail with routes in and find openings`

### Task 9: Landing with a live sample chart

**Files:**
- Rewrite: `frontend/src/app/page.tsx`
- Create: `frontend/src/data/sample-result.json` (generated by a backend script from a labelled sample persona; committed)
- Create: `backend/scripts/make_sample_result.py`

**Interfaces:**
- **Persuade mode:** one-line promise and a working "Start" (→ `/profile`) in the first viewport at 1280×800 and 390×844.
- `StarChart` drawn from `sample-result.json`, labelled "Sample profile: <persona one-liner>".
- One motion: the sample sky turning into place.

- [ ] **Step 1: Write failing tests:** "Start" is a link to `/profile` and is visible without scrolling at 390×844 (the layout test checks DOM order and the absence of a tall hero above it); the sample label is rendered.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5: Commit** `feat(frontend): landing with a live sample star chart`

### Task 10: Profile flow, share page, PDF and Vantage in the world

**Files:**
- Modify: `frontend/src/app/profile/page.tsx` (3 steps: skills or resume, interests, work style; a small "forming sky" that adds a faint star per input step), `ResumeUploadWidget.tsx`, `TagInput.tsx`, `OnboardingTour.tsx` (restyled; the tour still covers every step)
- Rewrite: `frontend/src/app/r/[id]/page.tsx` (read-only results in the world: chart + list + Routes, no steering, no Vantage)
- Modify: `backend/templates/report.html` (a light paper ground, the same type, a static chart drawn server-side as inline SVG from ring and angle, Routes per career, no openings), `Vantage.tsx` (restyled, behaviour unchanged)
- Test: `frontend` tests for the profile steps and the share page; `backend/tests/test_export.py` (the PDF includes Routes text and no job-site URLs)

- [ ] **Step 1: Write failing tests**
  - the profile flow still submits (the regression test for the dotted work-style ids)
  - the share page has no steer buttons and shows Routes
  - the PDF text contains "Based on US data (O*NET)" and contains no `linkedin.com`
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5: Commit** `feat: profile flow, share page, PDF and Vantage in the star chart world`

### Task 11: Finish review, checks and PR. **Owner STOP**

- [ ] **Step 1:** Run Impeccable's detector on all surfaces and fix the findings. Run its **critique** and **polish** on results, detail and landing.
- [ ] **Step 2:** Run Lighthouse accessibility with `npx lighthouse <url> --only-categories=accessibility` on landing, profile, results, detail and share. Expected: each ≥ 95. Check each at a 360 px width for no horizontal scroll.
- [ ] **Step 3: Routes spot check.** Write `docs/eval/echelon-phase3-routes.md`: for each of the 15 personas' top Strong career (or top Stretch), list the Routes headline, ladder and apprenticeship. Electricians must show an apprenticeship route.
- [ ] **Step 4:** Write `DESIGN.md` from the built world (Impeccable `document`). Update the README (screenshots, Routes and Openings, the no-light-mode note).
- [ ] **Step 5: STOP: tell the owner it's ready to try at localhost:3000** with the routes spot-check file. The owner re-records the demo GIF with the scripts in `C:\Users\saad\projects\demo-gifs` (or asks Claude to). Wait for go.
- [ ] **Step 6:** On go, open a PR `feat/phase3-star-chart` → `main` titled "Phase 3: star chart redesign, routes in and find openings", with the Lighthouse scores and screenshots.
