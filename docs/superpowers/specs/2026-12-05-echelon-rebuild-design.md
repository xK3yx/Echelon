# Echelon rebuild: design

Date: 2026-12-05 · Owner: Saad (xK3yx) · Status: for approval (builder check done)

## 1. Intent

Echelon should widen a person's horizon. Someone unsure of their direction (a student choosing a first path, or a working person thinking of switching) describes their skills, interests and personality, and leaves having been shown careers where they would genuinely thrive, including ones they never thought to look at. The reaction we design for is "I never thought of that, but it really fits me", followed by a concrete next step.

Two problems block that today:

1. **The engine confirms instead of widening.** Required skills are 45% of the score, so a Python/ML profile gets "Machine Learning Engineer" at 92%: the answer the person already had. Unexpected suggestions (Stage 2.5) only appear when nothing matches well. Only ~25 curated careers exist unless O*NET is ingested.
2. **It looks generic.** Echelon, Itera and Validata share one dark navy and indigo palette (`indigo-500` 76 times across the three) with the same cards and font. It reads as AI-generated and has no identity.

There is also a setup bug: a friend could not run Echelon on his PC. We do not have the error, so the goal is a setup that works on a fresh Windows PC and names the problem when it doesn't. The owner also asked for the app to be faster.

Product truth lives in `PRODUCT.md` at the repo root; this document covers what changes and how.

## 2. Goals, non-goals, anti-goals

**Goals**
- Results that include strong, obvious fits *and* credible paths the person had not considered, each with visible evidence.
- Every placement and score comes from O*NET data, reproducibly (same profile → same results).
- A distinctive, sleek and quietly elegant visual identity: the polar star chart (direction B).
- Setup that works on a fresh Windows, macOS or Linux machine with Docker, and fails with a plain message, not a stack trace.
- Faster: a production frontend build, pinned dependencies, and measured improvements in time to results.
- Keep every current feature: resume import, Vantage chat (text and images), course suggestions, PDF export, public share links.

**Non-goals**
- User accounts or saved history across devices (profiles stay anonymous behind unguessable links).
- Salary, job-outlook or education-route advice for any specific country.
- Itera, Validata and Loadsmith: each gets its own design afterwards, in that order.

**Anti-goals (would make this a failure even if it works)**
- The AI deciding which careers to show or where they sit. It explains; the data decides.
- Any number, time estimate or claim on screen that the data does not back. The mockups' "about 2 months" is illustrative only and must not ship unless derived from data (see 5.4).
- US salaries or outlook shown to a global audience as if they applied to them.
- A chart that is beautiful but is the only way to read the results.
- A dark "AI dashboard" look with neon accents.

## 3. Constraints

- Stack stays: FastAPI, PostgreSQL, SQLAlchemy/Alembic, Next.js (App Router), Groq-hosted LLMs, Docker Compose.
- Free tiers only for runtime APIs (Groq, YouTube Data API, Tavily).
- O*NET data is CC BY 4.0: attribution on results, PDF and the about text.
- Repo rules (`CLAUDE.md`): commits authored by xK3yx, conventional commits, no AI attribution trailers; keep the academic origin generic.
- The owner must be able to explain the scoring end to end in an interview.

## 4. Approaches considered

| | Approach | Trade-off | Verdict |
|---|---|---|---|
| A | Reframe the current ranking with a better UI | Cheapest; people still mostly get what they expected | Rejected: fails the intent |
| B | Two kinds of result: strong fits plus "paths you might not have considered" | Delivers discovery on the current engine | Superseded by D |
| C | Exploration-first map of career territory, no ranking | Most striking; hard to make trustworthy when the AI places things | Rejected alone |
| **D** | **Grounded map: B's tiers with C's exploration, where O*NET data places and scores everything and the AI only explains** | Biggest build; trust comes from data and visible evidence | **Chosen** |

Visual directions (Impeccable roll, seed `seed:f9edb91b8679b1a5`): A typographic prospectus (assigned), **B polar star chart (chosen)**, C exposed binding, plus the standard platform look. Mockups: canvas "Echelon directions" (claude.ai/artifact/3avcG5odbWdML2qMe7c6NN), boards B, B list view and B phone.

## 5. The design

