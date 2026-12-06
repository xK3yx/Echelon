# Echelon Phase 2: persona evaluation (final)

Date: 2026-12-06. O*NET release 31.0. Round 2 followed your round-1 decision: B (the two engine changes) plus C (the new rule for the undecided persona), plus three held-out personas. Round 3 followed your round-2 "go": careers cut by a tier cap stay reachable ("Careers cut by a cap", below). Round 1 is summarised at the end of this front matter.

## Verdict

| Target | Tuning set (12) | Held-out set (3) |
|---|---|---|
| Every persona meets its expectation | **11/12**: the electrician fails | **3/3** |
| No nonsense career in any tier | **0 hits** | **0 hits** |
| A wildcard from another family | **11/12** (target ≥ 10) | **2/3**: the social worker gets no wildcard |

Round 1 scored 7/12, 0 and 9/12 on the same tuning set. Round 3 left these shown-tier numbers unchanged (re-run after the change: tuning 11/12, 0, 11/12; held-out 3/3, 0, 2/3). The held-out personas score about as well as the tuning set, so the engine is not just fitted to the 12. One target is still not met: the electrician, explained below. B does not fix it.

## What changed

The rules are in the spec addendum (`docs/superpowers/specs/2026-12-06-echelon-phase2-scoring-addendum.md`, commit f76171b).

1. **Blended skills score (B1).** The skills score is now half the old measure and half a new one:
   - the old measure is how much of the occupation's important skills the person covers;
   - the new one is how much of what the person brings the occupation rates important.

   A person with two skills no longer gets "short" occupations (Hosts, Ushers) just because they have few rated elements. Set in `config.SKILLS_BLEND = 0.5`.
2. **Education gate on Strong (B2).** A career cannot be Strong when its job zone is above the person's education:
   - high school: up to zone 3;
   - diploma or bachelor's: up to zone 4;
   - master's or PhD: up to zone 5.

   A gated career can still be Stretch or Wildcard, and its score does not change. The nursing switcher no longer gets Hospitalists as Strong.
3. **Sparse profiles (C).** A profile with fewer than 3 skills, or with interests less than 2 points apart on the 1–7 scale, is sparse. Its results carry the reasons, and the results page shows a notice (below). The undecided persona now passes if it has:
   - no nonsense careers;
   - at least one Stretch or Wildcard career;
   - the notice.
4. **Three held-out personas**: a social worker, a car mechanic and a marketing graduate.
   - They were written and their skills frozen with the AI matcher (15 of 15 matched) in commit 07b65f1, before the re-tune commit 0db4eeb.
   - They were never used to pick a value.
   - Their full results are in the second appendix.

All changes were built test-first. The backend suite passes 396 tests, and ruff, black, the frontend lint and the typecheck are clean.

## Config changes this round

| Setting | Round 1 | Round 2 | Why |
|---|---|---|---|
| Wildcard interest minimum | 0.75 | 0.70 | see below |
| Wildcard skills ceiling | 0.125 | 0.25 | the blend raises skills values, so 0.125 left almost no wildcards |
| Strong cap | 5 | 3 | back to the spec's starting value; 5 is no longer needed |
| Strong, Stretch, weights | – | unchanged | |

With the new engine and the round-1 thresholds, cross-family wildcards fell to 5/12. The two wildcard changes bring them back to 11/12.

One thing to know: Stretch is checked before Wildcard and takes careers with interest ≥ 0.75. So wildcards now come mostly from interest 0.70–0.75 with skills up to 0.25. They are slightly less interest-driven than Stretch, which fits "less obvious directions", but it is a design choice you may want to look at.

**Stability.** The chosen values sit in the middle of a flat region. Changing one value at a time, the tuning set stays at 11/12 with 0 nonsense, and cross-family stays at 11/12, except:

| Change from the chosen config | Tuning set (expect / nonsense / cross) | Held-out set |
|---|---|---|
| none (chosen) | 11 / 0 / 11 | 3 / 0 / 2 |
| Wildcard skills ceiling 0.20 | 11 / 0 / 9 | 3 / 0 / 1 |
| Wildcard interest 0.75 | 11 / 0 / 5 | 3 / 0 / 1 |
| Strong interest 0.85 | 10 / 0 / 11 (culinary fails) | 3 / 0 / 2 |

Two neighbours give the held-out set 3/3 cross-family: Wildcard interest 0.65, or skills ceiling 0.30. I did not pick them, because choosing by the held-out results would defeat their purpose.

## Where Data Scientists lands for your profile

For `student-data` (Python, Machine learning, Statistics, SQL, Data visualization; diploma):

- **Data Scientists is Strong, and first in the tier.** Its fit is 0.76, the highest of all 910 scored occupations (interest 0.86, skills 0.59, work style 0.91).
- The rest of Strong: Web and Digital Interface Designers, and Video Game Designers. Your Artistic rating of 6 lifts both.
- **Stretch:** Biostatisticians, Computer and Information Research Scientists, Statisticians, Software Developers.
- **Wildcards:** Microbiologists, Poets/Lyricists/Creative Writers, Human Factors Engineers.

Statisticians and Software Developers have a higher fit than the two designers, but they sit in Stretch. Their interest (0.78 and 0.76) is just under the Strong line of 0.80. Strong needs both high interest and enough skills, so ranking within the two tiers is by fit, but the tier boundary is by interest.

## The electrician: what fails, and whether B fixes it

**What fails.** The electrician's Strong tier is Elevator and Escalator Installers, HVAC Mechanics and Robotics Technicians. None of the expected careers is in it. Electricians qualifies for Strong on every rule:
- interest 0.99;
- skills 0.33 (line: 0.15);
- job zone 3 (diploma allows up to 4).

But it ranks 22nd on fit (0.70 against 0.73–0.74 for the three shown), and the Strong cap is 3. 172 careers pass every Strong rule for this persona. In round 2 a career cut by the cap was dropped, so **Electricians did not appear anywhere in the results**. Since round 3 it is in the search (see below).

