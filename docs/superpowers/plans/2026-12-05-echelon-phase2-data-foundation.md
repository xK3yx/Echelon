# Echelon Phase 2: Data Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the curated-career, Big Five, LLM-ranked engine with an O*NET-grounded, deterministic one that returns Strong fit / Stretch / Wildcard results, each with an evidence object, a validated explanation and a learning path built from data. Render it on the current UI.

**Architecture:** A processed O*NET snapshot is committed and loaded on first start. A profile is normalised into O*NET elements, RIASEC scores and work-style ratings. A pure-Python scorer computes fit and tiers from database vectors. Code builds the evidence; the LLM only writes a short explanation that a validator checks against the evidence. Steering re-runs the same deterministic scorer with stored adjustments. A persona evaluation is the go/no-go gate.

**Tech Stack:** FastAPI, SQLAlchemy 2 async, Alembic, PostgreSQL 15 (JSONB), Groq (extraction model for skill normalisation and explanations), Next.js (existing UI, minimal changes).

**Spec:** `docs/superpowers/specs/2026-12-05-echelon-rebuild-design.md` (Phase 2, sections 5.1–5.6 and 7). Phase 1 must be merged first (bootstrap, settings and lockfiles are used here).

## Global Constraints

- Commits: author xK3yx, conventional commits, **no AI attribution trailers**.
- **The data decides; the AI explains.** No LLM call may choose, rank, filter or place careers.
- No number, time or claim on screen unless it is in the evidence object. Time is shown only from real course durations, labelled "based on course length".
- No salary, outlook or education-route data is shown.
- O*NET attribution on results, PDF and README: "Includes information from O*NET (onetcenter.org) by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license."
- Same profile + same steering → identical results (deterministic; no randomness, ties broken by O*NET code).
- Fit weights: `interest 0.40`, `skills 0.40`, `work_style 0.20`. Change them only in `app/engine/config.py`, and only through the persona evaluation.
- All 8 family names exactly: Computing and maths · Engineering and science · Health · Education and social · Arts, design and media · Business and finance · Trades, services and technical · Public service and law.

## Review Focus

1. **A skill that matches nothing in O*NET** (for example "Roblox scripting"). It must be kept, shown as "not matched to O*NET", and lower confidence. It must not be silently dropped or force-mapped. Tested in Task 4.
2. **A profile with no skills, or with every interest answer the same** (flat RIASEC, so the correlation is undefined). Interest falls back to 0.5 for all occupations; tiers still form; there is no crash. Tested in Task 5.
3. **The LLM explanation mentions something not in the evidence** (a skill, a number, a different career). The validator rejects it, regenerates once, then uses the template. Tested in Task 7.
4. **Steering away every Strong fit.** Results still show the next best, nothing disappears without a trace, and restore works. Tested in Task 8.
5. **Groq down or the key missing.** Results still generate (scoring has no LLM); explanations use the template; skill normalisation falls back to exact and fuzzy matches only. Tested in Tasks 4 and 7.

## File Structure

| File | Responsibility |
|---|---|
| `backend/scripts/build_onet_snapshot.py` | Raw O*NET text files → `backend/data/onet/onet_snapshot.json.gz` |
| `backend/data/onet/onet_snapshot.json.gz`, `backend/data/onet/ATTRIBUTION.md` | Committed processed data |
| `backend/tests/fixtures/onet_small.json.gz` | 30-occupation subset for tests and CI |
| `backend/app/engine/families.py` | SOC major group → family mapping |
| `backend/app/engine/config.py` | Weights, tier thresholds, tier caps |
| `backend/app/models/onet.py` | O*NET tables |
| `backend/alembic/versions/0006_onet_engine.py` | New tables; clear old data; drop retired tables |
| `backend/app/engine/load.py` | `load_onet_if_empty` (called by bootstrap) |
| `backend/app/engine/normalise.py` | Free-text skills → O*NET elements and tech examples |
| `backend/app/engine/interests.py` | Questionnaire answers → RIASEC scores |
| `backend/app/engine/score.py` | Fit components, tiers, confidence, positions, constellations |
| `backend/app/engine/evidence.py` | Evidence object and learning path |
| `backend/app/engine/explain.py` | LLM explanation + validator + template fallback |
| `backend/app/engine/steer.py` | Steering adjustments |
| `backend/app/schemas/engine.py` | Pydantic models for profile v2, results v2, evidence |
| `backend/app/routers/profiles.py`, `recommendations.py`, `export.py`, `chat.py`, `courses.py` | Wired to the new engine |
| `backend/eval/personas.yaml`, `backend/eval/run_eval.py` | Persona evaluation |
| `frontend/src/app/profile/page.tsx`, `frontend/src/app/results/[id]/page.tsx`, `frontend/src/app/r/[id]/page.tsx`, `frontend/src/lib/*` | Minimal UI for the new profile and results |