The work ships in three phases. Each ends with a working app on `main`.

### Phase 1: setup, bugs and speed (current UI)

1. **Pinned, reproducible builds.**
   - Backend: generate a lockfile from `pyproject.toml` (uv lock or `requirements.lock` with hashes) and install from it in the Dockerfile.
   - Frontend: copy `package-lock.json` and use `npm ci`.
2. **Production frontend by default.**
   - A multi-stage Dockerfile builds Next.js (`output: "standalone"`) and runs `node server.js`.
   - The current dev setup (bind mounts, `next dev`, polling) moves to `docker-compose.dev.yml`.
3. **Security upgrade.** Next.js 14.2.5 has a published vulnerability: upgrade to the latest patched 14.2.x (or 15 if the upgrade is clean), plus `npm audit` fixes.
4. **No port clashes.**
   - Postgres is not published to the host by default; it is reachable inside the compose network only. The dev file may publish it.
   - Host ports for frontend and backend come from `.env` (`ECHELON_WEB_PORT`, `ECHELON_API_PORT`), defaulting to 3000 and 8000.
5. **A setup doctor.** A cross-platform preflight runs with `docker compose run --rm doctor` or `python scripts/doctor.py`. It checks:
   - Docker is running.
   - `.env` exists; if missing, it offers to copy the example.
   - `GROQ_API_KEY` is set and is not the placeholder.
   - The chosen ports are free.

   Each failure prints one line saying what to do.
6. **Readable startup errors.** Backend settings validation catches pydantic errors at startup and prints the missing or invalid variable names, instead of a traceback.
7. **Windows parity.**
   - Every `make` target gets an equivalent documented command that works in PowerShell. The Makefile stays for macOS/Linux.
   - `.gitattributes` forces LF for shell, Docker and env files.
   - The README gets a "Windows" section.
8. **Speed, measured.** Before changing anything, record baselines with a repeatable script, then report the improvements:
   - time from submit to results;
   - backend p50 and p95 per endpoint;
   - frontend first load size and LCP.

   Likely wins: the production build, lazy-importing WeasyPrint, parallel LLM calls where independent, and DB indexes on hot lookups. Only changes that measurably help are kept.
9. **Test hygiene.**
   - Set `asyncio_default_fixture_loop_scope` to remove the pytest-asyncio deprecation warning.
   - CI also builds both Docker images.

**Done when:** a fresh clone on Saad's Windows laptop runs with only Docker installed, following the README; the doctor catches a missing `.env`, a placeholder key and a busy port, each with a clear message; all tests and CI pass; speed numbers are recorded before and after.

### Phase 2: the data foundation (current UI, new results)

#### 5.1 Data

- Ingest the latest O*NET database release.
  - All occupations with data, including `.01`-style specialties that have their own ratings. Drop the current 250-occupation knowledge-work filter.
  - Files: Occupation Data, Skills, Knowledge, Technology Skills, Interests, Work Styles, Job Zones, Task Statements.
  - Store per-occupation vectors (skill/knowledge importance and level, RIASEC interest profile, work-style importance, job zone) in new tables via Alembic.
- **Families (map sectors):** map SOC major groups onto 8 families, defined in one file (my call):
  1. Computing and maths
  2. Engineering and science
  3. Health
  4. Education and social
  5. Arts, design and media
  6. Business and finance
  7. Trades and technical
  8. Public service and law
- The ~25 curated careers and their hand-written content are retired, or kept only as extra descriptive text keyed by O*NET code.

#### 5.2 The profile

1. **Skills:** free text and resume import, as today.
   - A new normalisation step: the extraction model maps each skill to O*NET Skills, Knowledge or Technology Skills elements, choosing only from that list.
   - Code rejects any element not in the list. Unmapped skills are kept and shown as "not matched to O*NET".
2. **Interests:** a short O*NET interest questionnaire producing six RIASEC scores (Realistic, Investigative, Artistic, Social, Enterprising, Conventional).
   - Use the O*NET Interest Profiler Short Form or the Mini-IP, after checking its terms of use.
   - Target: under 3 minutes.
   - It replaces the free-text interests box.