**Root cause.** O*NET 31.0 has no electrical-specific skill or knowledge element. The persona's skills ("Electrical wiring", "Electrical codes", "Solar panel installation") match generic elements: Installation, Repairing, Troubleshooting, Equipment Maintenance, and Building and Construction. Dozens of trades rate those as important, so nothing in the skills score separates Electricians from HVAC or elevator work.

**Does B fix it? No.** The blend raised Electricians' skills score, but it raised the other trades' scores just as much. The education gate does not apply, because every one of these trades is zone 2–3.

**Decided at round 2:** careers cut by a cap now stay reachable (round 3, below). Electricians is still not shown, but typing "electric" in the results search finds it, together with Solar Photovoltaic Installers and Power-Line Installers. Loading O*NET's detailed work activities, the real fix, is parked as an open issue. The electrician is accepted as the one failing persona.

## The undecided persona and its notice

`student-undecided-sparse` (one skill, "Customer service"; interests 4/4/4/5/4/4) passes the new rule:
- 0 nonsense;
- 4 Stretch careers (social work and counselling);
- both hints.

It still has a Strong tier (Nannies, Teaching Assistants, Tour Guides), and no wildcard.

**Where the nudge appears.** On the owner's results page (`/results/<id>`), between the page heading and the Strong tier. It never appears on the public share page (`/r/<id>`). Code: `frontend/src/app/results/[id]/page.tsx`, the `SparseNotice` component; the condition is around line 262. For this profile it reads:

> **Your results are broad**
> They are broad because you listed only one skill and you rated your interests about the same. Add more skills, or rate the interests you care about higher or lower for sharper matches. *Start a new profile*

Screenshots from the live app: `docs/eval/sparse-notice-dark.jpg` and `docs/eval/sparse-notice-light.jpg`.

The notice names only the reasons that apply, with the real skill count ("no skills", "only one skill", "only two skills"). The link goes to `/profile`. It is a labelled section, not an alert. Checked in both themes. In the light theme the muted text is #65758B on white, about 4.7:1, which passes WCAG AA at 14 px.

## Held-out personas

| Persona | Expected career in Strong | Nonsense | Cross-family wildcard |
|---|---|---|---|
| Social worker | yes: Child, Family and School Social Workers is first, plus Social and Human Service Assistants | 0 | no: no career met the Wildcard rule outside Education and social |
| Car mechanic | yes: Aircraft Mechanics, third in Strong. Automotive Service Technicians is not in Strong, but is first in Stretch's "Show more" | 0 | yes |
| Marketing graduate | yes: Public Relations Specialists, first in Strong | 0 | yes |

The mechanic passes on a close relative, not on the car-mechanic code itself. It is the same pattern as the electrician: generic mechanical elements are shared across repair trades. The social worker getting no wildcard was accepted at round 2.

## Careers cut by a cap (round 3)

The rules are in spec addendum section D (commit 3c9f935).

- **Shown tiers are unchanged.** Strong 3, Stretch 4, Wildcard 3. The chart (Phase 3) plots only these.
- **Show more.** Careers past a cap become reserve careers. Strong's go to Stretch's reserve, Stretch's stay in Stretch's, and Wildcard's stay in Wildcard's, each ranked by fit. "Show more" under Stretch and under Wildcard reveals up to 12 of them as full cards, with template explanations and no LLM calls.
- **Search.** "Find a career in your results" on the owner's results page searches every career that passed a tier's rules: shown, in Show more, or beyond it. Careers beyond the 12 load their card on demand, learning path included. The public share page has Show more but no search, and its payload leaves out the search index.
- **Tested invariant.** Every non-dismissed career that passes a tier's rules is shown, in Show more, or in the search index. The test computes the passing set from the tier rules, independently of the tiering code, at both engine level and API level.

Where the trades' expected careers land now:

| Persona | Career | Where |
|---|---|---|
| Electrician | Electricians (47-2111.00) | search only: 19th in Stretch's reserve (Show more holds 12) |
| Electrician | Solar Photovoltaic Installers | search only: 16th |
| Electrician | Power-Line Installers | search only: 44th |
| Mechanic (held-out) | Automotive Service Technicians | Show more under Stretch, 1st |
| Mechanic (held-out) | Bus and Truck Mechanics | Show more under Stretch, 11th |

A rich profile now stores about 85–95 KB of results, against roughly 15–20 KB before. Most of the difference is the 24 Show-more cards with full evidence; the search index of about 270 entries is around 30 KB.

**Nonsense in the reserves.** The reserves are reported but not judged, because they hold everything that passed. One nonsense career turned up across all 15 personas: Nurse Practitioners, in Stretch's reserve for the undecided persona (a school leaver). It is zone 5. The education gate blocks it from Strong, but by design it can still be Stretch. See "Open issues".

## Open issues

These are accepted or parked, not blockers:

1. **Load O*NET's detailed work activities for the trades** (parked follow-up). O*NET has no electrical- or automotive-specific skill element, so trade skills land on generic elements shared by dozens of trades. That causes the electrician's failure and the mechanic's near miss. Detailed work activities (for example "Install electrical wiring") would separate them. This needs a new data load and a matcher change.
2. **Wildcards mostly come from just below the Stretch line** (revisit after Phase 3). Stretch takes interest ≥ 0.75 first, so wildcards are mostly interest 0.70–0.75 with skills up to 0.25.
3. **The education gate only covers Strong.** A zone-5 career can be Stretch for a school leaver (Nurse Practitioners for the undecided persona, in Show more or search). Extending the gate to Stretch would be a small, separate scoring decision.
4. **Result size** grew to about 90 KB for a rich profile (see above). This is fine for Postgres JSONB and the API. Revisit if it shows up in page-load numbers.
5. **The electrician** remains the one tuning persona that fails its expectation (accepted at round 2).

## Other things you should know