Retired and deleted in Task 9: `app/services/matching.py`, `ranker.py`, `proposer.py`, `gap_analyzer.py`, `roadmap.py`, `app/routers/admin.py`, `analyze.py`, `app/seed/careers.json`, `app/seed/seed.py`, `scripts/ingest_onet.py`, and their tests.

---

### Task 1: O*NET snapshot builder and committed snapshot

**Files:**
- Create: `backend/scripts/build_onet_snapshot.py`, `backend/app/engine/families.py`, `backend/data/onet/onet_snapshot.json.gz`, `backend/data/onet/ATTRIBUTION.md`, `backend/tests/fixtures/onet_small.json.gz`
- Test: `backend/tests/engine/test_snapshot.py`

**Interfaces:**
- Produces: `FAMILY_BY_SOC_MAJOR: dict[str, str]` in `families.py`, mapping the 2-digit SOC major group to a family:
  - 15 → Computing and maths
  - 17, 19 → Engineering and science
  - 29, 31 → Health
  - 21, 25, 39 → Education and social
  - 27 → Arts, design and media
  - 11, 13, 41, 43 → Business and finance
  - 35, 37, 45, 47, 49, 51, 53 → Trades, services and technical
  - 23, 33, 55 → Public service and law
- Produces: `def family_for(onet_code: str) -> str` (raises `KeyError` on an unknown major group).
- Snapshot JSON schema (one gzip JSON object):

```json
{
  "release": "<O*NET version string>",
  "built_at": "<ISO date>",
  "work_styles": [{"id": "<Element ID>", "name": "..."}],
  "elements": [{"id": "2.B.3.e", "name": "Programming", "kind": "skill|knowledge"}],
  "occupations": [{
    "code": "15-2051.00", "title": "...", "description": "...", "family": "...", "job_zone": 4,
    "interests": {"R": 1.7, "I": 6.9, "A": 3.1, "S": 2.2, "E": 2.9, "C": 4.6},
    "elements": [{"id": "2.B.3.e", "im": 4.1, "lv": 5.2}],
    "work_styles": [{"id": "...", "im": 4.2}],
    "tech": [{"example": "Python", "commodity": "Object or component oriented development software", "hot": true}],
    "tasks": ["...", "..."]
  }]
}
```