3. **Work style ("personality"):** the person rates themselves on 6 to 8 O*NET Work Styles (for example Analytical Thinking, Innovation, Independence, Cooperation, Attention to Detail).
   - This replaces the Big Five sliders, whose "ideal profiles" were invented for the curated careers. O*NET rates every occupation on these styles, so this is measured (my call).
4. **Education level** stays and maps to Job Zone as a preparation gap, never as a hidden penalty.

#### 5.3 Scoring and tiers

Fit score in [0, 1], deterministic:

```
fit = 0.40 · interest + 0.40 · skills + 0.20 · work_style
```

- **interest:** correlation of the person's RIASEC profile with the occupation's, rescaled to [0, 1] (the O*NET method).
- **skills:** importance-weighted coverage of the occupation's top skill, knowledge and technology elements by the person's normalised skills.
- **work_style:** importance-weighted closeness of the person's self-ratings to the occupation's work-style ratings.

Tiers:
- **Strong fit:** high skills *and* high interest.
- **Stretch:** high interest and moderate skills.
- **Wildcard:** high interest and work-style fit, low current skills, and in a family different from all strong fits. This is the "never thought of that" tier.

Thresholds are calibrated in this phase on the persona test set (5.6), not guessed now. Each result carries a confidence (how much of the score rests on matched data versus unmatched skills).

#### 5.4 Evidence