- **Explanations still have the known wording problems** from the deferred list. For the undecided profile the text says "your 4 transferable skills in Customer service" (one skill that maps to 4 elements), and "The job zone is 2". Both are on the final-review fix list.
- **The tuning tools now share the eval's judging.** `grid_search.py` uses `run_eval`'s own pass, nonsense and wildcard functions, so the two cannot drift apart.
- The localhost:3000 stack runs this round's engine, config and notice.

## Round 1, in brief

Tuning `config.py` alone reached 7/12, 0 nonsense, 9/12. Two causes:
- the skills score favoured short occupations;
- education was ignored.

Round 1 also fixed the skill matcher and froze the AI matches (`backend/eval/normalised_skills.json`, 44 of 44 matched). Both still apply.

Other notes from round 1 that still apply:
- 13 O*NET occupations have no skill ratings and are not scored, among them Financial and Investment Analysts.
- Production LLM normalisation calls should be batched; this is on the final-review list.

## How to reproduce

```
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d backend
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec backend python -m eval.run_eval
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec backend python -m eval.run_eval --personas eval/personas_holdout.yaml --out eval/reports/echelon-phase2-holdout.md
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec backend python -m eval.grid_search
```

The generated reports have a "Nonsense in reserves" column. It is reported and not counted in the verdicts.

The full generated results follow: first the 12 tuning personas, then the 3 held-out personas.

---

## Appendix A: tuning personas (generated)

- Date: 2026-12-06
- O*NET release: 31.0
- Git: unavailable
- Skills normalised once with the AI matcher (openai/gpt-oss-20b, frozen 2026-12-06, release 31.0) from eval/normalised_skills.json
- Config (`app/engine/config.py`):
  - `WEIGHTS` = `{'interest': 0.4, 'skills': 0.4, 'work_style': 0.2}`
  - `STRONG` = `{'skills_min': 0.15, 'interest_min': 0.8}`
  - `STRETCH` = `{'interest_min': 0.75, 'skills_min': 0.125}`
  - `WILDCARD` = `{'interest_min': 0.7, 'work_style_min': 0.75, 'skills_max': 0.25}`
  - `CAPS` = `{'strong': 3, 'stretch': 4, 'wildcard': 3}`

### Summary

| Persona | Expect Strong | Nonsense hits | Unmatched skills | Strong / Stretch / Wildcard | Cross-family wildcard | Nonsense in reserves |
|---|---|---|---|---|---|---|
| student-data | PASS | 0 | 0 | 3 / 4 / 3 | yes | 0 |
| student-graphic-design | PASS | 0 | 0 | 3 / 4 / 1 | yes | 0 |
| student-nursing | PASS | 0 | 0 | 3 / 4 / 3 | yes | 0 |
| student-culinary-sparse | PASS | 0 | 0 | 3 / 4 / 3 | yes | 0 |
| student-teaching | PASS | 0 | 0 | 3 / 4 / 2 | yes | 0 |
| student-undecided-sparse | PASS | 0 | 0 | 3 / 4 / 0 | no | 1 |
| switcher-accountant | PASS | 0 | 0 | 3 / 4 / 3 | yes | 0 |
| switcher-nurse | PASS | 0 | 0 | 3 / 4 / 3 | yes | 0 |
| switcher-chef | PASS | 0 | 0 | 1 / 4 / 3 | yes | 0 |
| switcher-teacher | PASS | 0 | 0 | 3 / 4 / 1 | yes | 0 |
| switcher-electrician | FAIL | 0 | 0 | 3 / 4 / 3 | yes | 0 |
| switcher-retail-sparse | PASS | 0 | 0 | 3 / 4 / 2 | yes | 0 |

**Expect Strong passes 11/12. Nonsense hits: 0. Personas with a cross-family wildcard: 11/12.**

Nonsense in reserves: 1. These are careers past a tier's cap, kept reachable by Show more and search; they are reported, not judged.

Targets: all expectations met, nonsense 0, cross-family wildcard >= 10/12 -> expectations met 11/12 NOT MET, nonsense 0 MET, cross-family 11/12 MET; overall NOT MET

Note: when the Strong tier is non-empty, `assign_tiers` already excludes wildcards from Strong families, so the cross-family metric is then a presence check for a wildcard. The empty-basis case (no Strong and no Stretch) counts as "no"; please confirm that choice.

### student-data

Diploma IT student who loves data work and design; Python, ML and statistics. Investigative and Artistic, curious, likes working alone.

Rule: strong. Hints: none.

Expect Strong (any of): 15-2051.00, 15-2041.00, 15-1221.00, 15-2031.00, 15-1252.00 -> **PASS**

#### Normalised skills

- Python -> Programming, Computers and Electronics; tech: Python
- Machine learning -> Programming, Computers and Electronics, Mathematics; tech: Keras, PyTorch, Scikit-learn, TensorFlow
- Statistics -> Computers and Electronics, Mathematics; tech: STATISTICA
- SQL -> Computers and Electronics; tech: Structured query language SQL
- Data visualization -> Computers and Electronics, Mathematics; tech: Microsoft Power BI, Tableau

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 15-2051.00 | Data Scientists | Computing and maths | 0.76 | 0.86 | 0.59 | 0.91 |
| 15-1255.00 | Web and Digital Interface Designers | Computing and maths | 0.67 | 0.92 | 0.33 | 0.83 |
| 15-1255.01 | Video Game Designers | Computing and maths | 0.67 | 0.82 | 0.45 | 0.81 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 15-2041.01 | Biostatisticians | Computing and maths | 0.72 | 0.88 | 0.48 | 0.89 |
| 15-1221.00 | Computer and Information Research Scientists | Computing and maths | 0.72 | 0.82 | 0.54 | 0.89 |
| 15-2041.00 | Statisticians | Computing and maths | 0.70 | 0.78 | 0.52 | 0.92 |
| 15-1252.00 | Software Developers | Computing and maths | 0.70 | 0.76 | 0.56 | 0.85 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 19-1022.00 | Microbiologists | Engineering and science | 0.56 | 0.71 | 0.23 | 0.90 |
| 27-3043.05 | Poets, Lyricists and Creative Writers | Arts, design and media | 0.56 | 0.83 | 0.12 | 0.88 |
| 17-2112.01 | Human Factors Engineers and Ergonomists | Engineering and science | 0.55 | 0.73 | 0.23 | 0.81 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Engineering and science, Arts, design and media. Strong families: Computing and maths. Cross-family wildcard: yes.