- Inclusion rule:
  - Include every occupation that has ratings in Skills, Interests and Job Zones (this includes `.01`-style specialties with their own ratings).
  - Keep elements with `IM ≥ 2.5`, dropping rows with "Recommend Suppress = Y" or "Not Relevant = Y".
  - Keep at most 8 task statements per occupation (Core first).
  - `work_styles` lists the 8 work-style elements with the highest variance of importance across occupations, computed by the script (the spec's "6 to 8").
- CLI: `python scripts/build_onet_snapshot.py --onet-dir <extracted db_xx_x_text> --out data/onet/onet_snapshot.json.gz [--subset tests/fixtures/onet_small.json.gz --subset-codes <file>]`.

- [ ] **Step 1: Write the failing tests** (against the fixture subset):

```python
def test_family_mapping_covers_every_major_group():
    for major in ["11","13","15","17","19","21","23","25","27","29","31","33","35","37","39","41","43","45","47","49","51","53","55"]:
        assert FAMILY_BY_SOC_MAJOR[major] in FAMILIES

def test_fixture_snapshot_shape():
    snap = json.load(gzip.open(FIXTURE))
    occ = {o["code"]: o for o in snap["occupations"]}
    ds = occ["15-2051.00"]
    assert ds["family"] == "Computing and maths"
    assert set(ds["interests"]) == {"R","I","A","S","E","C"}
    assert all(e["im"] >= 2.5 for e in ds["elements"])
    assert 6 <= len(snap["work_styles"]) <= 8
```

- [ ] **Step 2: Run to verify they fail.** `pytest tests/engine/test_snapshot.py -v` → FAIL.
- [ ] **Step 3: Implement `families.py` and the builder.** Files are tab-separated with headers; read with the `csv` module (no pandas at runtime).
- [ ] **Step 4: Download the latest O*NET release** (text format) from https://www.onetcenter.org/database.html, build the full snapshot, and build the fixture subset. The subset holds these 30 codes, listed in `tests/fixtures/onet_small_codes.txt`:
  - 15-2051.00, 15-1252.00, 15-2041.00, 15-2031.00, 19-1029.01, 19-1041.00, 19-3051.00, 19-3022.00, 19-3032.00, 19-3092.00
  - 29-1141.00, 29-1071.00, 25-2021.00, 25-1022.00, 27-1024.00, 27-1014.00, 27-3043.00, 13-2011.00, 13-1161.00, 11-2021.00
  - 47-2111.00, 49-3023.00, 35-1011.00, 53-2011.00, 23-1011.00, 33-3051.00, 21-1012.00, 17-2051.00, 17-2141.00, 15-1255.00
- [ ] **Step 5: Run tests.** Expected: PASS. Check the snapshot size is under 15 MB (`ls -l`); if larger, trim tasks to 5 and drop `description`. Write `ATTRIBUTION.md` with the exact attribution line from Global Constraints and the release version.
- [ ] **Step 6: Commit** `feat(engine): O*NET snapshot builder, families and committed data`.

---

### Task 2: O*NET tables, migration and automatic loading

**Files:**
- Create: `backend/app/models/onet.py`, `backend/alembic/versions/0006_onet_engine.py`, `backend/app/engine/load.py`
- Modify: `backend/app/bootstrap.py` (from Phase 1), `backend/app/models/__init__.py`
- Test: `backend/tests/engine/test_load.py`

**Interfaces:**
- Tables:
  - `onet_occupations(code PK, title, description, family, job_zone, interests JSONB, tasks JSONB)`
  - `onet_elements(id PK, name, kind)`
  - `onet_occupation_elements(code FK, element_id FK, im float, lv float, PK(code, element_id))`
  - `onet_work_styles(id PK, name)`
  - `onet_occupation_work_styles(code, style_id, im, PK)`
  - `onet_tech(code FK, example, commodity, hot bool)`, indexed on `lower(example)`
  - `onet_meta(release, loaded_at)`
- Migration 0006 also:
  - truncates `chat_messages`, `recommendations` and `profiles` (local test data, spec section 7);
  - alters `profiles` to the v2 shape (Task 3 schema) and adds `recommendations.steering JSONB NOT NULL DEFAULT '[]'`;
  - changes `course_cache.career_slug` to `query_key` (text, unique).
- The old `careers` table and the admin/proposal columns are dropped in Task 9, not here, so the app keeps working until then.
- Produces: `async def load_onet_if_empty(session_factory, path: Path) -> int` (returns occupations inserted; 0 when `onet_meta` has a row). Uses bulk `insert().values(...)` in chunks of 1,000.
- Bootstrap calls it after migrations, with `path` = `ONET_SNAPSHOT_PATH`. That defaults to `data/onet/onet_snapshot.json.gz`; tests set it to the fixture.

- [ ] **Step 1: Write the failing tests**

```python
async def test_load_onet_is_idempotent(session_factory):
    n1 = await load_onet_if_empty(session_factory, FIXTURE)
    n2 = await load_onet_if_empty(session_factory, FIXTURE)
    assert n1 == 30 and n2 == 0

async def test_loaded_occupation_has_vectors(db):
    occ = await db.get(OnetOccupation, "15-2051.00")
    assert occ.family == "Computing and maths" and occ.job_zone in range(1, 6)
```

- [ ] **Step 2: Run to verify they fail.** → FAIL.
- [ ] **Step 3: Implement the models, the migration and the loader; wire the loader into bootstrap.**
- [ ] **Step 4: Run the tests, then do a cold start with the full snapshot.**
  - Run: `docker compose down -v && docker compose up --build -d && docker compose logs backend | grep onet`.
  - Expected: `loaded <N> O*NET occupations (release <x>)` with N > 800, and the backend is healthy within 60 s on Saad's laptop.
- [ ] **Step 5: Commit** `feat(engine): O*NET tables loaded automatically on first start`.

---

### Task 3: Profile v2 schema and interest scoring

**Files:**
- Create: `backend/app/schemas/engine.py`, `backend/app/engine/interests.py`, `backend/app/engine/questionnaire.json`
- Modify: `backend/app/models/profile.py`, `backend/app/routers/profiles.py`
- Test: `backend/tests/engine/test_interests.py`, `backend/tests/test_api.py` (profile cases)

**Interfaces:**
- `ProfileV2` (pydantic):
  - `skills: list[str]` (0–60 items, each 1–80 chars, trimmed, deduplicated case-insensitively)
  - `interest_answers: dict[str, int] | None` (item id → 0, 1 or 2)
  - `riasec_direct: dict[Literal["R","I","A","S","E","C"], int] | None` (1–7)
  - `work_styles: dict[str, int]` (style id → 1–5, must cover the snapshot's `work_styles`)
  - `education_level: Literal["high_school","diploma","bachelors","masters","phd"]`

  Exactly one of `interest_answers` and `riasec_direct` is required.
- `questionnaire.json`: `{"source": "...", "items": [{"id": "q01", "text": "...", "area": "R"}]}`.
  - Before starting, check the O*NET Interest Profiler terms of use. If embedding the Short Form or Mini-IP items is permitted, put those items here with `source` naming them.
  - If it is not permitted, ship `items: []` with `source: "direct"`. The UI then uses `riasec_direct` (spec section 7). Record which in the commit body.
- Produces: `def riasec_from_answers(answers: dict[str, int], items: list[dict]) -> dict[str, float]`. Per area: `1 + 6 * sum / (2 * n_items_in_area)`, giving the 1–7 scale used by O*NET OI values.
- Produces: `def riasec_from_direct(direct: dict[str, int]) -> dict[str, float]` (identity, as floats).
- The `profiles` table stores `skills`, `riasec` (computed), `interest_answers`, `work_styles` and `education_level`.

- [ ] **Step 1: Write the failing tests**

```python
def test_all_like_gives_seven():
    items = [{"id": f"q{i}", "area": "I"} for i in range(5)]
    assert riasec_from_answers({f"q{i}": 2 for i in range(5)}, items)["I"] == 7.0

def test_all_dislike_gives_one():
    items = [{"id": "q1", "area": "R"}]
    assert riasec_from_answers({"q1": 0}, items)["R"] == 1.0

async def test_profile_requires_one_interest_source(client):
    r = await client.post("/api/profiles", json={**BASE, "interest_answers": None, "riasec_direct": None})
    assert r.status_code == 422
```

- [ ] **Step 2: Run to verify they fail.** → FAIL.
- [ ] **Step 3: Implement as specified.** `POST /api/profiles` accepts `ProfileV2` and returns `{id, riasec, ...}`.
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(engine): profile v2 with interest questionnaire scoring`.

---

### Task 4: Skill normalisation onto O*NET

**Files:**
- Create: `backend/app/engine/normalise.py`
- Test: `backend/tests/engine/test_normalise.py`

**Interfaces:**
- Produces: `@dataclass NormalisedSkill(raw: str, element_ids: list[str], tech_examples: list[str], matched: bool)`.
- Produces: `async def normalise_skills(raw_skills: list[str], db: AsyncSession, llm: LlmClient | None) -> list[NormalisedSkill]`.

Algorithm, in order per skill:
1. **Exact tech match:** case-insensitive equality with `onet_tech.example` gives `tech_examples`.
2. **Exact element match:** case-insensitive equality with an element `name`.
3. **Fuzzy:** `rapidfuzz.process.extract` over element names and tech examples, score ≥ 90.
4. **LLM (only if `llm` is not None and steps 1–3 found nothing):**
   - Send the skill and the 15 best fuzzy candidates (any score) with their ids.
   - The extraction model returns `{"ids": [...]}` chosen only from those 15.
   - Any id not in the 15 is discarded.

A tech match also adds the element ids that co-occur most with that tech in the snapshot. Compute this once at load as `tech_to_elements: dict[str, list[str]]` (the top 2 elements by mean IM among occupations listing that tech).

`matched=False` when all steps give nothing. Add `rapidfuzz` to `pyproject.toml` and regenerate the lockfiles.

- [ ] **Step 1: Write the failing tests**

```python
async def test_python_maps_to_tech_and_programming(db_with_fixture):
    [s] = await normalise_skills(["python"], db_with_fixture, llm=None)
    assert "Python" in s.tech_examples and "2.B.3.e" in s.element_ids and s.matched

async def test_unmatched_skill_is_kept(db_with_fixture):
    [s] = await normalise_skills(["Roblox scripting"], db_with_fixture, llm=None)
    assert s.matched is False and s.raw == "Roblox scripting"

async def test_llm_cannot_invent_ids(db_with_fixture):
    fake = FakeLlm(returns={"ids": ["2.B.3.e", "NOT.A.REAL.ID"]})
    [s] = await normalise_skills(["writing software"], db_with_fixture, llm=fake)
    assert "NOT.A.REAL.ID" not in s.element_ids
```

- [ ] **Step 2: Run to verify they fail.** → FAIL.
- [ ] **Step 3: Implement as specified.**
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(engine): normalise skills onto O*NET elements`.

---

### Task 5: Deterministic scoring, tiers, confidence, positions

**Files:**
- Create: `backend/app/engine/config.py`, `backend/app/engine/score.py`
- Test: `backend/tests/engine/test_score.py`

**Interfaces:**
- `config.py` starting values (tuned only in Task 10):

```python
WEIGHTS = {"interest": 0.40, "skills": 0.40, "work_style": 0.20}
STRONG = {"skills_min": 0.55, "interest_min": 0.65}
STRETCH = {"interest_min": 0.65, "skills_min": 0.25}
WILDCARD = {"interest_min": 0.70, "work_style_min": 0.70, "skills_max": 0.25}
CAPS = {"strong": 3, "stretch": 4, "wildcard": 3}
CONSTELLATION_MIN_SHARED = 3
```

- Produces: `@dataclass Components(interest: float, skills: float, work_style: float)` and `@dataclass Scored(code, family, fit, components, tier: Literal["strong","stretch","wildcard"] | None, confidence: float, ring: float, angle: float, dismissed: bool = False)`.
- Produces: `def score_occupation(profile: ScoringProfile, occ: OccupationVectors) -> Scored`. Its components:
  - **interest:** `(pearson(user_riasec, occ_riasec) + 1) / 2`. When either vector has zero variance, use `0.5`.
  - **skills:** `0.8 * element_coverage + 0.2 * tech_coverage`.
    - `element_coverage = Σ im·covered / Σ im` over the occupation's elements with `im ≥ 3.0`.
    - `tech_coverage = |user tech ∩ occ tech| / min(5, |occ tech|)`, capped at 1.
    - When the occupation has no tech list, `skills = element_coverage`.
  - **work_style:** `1 − mean(|user − occ_im|) / 4` over the snapshot's work styles.
  - **fit** = the weighted sum.
  - **confidence:** `matched_skills / max(1, total_skills)` blended 50/50 with `1.0`. Skills carry 40% of the score, so all-unmatched skills give 0.5.
- Produces: `def assign_tiers(scored: list[Scored]) -> list[Scored]`.
  1. Apply the thresholds in order strong → stretch → wildcard.
  2. Wildcards must be in a family that is not among the strong-tier families.
  3. Within each tier, sort by `fit` desc, then `code` asc, and cut to `CAPS`.
  4. Everything else is `tier=None` and is not returned.
- Produces: `def place(results: list[Scored]) -> list[Scored]`.
  - **ring** in [0, 1]: strong maps fit into [0.0, 0.33], stretch into [0.34, 0.66], wildcard into [0.67, 1.0]; higher fit is nearer the centre.
  - **angle** in degrees: each of the 8 families owns a 45° sector in the fixed `FAMILIES` order. Within a sector, careers sort by interest component and are spaced evenly with a 6° margin at each edge.
- Produces: `def constellations(results, evidence_by_code) -> list[tuple[str, str]]`: pairs sharing at least `CONSTELLATION_MIN_SHARED` transferable element ids.

- [ ] **Step 1: Write the failing tests**

```python
def test_interest_flat_vector_is_neutral():
    assert interest_component({k: 4 for k in "RIASEC"}, OCC_DS.interests) == 0.5

def test_data_scientist_scores_higher_for_data_profile():
    ds = score_occupation(DATA_PROFILE, OCC["15-2051.00"])
    chef = score_occupation(DATA_PROFILE, OCC["35-1011.00"])
    assert ds.fit > chef.fit

def test_same_input_same_output():
    assert run_engine(DATA_PROFILE, OCC_LIST) == run_engine(DATA_PROFILE, OCC_LIST)

def test_wildcards_avoid_strong_families():
    res = assign_tiers([score_occupation(DATA_PROFILE, o) for o in OCC_LIST])
    strong_fams = {r.family for r in res if r.tier == "strong"}
    assert all(r.family not in strong_fams for r in res if r.tier == "wildcard")

def test_no_skills_profile_still_returns_tiers():
    res = assign_tiers([score_occupation(NO_SKILLS_PROFILE, o) for o in OCC_LIST])
    assert any(r.tier for r in res)

def test_angles_stay_in_family_sector():
    for r in place(assign_tiers([score_occupation(DATA_PROFILE, o) for o in OCC_LIST])):
        i = FAMILIES.index(r.family)
        assert i * 45 + 6 <= r.angle <= (i + 1) * 45 - 6
```

`DATA_PROFILE`, `NO_SKILLS_PROFILE` and `OCC` are fixtures built from the fixture snapshot in `tests/engine/conftest.py`. `run_engine` is `place(assign_tiers(...))`.

- [ ] **Step 2: Run to verify they fail.** → FAIL.
- [ ] **Step 3: Implement as specified.** Pure functions; no database access.
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(engine): deterministic fit, tiers and chart positions`.

---

### Task 6: Evidence object and learning path

**Files:**
- Create: `backend/app/engine/evidence.py`
- Modify: `backend/app/services/courses/aggregator.py` (key by `query_key`; optional `duration_minutes`)
- Test: `backend/tests/engine/test_evidence.py`

**Interfaces:**
- Pydantic, in `schemas/engine.py`:
  - `SkillMatch(user_skill: str, element_id: str, element_name: str, importance: float)`
  - `Gap(element_id: str, element_name: str, kind: str, importance: float, level_required: float)`
  - `Evidence(transferable: list[SkillMatch], interest_codes: list[str], styles_aligned: list[str], gaps: list[Gap], job_zone: int, job_zone_label: str, unmatched_skills: list[str])`
  - `PathStep(gap: Gap, courses: list[CourseOut], minutes: int | None)`
- Produces: `def build_evidence(profile: ScoringProfile, occ: OccupationVectors, normalised: list[NormalisedSkill]) -> Evidence`:
  - `interest_codes`: the occupation's top two RIASEC codes that are also among the user's top three.
  - `styles_aligned`: styles where `|user − occ_im| ≤ 0.75` and `occ_im ≥ 3.5`.
  - `gaps`: uncovered elements with `im ≥ 3.5`, sorted by `im` desc, at most 6.
  - `job_zone_label`: O*NET's own Job Zone titles, from a constant dict:
    1. Little or no preparation needed
    2. Some preparation needed
    3. Medium preparation needed
    4. Considerable preparation needed
    5. Extensive preparation needed
- Produces: `async def build_learning_path(occ, evidence, db) -> list[PathStep]`. One step per gap (up to 5). Courses come from `get_courses(query_key=f"{occ.code}|{gap.element_id}", career_name=occ.title, gap_skills=[gap.element_name], db=db)`.
  - `minutes` = the sum of the step's courses' `duration_minutes`, only when every course has one; otherwise `None`.
  - Add `duration_minutes` to YouTube results via `videos.list?part=contentDetails` in the existing provider (1 quota unit per batch).

- [ ] **Step 1: Write the failing tests**

```python
def test_gaps_are_most_important_missing_elements():
    ev = build_evidence(DATA_PROFILE, OCC["15-2051.00"], NORMALISED_DATA)
    assert [g.importance for g in ev.gaps] == sorted([g.importance for g in ev.gaps], reverse=True)
    assert all(g.element_id not in {m.element_id for m in ev.transferable} for g in ev.gaps)

def test_job_zone_label_is_onet_wording():
    ev = build_evidence(DATA_PROFILE, OCC["15-2051.00"], NORMALISED_DATA)
    assert ev.job_zone_label == JOB_ZONE_LABELS[OCC["15-2051.00"].job_zone]

async def test_path_minutes_none_when_any_course_lacks_duration(monkeypatch):
    monkeypatch.setattr(evidence, "get_courses", fake_courses([60, None]))
    steps = await build_learning_path(OCC["15-2051.00"], EVIDENCE_DS, db=None)
    assert steps[0].minutes is None
```

- [ ] **Step 2: Run to verify they fail.** → FAIL.
- [ ] **Step 3: Implement** the evidence builder, the learning path and the aggregator changes.
- [ ] **Step 4: Run tests.** Expected: PASS (including the existing course tests, updated to `query_key`).
- [ ] **Step 5: Commit** `feat(engine): evidence objects and a data-built learning path`.

---

### Task 7: Explanations the evidence can back

**Files:**
- Create: `backend/app/engine/explain.py`
- Modify: `backend/app/llm/prompts.py`
- Test: `backend/tests/engine/test_explain.py`

**Interfaces:**
- Produces: `def validate_explanation(text: str, evidence: Evidence, occ_title: str, all_titles: set[str]) -> list[str]`. Returns a list of problems; empty means valid. It rejects:
  - any number not present in the evidence (including importance values rounded to 1 dp, job zone, and counts derivable as `len(transferable)` and `len(gaps)`);
  - any O*NET element name not in `transferable`, `gaps` or `styles_aligned`;
  - any other occupation title from `all_titles`;
  - more than 60 words.
- Produces: `def template_explanation(evidence: Evidence, occ_title: str) -> str`, for example `"{n} of your skills carry over, including {a} and {b}. It matches your {code} interest. The main gap is {gap}."` (omitting any clause whose data is missing).
- Produces: `async def explain(evidence, occ_title, all_titles, llm) -> tuple[str, Literal["llm","template"]]`. The LLM gets only the evidence JSON and the title (extraction model, `temperature=0.2`, ≤ 90 tokens). On failure it validates, regenerates once, then falls back to the template. When `llm` is None it uses the template.

- [ ] **Step 1: Write the failing tests**

```python
def test_rejects_invented_number():
    assert validate_explanation("You need 3 months.", EVIDENCE_DS, "Data Scientists", TITLES)

def test_rejects_other_career_title():
    assert validate_explanation("Also consider Statisticians.", EVIDENCE_DS, "Data Scientists", TITLES)

def test_accepts_grounded_text():
    txt = f"{len(EVIDENCE_DS.transferable)} of your skills carry over, including Programming."
    assert validate_explanation(txt, EVIDENCE_DS, "Data Scientists", TITLES) == []

async def test_falls_back_to_template_after_two_bad_answers():
    text, source = await explain(EVIDENCE_DS, "Data Scientists", TITLES, FakeLlm(always="It takes 9 months."))
    assert source == "template" and "9" not in text
```

- [ ] **Step 2: Run to verify they fail.** → FAIL.
- [ ] **Step 3: Implement as specified.**
- [ ] **Step 4: Run tests.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(engine): validated explanations with a template fallback`.

---

### Task 8: Recommendations v2 API and steering

**Files:**
- Create: `backend/app/engine/steer.py`, `backend/app/engine/pipeline.py`
- Modify: `backend/app/routers/recommendations.py`, `backend/app/models/recommendation.py`, `backend/app/schemas/engine.py`
- Test: `backend/tests/engine/test_steer.py`, `backend/tests/test_api.py` (recommendation cases)

**Interfaces:**
- Produces: `async def run_pipeline(profile_row, db, llm, steering: list[SteerAction]) -> ResultsV2`. It loads occupations, normalises skills, scores, applies steering, assigns tiers, places, builds evidence, constellations and explanations, and builds the learning path only for the strong tier (other tiers build theirs on demand via `GET /api/recommendations/{id}/careers/{code}/path`).
- `ResultsV2`:

```
{ version: 2, release: str,
  careers: [{ code, title, family, tier, fit, components, confidence, ring, angle,
              evidence, explanation, explanation_source, dismissed: bool }],
  constellations: [[code, code]],
  unmatched_skills: [str] }
```

  It is stored in `recommendations.result`.
- `SteerAction(code: str, action: Literal["more","less","restore"], at: datetime)`.
- Produces: `def apply_steering(scored: list[Scored], actions: list[SteerAction]) -> list[Scored]`. Replay actions in order:
  - `more`: fit × 1.10 for careers in that career's family.
  - `less`: marks that career dismissed, and fit × 0.92 for its family.
  - `restore`: undoes that career's dismissal.

  Dismissed careers stay in `careers` with `dismissed: true` and are excluded from tier caps. Fit is clamped to [0, 1].
- Endpoints:
  - `POST /api/recommendations {profile_id}` → `ResultsV2`
  - `GET /api/recommendations/{id}`
  - `POST /api/recommendations/{id}/steer {code, action}` → recomputed `ResultsV2` (no new LLM calls for unchanged careers; explanations are reused by code)
  - `GET /api/recommendations/{id}/careers/{code}/path` → `list[PathStep]`
  - The share and public endpoints are unchanged in shape.

- [ ] **Step 1: Write the failing tests**

```python
def test_dismissing_all_strong_keeps_next_best_visible():
    res = apply_steering(SCORED, [SteerAction(code=c, action="less", at=T) for c in STRONG_CODES])
    tiers = assign_tiers(res)
    assert any(r.tier == "strong" for r in tiers if not r.dismissed)
    assert {r.code for r in res if r.dismissed} == set(STRONG_CODES)

def test_restore_undoes_dismissal():
    res = apply_steering(SCORED, [SteerAction(code="15-2051.00", action="less", at=T), SteerAction(code="15-2051.00", action="restore", at=T)])
    assert not next(r for r in res if r.code == "15-2051.00").dismissed

async def test_recommendation_without_groq_uses_templates(client, profile_id, monkeypatch):
    monkeypatch.setattr(settings, "groq_api_key", "")
    body = (await client.post("/api/recommendations", json={"profile_id": profile_id})).json()
    assert body["careers"] and all(c["explanation_source"] == "template" for c in body["careers"])
```

- [ ] **Step 2: Run to verify they fail.** → FAIL.
- [ ] **Step 3: Implement the pipeline, steering and endpoints.** Keep the existing per-IP rate limits (`20/hour` on create; give steer `60/hour`).
- [ ] **Step 4: Run the full backend suite.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(engine): recommendations v2 with steering`.

---

### Task 9: Wire the rest of the app and retire the old engine

**Files:**
- Modify: `backend/app/routers/export.py` + `templates/report.html`, `backend/app/services/chat/service.py`, `backend/app/routers/careers.py`
- Modify: `frontend/src/app/profile/page.tsx`, `frontend/src/app/results/[id]/page.tsx`, `frontend/src/app/r/[id]/page.tsx`, `frontend/src/lib/{api,schemas,types}.ts`, `frontend/src/app/page.tsx` (copy only)
- Create: `backend/alembic/versions/0007_drop_legacy.py`
- Delete: the retired files listed in File Structure, and their tests

**Interfaces:**
- **PDF:** tiers, evidence, explanation and learning path per career, plus the O*NET attribution line. No roadmap phases, no week counts.
- **Vantage context:** the profile (skills, RIASEC, work styles), the results' careers with evidence, and the steering history. The system prompt gains: "Only state facts present in the evidence; say when something is not in the data."
- `GET /api/careers/{code}` returns the O*NET occupation (title, family, description, tasks, job zone), for Phase 3's detail page.
- **Frontend (functional, current styling only; Phase 3 replaces the look):**
  - **Profile:** four steps.
    1. Skills (TagInput + resume import as today).
    2. Interests: questionnaire items from `GET /api/profiles/questionnaire`, rendered as Like / Not sure / Dislike, or six 1–7 sliders when `source == "direct"`.
    3. Work styles: one 1–5 slider per snapshot work style, from the same endpoint.
    4. Education.
  - **Results:** three tier sections; each career shows title, family, explanation, transferable skills, gaps, job-zone label, "More like this" / "Not for me" / "Restore", and an expandable learning path. "Not matched to O*NET" lists unmatched skills.
  - **Landing copy:** "Get your roadmap" becomes "See where you could thrive, with the evidence."
- Migration 0007 drops `careers`, the proposal and admin columns and tables, and `users` if unused. Delete `ADMIN_TOKEN` and `PROPOSE_THRESHOLD` from settings and `.env.example`.

- [ ] **Step 1: Update the existing API and export tests** to the v2 shapes. Add `test_pdf_contains_attribution` (the PDF text contains "O*NET" and "CC BY 4.0"). Run → FAIL.
- [ ] **Step 2: Implement the backend wiring, the PDF, Vantage and careers.** Run the backend suite → PASS.
- [ ] **Step 3: Implement the frontend changes.** Run `npm run lint && npx tsc --noEmit && npm run build` → PASS.
- [ ] **Step 4: Delete the retired code and add migration 0007.** Run the full backend suite and `ruff check app && black --check app` → PASS.
- [ ] **Step 5: Manual end-to-end with a real Groq key.**
  - Profile → results → steer → restore → learning path → Vantage question → PDF → share link.
  - Expected: all work; no week counts or invented times anywhere.
- [ ] **Step 6: Commit** `feat: wire the O*NET engine through the app and retire the old one`.

---

### Task 10: Persona evaluation (go/no-go)

**Files:**
- Create: `backend/eval/personas.yaml`, `backend/eval/run_eval.py`, `docs/eval/echelon-phase2-report.md`

**Interfaces:**
- Each persona in `personas.yaml`: `id`, `summary`, `profile` (a ProfileV2 body), `expect_strong_any: [O*NET codes]` (at least one must be Strong), `nonsense: [O*NET codes or families]` (must not appear in any tier).
- `run_eval.py` runs the pipeline in-process (no HTTP, `llm=None` so it is deterministic and free) and writes the report. For each persona the report gives:
  - each tier's careers with fit and components;
  - `PASS`/`FAIL` for `expect_strong_any`;
  - nonsense hits;
  - wildcard families versus strong families.

  The summary counts passes, nonsense hits, and personas with at least 1 wildcard from another family.

- [ ] **Step 1: Draft 12 personas.**
  - 6 students and 6 career switchers.
  - At least 4 non-tech: a nurse, a chef, a teacher, an electrician.
  - At least 2 with sparse profiles (fewer than 3 skills).
  - Include Saad-like (Python, ML, statistics; Investigative/Artistic), a graphic design student, and an accountant wanting change.
- [ ] **Step 2: STOP for owner review.** Send `personas.yaml` to Saad. He edits or approves the personas and their expectations. Do not tune anything before he approves (spec section 7).
- [ ] **Step 3: Run the evaluation** on the approved set with the starting config. Write the report.
- [ ] **Step 4: Tune `config.py` only**, never per-persona hacks, until:
  - all `expect_strong_any` pass;
  - zero nonsense hits;
  - ≥ 10 of 12 personas have at least one wildcard from another family.

  Record each config change and its effect in the report.
- [ ] **Step 5: STOP for go/no-go.** Saad reads the report and tries the app with his own profile. Phase 3 starts only on his "go". Commit `feat(engine): persona evaluation and calibrated thresholds` with the report.

---

### Task 11: Merge

- [ ] **Step 1:** CI green (backend, frontend, images).
- [ ] **Step 2:** Re-run Phase 1's bench (`backend/scripts/bench.py`, updated to the v2 endpoints) and append the numbers to `docs/perf/`. Recommendations should be faster than Phase 1, since one LLM call is gone and scoring is local.
- [ ] **Step 3:** Open a PR `Phase 2: O*NET-grounded engine` with the evaluation summary, then merge after review.