Every result gets a structured evidence object, built by code:
- transferable skills (the person's skill → O*NET element, with its importance);
- the interest codes it matches;
- the work styles that align;
- the gap: the most important elements the person lacks;
- preparation level (Job Zone 1–5 with O*NET's own description).

Time-to-close estimates are shown only if derived from data (for example, total length of the suggested courses), and labelled with their source. Otherwise there is no time estimate.

#### 5.4b The learning path (replaces the AI roadmap)

The AI-written Beginner/Intermediate/Advanced roadmap with week estimates, and the AI easy/medium/hard gap tags, are removed. The owner chose to rebuild them from data:

- The path is the person's gap elements for that career, ordered by O*NET importance (most important first).
- It is grouped into the career's own element categories (for example Skills, Knowledge, Technology).
- Each step is paired with real courses from the existing YouTube/Tavily course search.
- A step's time is shown only from actual course lengths, labelled "based on course length"; otherwise no time is shown.
- Difficulty is shown as O*NET's level gap (how far the person's level is from the level the occupation requires), not an AI tag.

This removes one LLM call per result (helping speed). The landing copy changes from "Get your roadmap" to the learning-path wording. Career detail, the share page and the PDF show this path.

#### 5.5 The AI's job

- **Explanation:** the ranking model writes the short "why it fits you" text from the evidence object only. A validator checks that every skill, code and number in the text appears in the evidence, and anything else is rejected and regenerated once, then falls back to a templated sentence.
- **Proposals:** AI career proposals (old Stage 2.5) are removed from the map. If kept at all, they appear in a separate, labelled "AI suggestion, not in O*NET" list.
- **Vantage:** answers using the profile, results and evidence as context.

#### 5.6 Steering and evaluation

- **Steering:** "More like this" and "Not for me" adjust weights deterministically (boost or damp that career's family and dominant interest codes), then re-rank. Dismissed careers stay listed as dismissed and can be restored. The steering history is stored with the recommendation.
- **Persona test set:** 12 written personas, covering students and switchers, tech and non-tech. For each, record expected obvious fits and what would count as a nonsense result.
- An evaluation script reports, per persona:
  - the tiers;
  - whether obvious fits appear as Strong;
  - how many Wildcards come from other families;
  - any nonsense results.

  Phase 2 is done when the owner reviews this report and agrees the results are right and genuinely widening. This is the go/no-go point before design work.

**Done when:** the new pipeline runs end to end on the existing UI (rendered as a plain tiered list with evidence); the evaluation report is accepted; tests cover scoring, tiering, normalisation validation and the explanation validator.

### Phase 3: the redesign (direction B, polar star chart)

**World.**
- Deep Prussian blue ground (#0e1f3a family), white and silver stars, and one coral accent (#ff8a70 family) reserved for the career in focus and the person's own steering actions.
- One fixed night palette in both themes; there is no light mode. Text contrast must meet WCAG AA.
- Type: EB Garamond (small caps for chart labels, italic for tier names) and Hanken Grotesk for reading text.

**The chart is real atlas discipline, not decoration.**
- You are the pole.
- Rings are the tier boundaries (Strong fit, Stretch, Wildcard), drawn as a measured scale.
- Sectors are the 8 families.
- Star size and brightness come from the fit score.
- Angle within a sector is deterministic (from secondary similarity, stable across reloads).
- Constellation lines join careers that share at least N of the person's transferable skills.
- Nothing on the chart is unlabelled or meaningless.

**Surfaces.**
1. **Landing (Persuade):** the promise in one line, a working "Start" action in the first viewport, and a live chart drawn from a labelled sample profile so the idea is visible before any input.
2. **Profile flow:** three steps (skills or resume, interests, work style), each adding visibly to a forming sky; it can be finished in about 5 minutes.
3. **Results:**
   - The chart and the evidence panel (board B).
   - A Chart/List toggle (board B list view).
   - Previous/Next stepping, starting from the brightest.
   - Steering controls.
   - On phones, the chart sits above the list (board B phone).
   - The list is the full equivalent for keyboard and screen-reader users.
4. **Career detail:** the full evidence, gap, preparation level, course suggestions, and Vantage scoped to that career.
5. **Share page (`/r/[id]`)** and **PDF export** in the same world. The PDF is printable, with a light ground for paper.
6. **Vantage:** restyled in the world, behaviour unchanged.

**Motion.**
- On load, the sky turns slowly into place and the stars brighten by tier.
- Steering re-settles the constellations.
- One purposeful motion per surface; all of it is off under `prefers-reduced-motion`.

**Process.** Impeccable's new-work flow:
- Write the direction contract to the results surface brief before code.
- Build code-led.
- Run the detector and the finish review.
- Write `DESIGN.md` from the built world at the end.

**Done when:** all surfaces above are built in the world; Impeccable's detector and finish review pass; Lighthouse accessibility is at least 95; phone layouts work at 360 px; demo GIF and screenshots are re-recorded; the README is updated.

## 6. Decided by the owner

- Approach D, in three phases, each shippable.
- Visual direction B (polar star chart), with a list view and phone layout as drawn.
- Audiences: students/fresh grads and career switchers, equally.
- Keep resume import, Vantage, course suggestions, PDF export and share links.
- Replace the AI roadmap with a learning path built from data (5.4b).
- Order of apps: Echelon, then Itera, Validata, Loadsmith.

## 7. My calls (flagged for review)

- 8 families from SOC major groups for the chart sectors.
- O*NET Work Styles replace the Big Five sliders.
- Weights 0.40 / 0.40 / 0.20 as the starting point, tuned only through the persona evaluation.
- AI proposals leave the map.
- Postgres no longer published to the host by default.
- No time-to-close estimates unless data-derived.
- **O*NET on a fresh clone:** a processed snapshot (CC BY 4.0 allows redistribution with attribution) is committed under `backend/data/onet/` and loaded automatically on first start by an idempotent seed step. Nobody downloads data by hand; the doctor checks the seed ran. CI and tests use a small fixture subset.
- **Deployment:** Echelon is not hosted. Railway/Vercel configs stay compatible (standalone output must still build on Vercel) but no deploy work is in scope.
- **Existing data:** profiles, recommendations and share links in local databases are test data. The Phase 2 migration clears them and drops the old `careers` curation, proposal and admin tables that the new pipeline no longer uses. No legacy renderer.
- **Interest questionnaire fallback:** if O*NET's Interest Profiler terms do not allow embedding its items, the person rates the six RIASEC areas directly (each with a one-line description and examples), and the README states this. Decide before Phase 2 starts.
- **Mockups for the builder:** the board sources are copied into `docs/design/echelon-mockups/` with a README describing each board, so the builder does not depend on opening the canvas.
- **Personas:** Claude drafts the 12 personas with expected obvious fits and nonsense results; the owner approves them before any threshold tuning.

## 8. Left to the builder

- Exact thresholds for tiers (calibrated on personas).
- Lockfile tool (uv or pip-tools).
- Exact Next.js version, if the upgrade to 15 is clean.
- Chart rendering technique (SVG or canvas), animation timing, font loading strategy.
- Table and index design for O*NET data.
- Which speed changes to keep (by measurement).