### student-graphic-design

Graphic design student with the Adobe tools and Figma. Strongly Artistic, some Enterprising, optimistic.

Rule: strong. Hints: none.

Expect Strong (any of): 27-1024.00, 15-1255.00, 27-1011.00, 27-1021.00 -> **PASS**

#### Normalised skills

- Adobe Photoshop -> Design, Communications and Media; tech: Adobe Photoshop
- Adobe Illustrator -> Design, Communications and Media; tech: Adobe Illustrator
- Typography -> Design, Fine Arts, Communications and Media
- Drawing -> Design, Fine Arts
- Figma -> none; tech: Figma

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 27-1024.00 | Graphic Designers | Arts, design and media | 0.76 | 0.92 | 0.56 | 0.85 |
| 27-1011.00 | Art Directors | Arts, design and media | 0.74 | 0.95 | 0.51 | 0.77 |
| 27-1013.00 | Fine Artists, Including Painters, Sculptors, and Illustrators | Arts, design and media | 0.74 | 0.94 | 0.46 | 0.89 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 27-1027.00 | Set and Exhibit Designers | Arts, design and media | 0.75 | 0.97 | 0.51 | 0.81 |
| 27-1012.00 | Craft Artists | Arts, design and media | 0.62 | 0.80 | 0.32 | 0.88 |
| 27-3041.00 | Editors | Arts, design and media | 0.60 | 0.76 | 0.35 | 0.76 |
| 39-3092.00 | Costume Attendants | Education and social | 0.57 | 0.76 | 0.28 | 0.78 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 41-9012.00 | Models | Business and finance | 0.52 | 0.90 | 0.00 | 0.82 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Business and finance. Strong families: Arts, design and media. Cross-family wildcard: yes.

### student-nursing

Nursing student, caring and cooperative. Social first, some Investigative.

Rule: strong. Hints: none.

Expect Strong (any of): 29-1141.00, 29-1171.00, 29-1071.00, 31-2021.00 -> **PASS**

#### Normalised skills

- Patient care -> Coordination, Service Orientation, Medicine and Dentistry, Therapy and Counseling
- First aid -> Biology, Medicine and Dentistry, Therapy and Counseling
- Anatomy -> Biology, Medicine and Dentistry
- Communication -> Active Listening, Writing, Speaking

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 31-2021.00 | Physical Therapist Assistants | Health | 0.74 | 0.96 | 0.46 | 0.86 |
| 29-2053.00 | Psychiatric Technicians | Health | 0.73 | 0.99 | 0.41 | 0.85 |
| 29-1141.03 | Critical Care Nurses | Health | 0.73 | 0.94 | 0.48 | 0.81 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 29-1161.00 | Nurse Midwives | Health | 0.75 | 0.98 | 0.51 | 0.80 |
| 29-1229.02 | Hospitalists | Health | 0.75 | 0.97 | 0.51 | 0.79 |
| 29-1122.00 | Occupational Therapists | Health | 0.74 | 0.96 | 0.50 | 0.81 |
| 29-1071.00 | Physician Assistants | Health | 0.74 | 0.94 | 0.50 | 0.81 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 53-6061.00 | Passenger Attendants | Trades, services and technical | 0.58 | 0.75 | 0.24 | 0.91 |
| 53-3051.00 | Bus Drivers, School | Trades, services and technical | 0.56 | 0.72 | 0.23 | 0.92 |
| 43-4081.00 | Hotel, Motel, and Resort Desk Clerks | Business and finance | 0.56 | 0.70 | 0.25 | 0.89 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Business and finance, Trades, services and technical. Strong families: Health. Cross-family wildcard: yes.

### student-culinary-sparse

Sparse profile: school leaver who cooks and bakes. Realistic and Artistic.

Rule: strong. Hints: few_skills.

Expect Strong (any of): 35-1011.00, 35-2014.00, 51-3011.00, 11-9051.00 -> **PASS**

#### Normalised skills

- Cooking -> Food Production
- Baking -> Equipment Maintenance, Production and Processing, Food Production

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 51-9123.00 | Painting, Coating, and Decorating Workers | Trades, services and technical | 0.73 | 0.89 | 0.49 | 0.90 |
| 51-9031.00 | Cutters and Trimmers, Hand | Trades, services and technical | 0.70 | 0.83 | 0.49 | 0.85 |
| 51-3011.00 | Bakers | Trades, services and technical | 0.66 | 0.83 | 0.35 | 0.92 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 51-3023.00 | Slaughterers and Meat Packers | Trades, services and technical | 0.64 | 0.77 | 0.40 | 0.86 |
| 51-6052.00 | Tailors, Dressmakers, and Custom Sewers | Trades, services and technical | 0.62 | 0.96 | 0.14 | 0.91 |
| 51-3092.00 | Food Batchmakers | Trades, services and technical | 0.62 | 0.76 | 0.33 | 0.90 |
| 51-9198.00 | Helpers--Production Workers | Trades, services and technical | 0.61 | 0.76 | 0.31 | 0.90 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 27-4021.00 | Photographers | Arts, design and media | 0.59 | 0.93 | 0.12 | 0.86 |
| 27-1022.00 | Fashion Designers | Arts, design and media | 0.56 | 0.87 | 0.11 | 0.82 |
| 27-1026.00 | Merchandise Displayers and Window Trimmers | Arts, design and media | 0.55 | 0.95 | 0.00 | 0.88 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Arts, design and media. Strong families: Trades, services and technical. Cross-family wildcard: yes.

### student-teaching

Education student, maths subject, mentors younger pupils. Social and warm.

Rule: strong. Hints: none.

Expect Strong (any of): 25-2021.00, 25-2031.00, 25-9031.00, 21-1012.00, 13-1151.00 -> **PASS**

#### Normalised skills

- Lesson planning -> Instructing, Education and Training
- Public speaking -> Speaking, Critical Thinking, Persuasion, Judgment and Decision Making
- Mathematics -> Mathematics
- Mentoring -> Instructing, Management of Personnel Resources

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 13-1151.00 | Training and Development Specialists | Business and finance | 0.73 | 0.98 | 0.43 | 0.84 |
| 25-2032.00 | Career/Technical Education Teachers, Secondary School | Education and social | 0.72 | 0.94 | 0.42 | 0.87 |
| 21-1094.00 | Community Health Workers | Education and social | 0.72 | 0.97 | 0.38 | 0.90 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 11-9032.00 | Education Administrators, Kindergarten through Secondary | Business and finance | 0.72 | 0.89 | 0.50 | 0.84 |
| 25-9031.00 | Instructional Coordinators | Education and social | 0.72 | 0.99 | 0.40 | 0.83 |
| 21-1023.00 | Mental Health and Substance Abuse Social Workers | Education and social | 0.72 | 0.97 | 0.38 | 0.90 |
| 21-2011.00 | Clergy | Education and social | 0.72 | 0.93 | 0.41 | 0.89 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 35-9031.00 | Hosts and Hostesses, Restaurant, Lounge, and Coffee Shop | Trades, services and technical | 0.50 | 0.73 | 0.09 | 0.86 |
| 33-9094.00 | School Bus Monitors | Public service and law | 0.50 | 0.72 | 0.08 | 0.89 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Trades, services and technical, Public service and law. Strong families: Education and social, Business and finance. Cross-family wildcard: yes.

### student-undecided-sparse

Sparse profile: school leaver with a part-time customer service job and no clear direction. Interests mostly flat, slightly Social.

Rule: sparse. Hints: few_skills, flat_interests.

Sparse rule: no nonsense MET, a Stretch or Wildcard career MET, a profile hint MET -> **PASS**

#### Normalised skills

- Customer service -> Active Listening, Coordination, Service Orientation, Customer and Personal Service

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 39-9011.01 | Nannies | Education and social | 0.73 | 0.97 | 0.41 | 0.86 |
| 25-9042.00 | Teaching Assistants, Preschool, Elementary, Middle, and Secondary School, Except Special Education | Education and social | 0.72 | 0.95 | 0.41 | 0.87 |
| 39-7011.00 | Tour Guides and Escorts | Education and social | 0.72 | 0.95 | 0.43 | 0.85 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 21-1021.00 | Child, Family, and School Social Workers | Education and social | 0.73 | 0.96 | 0.47 | 0.80 |
| 21-1011.00 | Substance Abuse and Behavioral Disorder Counselors | Education and social | 0.72 | 0.95 | 0.43 | 0.83 |
| 29-1125.00 | Recreational Therapists | Health | 0.72 | 0.95 | 0.46 | 0.79 |
| 21-1015.00 | Rehabilitation Counselors | Education and social | 0.72 | 0.94 | 0.45 | 0.82 |

#### Wildcard

_none_

#### Nonsense hits

_none_

#### Nonsense in reserves

- 29-1171.00 Nurse Practitioners (Health, more in stretch)

Wildcard families: none. Strong families: Education and social. Cross-family wildcard: no.

### switcher-accountant

Accountant of eight years who wants a change but keeps the numbers. Conventional and Enterprising, curious.

Rule: strong. Hints: none.

Expect Strong (any of): 13-2011.00, 13-2031.00, 13-1111.00, 13-2052.00 -> **PASS**

#### Normalised skills

- Accounting -> Management of Financial Resources, Economics and Accounting
- Microsoft Excel -> none; tech: Microsoft Excel
- Financial reporting -> Complex Problem Solving, Management of Financial Resources, Economics and Accounting
- Auditing -> Management of Financial Resources, Management of Material Resources, Management of Personnel Resources, Economics and Accounting
- Budgeting -> Judgment and Decision Making, Management of Financial Resources, Economics and Accounting
- Tax preparation -> Complex Problem Solving, Judgment and Decision Making, Management of Financial Resources, Economics and Accounting

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 11-3031.01 | Treasurers and Controllers | Business and finance | 0.70 | 0.88 | 0.42 | 0.88 |
| 15-1299.09 | Information Technology Project Managers | Computing and maths | 0.69 | 0.94 | 0.39 | 0.80 |
| 13-2031.00 | Budget Analysts | Business and finance | 0.69 | 0.92 | 0.33 | 0.93 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 11-1011.00 | Chief Executives | Business and finance | 0.71 | 0.90 | 0.50 | 0.76 |
| 11-3061.00 | Purchasing Managers | Business and finance | 0.65 | 0.78 | 0.41 | 0.86 |
| 11-9032.00 | Education Administrators, Kindergarten through Secondary | Business and finance | 0.65 | 0.85 | 0.39 | 0.74 |
| 23-1021.00 | Administrative Law Judges, Adjudicators, and Hearing Officers | Public service and law | 0.64 | 0.98 | 0.19 | 0.88 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 25-1063.00 | Economics Teachers, Postsecondary | Education and social | 0.56 | 0.74 | 0.25 | 0.82 |
| 33-1012.00 | First-Line Supervisors of Police and Detectives | Public service and law | 0.56 | 0.75 | 0.24 | 0.82 |
| 19-1041.00 | Epidemiologists | Engineering and science | 0.55 | 0.73 | 0.24 | 0.81 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Engineering and science, Education and social, Public service and law. Strong families: Computing and maths, Business and finance. Cross-family wildcard: yes.

### switcher-nurse

Registered nurse leaving ward work. Social and Investigative, empathetic, wants to keep using clinical knowledge.

Rule: strong. Hints: none.

Expect Strong (any of): 29-1141.00, 29-1171.00, 21-1091.00, 29-9092.00, 11-9111.00 -> **PASS**

#### Normalised skills

- Patient care -> Coordination, Service Orientation, Medicine and Dentistry, Therapy and Counseling
- Medication administration -> Operation and Control, Medicine and Dentistry
- Triage -> Coordination, Complex Problem Solving, Troubleshooting, Judgment and Decision Making
- Electronic health records -> Programming, Operation and Control, Systems Analysis, Computers and Electronics
- Patient education -> Writing, Mathematics, Active Learning, Instructing

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 21-1094.00 | Community Health Workers | Education and social | 0.71 | 0.94 | 0.40 | 0.87 |
| 29-1141.01 | Acute Care Nurses | Health | 0.70 | 0.90 | 0.40 | 0.90 |
| 29-1141.00 | Registered Nurses | Health | 0.69 | 0.93 | 0.36 | 0.90 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 29-1229.02 | Hospitalists | Health | 0.74 | 0.97 | 0.43 | 0.88 |
| 29-1031.00 | Dietitians and Nutritionists | Health | 0.73 | 0.98 | 0.41 | 0.87 |
| 29-1161.00 | Nurse Midwives | Health | 0.72 | 0.97 | 0.38 | 0.90 |
| 29-1141.04 | Clinical Nurse Specialists | Health | 0.72 | 0.99 | 0.37 | 0.86 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 13-1071.00 | Human Resources Specialists | Business and finance | 0.56 | 0.72 | 0.25 | 0.87 |
| 23-2011.00 | Paralegals and Legal Assistants | Public service and law | 0.56 | 0.75 | 0.24 | 0.84 |
| 13-2072.00 | Loan Officers | Business and finance | 0.55 | 0.72 | 0.23 | 0.87 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Business and finance, Public service and law. Strong families: Health, Education and social. Cross-family wildcard: yes.

### switcher-chef

Head chef tired of kitchen hours. Realistic, Enterprising and Artistic, leads a team.

Rule: strong. Hints: none.

Expect Strong (any of): 35-1011.00, 11-9051.00, 13-1121.00 -> **PASS**

#### Normalised skills

- Cooking -> Food Production
- Menu planning -> Operations Analysis, Food Production
- Food safety -> Equipment Maintenance, Quality Control Analysis, Production and Processing, Food Production
- Kitchen management -> Management of Financial Resources, Management of Material Resources, Management of Personnel Resources, Food Production
- Inventory control -> Operations Analysis, Operations Monitoring, Management of Material Resources

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 35-1011.00 | Chefs and Head Cooks | Trades, services and technical | 0.65 | 0.88 | 0.29 | 0.89 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 11-9021.00 | Construction Managers | Business and finance | 0.59 | 0.77 | 0.27 | 0.89 |
| 45-1011.00 | First-Line Supervisors of Farming, Fishing, and Forestry Workers | Trades, services and technical | 0.58 | 0.79 | 0.23 | 0.88 |
| 11-9013.00 | Farmers, Ranchers, and Other Agricultural Managers | Business and finance | 0.58 | 0.76 | 0.23 | 0.92 |
| 51-3011.00 | Bakers | Trades, services and technical | 0.56 | 0.76 | 0.23 | 0.83 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 27-1023.00 | Floral Designers | Arts, design and media | 0.57 | 0.92 | 0.08 | 0.83 |
| 27-2012.05 | Media Technical Directors/Managers | Arts, design and media | 0.56 | 0.87 | 0.09 | 0.89 |
| 27-1026.00 | Merchandise Displayers and Window Trimmers | Arts, design and media | 0.56 | 0.96 | 0.00 | 0.87 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Arts, design and media. Strong families: Trades, services and technical. Cross-family wildcard: yes.

### switcher-teacher

Secondary maths teacher looking beyond the classroom. Social and Investigative, organised.

Rule: strong. Hints: none.

Expect Strong (any of): 25-2031.00, 25-9031.00, 13-1151.00, 11-3131.00, 21-1012.00 -> **PASS**

#### Normalised skills

- Teaching -> Active Learning, Instructing, Education and Training
- Curriculum development -> Learning Strategies, Instructing, Education and Training
- Mathematics -> Mathematics
- Classroom management -> Coordination, Instructing, Management of Personnel Resources
- Public speaking -> Speaking, Critical Thinking, Persuasion, Judgment and Decision Making

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 13-1151.00 | Training and Development Specialists | Business and finance | 0.76 | 0.98 | 0.48 | 0.85 |
| 25-9031.00 | Instructional Coordinators | Education and social | 0.74 | 0.98 | 0.46 | 0.85 |
| 25-1112.00 | Law Teachers, Postsecondary | Education and social | 0.74 | 0.97 | 0.45 | 0.87 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 29-1229.05 | Preventive Medicine Physicians | Health | 0.67 | 0.78 | 0.48 | 0.84 |
| 11-3131.00 | Training and Development Managers | Business and finance | 0.67 | 0.78 | 0.47 | 0.84 |
| 29-1141.01 | Acute Care Nurses | Health | 0.67 | 0.76 | 0.47 | 0.88 |
| 29-1122.00 | Occupational Therapists | Health | 0.66 | 0.80 | 0.45 | 0.84 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 23-2011.00 | Paralegals and Legal Assistants | Public service and law | 0.54 | 0.72 | 0.18 | 0.88 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Public service and law. Strong families: Education and social, Business and finance. Cross-family wildcard: yes.

### switcher-electrician

Electrician of ten years interested in renewables. Strongly Realistic, practical, some Investigative.

Rule: strong. Hints: none.

Expect Strong (any of): 47-2111.00, 47-2231.00, 49-9051.00, 47-1011.03, 49-9081.00 -> **FAIL**

#### Normalised skills

- Electrical wiring -> Installation, Equipment Maintenance, Troubleshooting, Repairing
- Blueprint reading -> Engineering and Technology, Design, Building and Construction
- Troubleshooting -> Troubleshooting
- Electrical codes -> Computers and Electronics, Engineering and Technology, Design, Building and Construction
- Solar panel installation -> Equipment Selection, Installation, Equipment Maintenance, Troubleshooting

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 47-4021.00 | Elevator and Escalator Installers and Repairers | Trades, services and technical | 0.74 | 0.98 | 0.41 | 0.90 |
| 49-9021.00 | Heating, Air Conditioning, and Refrigeration Mechanics and Installers | Trades, services and technical | 0.73 | 0.98 | 0.42 | 0.88 |
| 17-3024.01 | Robotics Technicians | Engineering and science | 0.73 | 0.98 | 0.42 | 0.86 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 49-9096.00 | Riggers | Trades, services and technical | 0.63 | 0.99 | 0.15 | 0.87 |
| 47-2073.00 | Operating Engineers and Other Construction Equipment Operators | Trades, services and technical | 0.63 | 0.99 | 0.14 | 0.89 |
| 47-5012.00 | Rotary Drill Operators, Oil and Gas | Trades, services and technical | 0.62 | 1.00 | 0.13 | 0.85 |
| 47-5044.00 | Loading and Moving Machine Operators, Underground Mining | Trades, services and technical | 0.62 | 0.98 | 0.14 | 0.87 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 31-9093.00 | Medical Equipment Preparers | Health | 0.57 | 0.93 | 0.05 | 0.88 |
| 39-3021.00 | Motion Picture Projectionists | Education and social | 0.56 | 0.88 | 0.10 | 0.86 |
| 27-4011.00 | Audio and Video Technicians | Arts, design and media | 0.56 | 0.89 | 0.11 | 0.82 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Health, Education and social, Arts, design and media. Strong families: Engineering and science, Trades, services and technical. Cross-family wildcard: yes.

### switcher-retail-sparse

Sparse profile: retail worker of five years who wants something better. Enterprising and Social.

Rule: strong. Hints: few_skills.

Expect Strong (any of): 41-3091.00, 41-1011.00, 41-9022.00, 41-2031.00 -> **PASS**

#### Normalised skills

- Sales -> Coordination, Persuasion, Negotiation, Sales and Marketing
- Customer service -> Active Listening, Coordination, Service Orientation, Customer and Personal Service

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 41-9022.00 | Real Estate Sales Agents | Business and finance | 0.75 | 0.94 | 0.49 | 0.89 |
| 39-7012.00 | Travel Guides | Education and social | 0.75 | 0.95 | 0.50 | 0.85 |
| 11-9179.02 | Spa Managers | Business and finance | 0.75 | 0.96 | 0.47 | 0.87 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 13-1011.00 | Agents and Business Managers of Artists, Performers, and Athletes | Business and finance | 0.74 | 0.94 | 0.49 | 0.85 |
| 13-1131.00 | Fundraisers | Business and finance | 0.74 | 0.95 | 0.48 | 0.86 |
| 11-9081.00 | Lodging Managers | Business and finance | 0.74 | 0.94 | 0.47 | 0.87 |
| 41-4012.00 | Sales Representatives, Wholesale and Manufacturing, Except Technical and Scientific Products | Business and finance | 0.74 | 0.88 | 0.51 | 0.90 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 53-1041.00 | Aircraft Cargo Handling Supervisors | Trades, services and technical | 0.55 | 0.74 | 0.20 | 0.84 |
| 27-2012.05 | Media Technical Directors/Managers | Arts, design and media | 0.55 | 0.72 | 0.25 | 0.79 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Arts, design and media, Trades, services and technical. Strong families: Education and social, Business and finance. Cross-family wildcard: yes.

## Appendix B: held-out personas (generated)

- Date: 2026-12-06
- O*NET release: 31.0
- Git: unavailable
- Skills normalised once with the AI matcher (openai/gpt-oss-20b, frozen 2026-12-06, release 31.0) from eval/normalised_skills_holdout.json
- Config (`app/engine/config.py`):
  - `WEIGHTS` = `{'interest': 0.4, 'skills': 0.4, 'work_style': 0.2}`
  - `STRONG` = `{'skills_min': 0.15, 'interest_min': 0.8}`
  - `STRETCH` = `{'interest_min': 0.75, 'skills_min': 0.125}`
  - `WILDCARD` = `{'interest_min': 0.7, 'work_style_min': 0.75, 'skills_max': 0.25}`
  - `CAPS` = `{'strong': 3, 'stretch': 4, 'wildcard': 3}`

### Summary

| Persona | Expect Strong | Nonsense hits | Unmatched skills | Strong / Stretch / Wildcard | Cross-family wildcard | Nonsense in reserves |
|---|---|---|---|---|---|---|
| holdout-social-worker | PASS | 0 | 0 | 3 / 4 / 0 | no | 0 |
| holdout-mechanic | PASS | 0 | 0 | 3 / 4 / 3 | yes | 0 |
| holdout-marketing | PASS | 0 | 0 | 3 / 4 / 1 | yes | 0 |

**Expect Strong passes 3/3. Nonsense hits: 0. Personas with a cross-family wildcard: 2/3.**

Nonsense in reserves: 0. These are careers past a tier's cap, kept reachable by Show more and search; they are reported, not judged.

Targets: all expectations met, nonsense 0, cross-family wildcard >= 10/12 -> expectations met 3/3 MET, nonsense 0 MET, cross-family 2/3 NOT MET; overall NOT MET

Note: when the Strong tier is non-empty, `assign_tiers` already excludes wildcards from Strong families, so the cross-family metric is then a presence check for a wildcard. The empty-basis case (no Strong and no Stretch) counts as "no"; please confirm that choice.

### holdout-social-worker

Social work graduate who did placements in family support. Strongly Social, empathetic and cooperative.

Rule: strong. Hints: none.

Expect Strong (any of): 21-1021.00, 21-1093.00, 21-1022.00, 21-1023.00 -> **PASS**

#### Normalised skills

- Case management -> Coordination, Judgment and Decision Making, Management of Material Resources, Management of Personnel Resources
- Counseling -> Therapy and Counseling
- Crisis intervention -> Social Perceptiveness, Service Orientation, Judgment and Decision Making, Therapy and Counseling
- Report writing -> Writing
- Active listening -> Active Listening

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 21-1021.00 | Child, Family, and School Social Workers | Education and social | 0.74 | 0.99 | 0.42 | 0.91 |
| 21-1094.00 | Community Health Workers | Education and social | 0.74 | 0.99 | 0.41 | 0.89 |
| 21-1093.00 | Social and Human Service Assistants | Education and social | 0.73 | 0.97 | 0.40 | 0.91 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 21-1022.00 | Healthcare Social Workers | Education and social | 0.75 | 0.97 | 0.46 | 0.90 |
| 21-1014.00 | Mental Health Counselors | Education and social | 0.75 | 0.98 | 0.44 | 0.92 |
| 21-1023.00 | Mental Health and Substance Abuse Social Workers | Education and social | 0.75 | 0.97 | 0.44 | 0.91 |
| 21-1011.00 | Substance Abuse and Behavioral Disorder Counselors | Education and social | 0.74 | 0.99 | 0.41 | 0.90 |

#### Wildcard

_none_

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: none. Strong families: Education and social. Cross-family wildcard: no.

### holdout-mechanic

Car mechanic with a trade diploma, works on engines and brakes and runs the diagnostic scanner. Realistic first, some Conventional, likes hands-on work.

Rule: strong. Hints: none.

Expect Strong (any of): 49-3023.00, 49-3031.00, 49-3021.00, 49-3011.00 -> **PASS**

#### Normalised skills

- Engine repair -> Equipment Maintenance, Troubleshooting, Repairing
- Brake systems -> Installation, Equipment Maintenance, Troubleshooting, Mechanical
- Vehicle diagnostics -> Equipment Maintenance, Troubleshooting
- Welding -> Installation, Equipment Maintenance, Repairing
- Hand tools -> Installation, Equipment Maintenance, Repairing

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 49-2092.00 | Electric Motor, Power Tool, and Related Repairers | Trades, services and technical | 0.76 | 0.98 | 0.46 | 0.90 |
| 47-4021.00 | Elevator and Escalator Installers and Repairers | Trades, services and technical | 0.75 | 0.98 | 0.45 | 0.91 |
| 49-3011.00 | Aircraft Mechanics and Service Technicians | Trades, services and technical | 0.75 | 0.98 | 0.44 | 0.90 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 53-7031.00 | Dredge Operators | Trades, services and technical | 0.62 | 1.00 | 0.13 | 0.86 |
| 45-4021.00 | Fallers | Trades, services and technical | 0.62 | 0.98 | 0.13 | 0.88 |
| 49-3093.00 | Tire Repairers and Changers | Trades, services and technical | 0.62 | 0.97 | 0.14 | 0.87 |
| 53-4013.00 | Rail Yard Engineers, Dinkey Operators, and Hostlers | Trades, services and technical | 0.62 | 0.97 | 0.14 | 0.87 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 19-4012.00 | Agricultural Technicians | Engineering and science | 0.60 | 0.98 | 0.08 | 0.85 |
| 31-9093.00 | Medical Equipment Preparers | Health | 0.58 | 0.93 | 0.08 | 0.90 |
| 17-2141.00 | Mechanical Engineers | Engineering and science | 0.58 | 0.95 | 0.10 | 0.79 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Engineering and science, Health. Strong families: Trades, services and technical. Cross-family wildcard: yes.

### holdout-marketing

Marketing graduate who ran social media for a student society. Enterprising and Artistic, outgoing and optimistic.

Rule: strong. Hints: none.

Expect Strong (any of): 13-1161.00, 13-1161.01, 11-2021.00, 27-3031.00, 41-3011.00 -> **PASS**

#### Normalised skills

- Social media marketing -> Persuasion, Sales and Marketing, Communications and Media
- Copywriting -> Writing, Persuasion, Communications and Media
- Market research -> Coordination, Complex Problem Solving, Judgment and Decision Making, Sales and Marketing
- Google Analytics -> Computers and Electronics, Mathematics; tech: Google Analytics
- Branding -> Writing, Persuasion, Negotiation, Sales and Marketing

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 27-3031.00 | Public Relations Specialists | Arts, design and media | 0.77 | 0.98 | 0.49 | 0.90 |
| 41-3011.00 | Advertising Sales Agents | Business and finance | 0.75 | 0.91 | 0.52 | 0.91 |
| 27-2012.03 | Media Programming Directors | Arts, design and media | 0.75 | 0.93 | 0.50 | 0.88 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 11-1011.00 | Chief Executives | Business and finance | 0.70 | 0.83 | 0.48 | 0.86 |
| 23-1011.00 | Lawyers | Public service and law | 0.67 | 0.83 | 0.42 | 0.83 |
| 11-2022.00 | Sales Managers | Business and finance | 0.65 | 0.75 | 0.45 | 0.87 |
| 15-1255.01 | Video Game Designers | Computing and maths | 0.65 | 0.79 | 0.41 | 0.87 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 23-1012.00 | Judicial Law Clerks | Public service and law | 0.53 | 0.71 | 0.22 | 0.78 |

#### Nonsense hits

_none_

#### Nonsense in reserves

_none_

Wildcard families: Public service and law. Strong families: Arts, design and media, Business and finance. Cross-family wildcard: yes.
