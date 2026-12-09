# Echelon v2.3.1 persona evaluation

2026-12-09, O*NET 31.0, run with `python -m eval.run_eval` on frozen AI skill matches.

## What shipped

- Skill mappings fixed (physics, maths, research design, psychology). Psychology knowledge is
  `2.C.4.e`; the spec first said `2.C.7.c`, which is Fine Arts in this release.
- Only the "Statistics" entry of `normalised_skills.json` was re-frozen. A full re-freeze drifted
  on entries the alias changes do not touch, so the other matches were kept.
- The skills-led door into Stretch: `SKILLS_LED = {percentile: 0.95, interest_min: 0.55, reserved: 2}`.
- Scoring weights, tier thresholds, caps and the skills formula are unchanged.

## Result

| Set | `main` | v2.3.1 |
|---|---|---|
| Approved | 11/12 | 11/12 |
| Held-out | 3/3 | 3/3 |
| Mixed (Aria, `shown`) | fail | pass (see the note below) |
| Nonsense in shown tiers | 0 | 0 |

| Persona | `main` (Strong / Stretch / Wildcard) | v2.3.1 |
|---|---|---|
| student-data | pass, 3 / 4 / 3 | pass, 3 / 4 / 3 |
| student-graphic-design | pass, 3 / 4 / 1 | pass, 3 / 4 / 1 |
| student-nursing | pass, 3 / 4 / 3 | pass, 3 / 4 / 3 |
| student-culinary-sparse | pass, 3 / 4 / 3 | pass, 3 / 4 / 3 |
| student-teaching | pass, 3 / 4 / 2 | pass, 3 / 4 / 2 |
| student-undecided-sparse | pass, 3 / 4 / 0 | pass, 3 / 4 / 0 |
| switcher-accountant | pass, 3 / 4 / 3 | pass, 3 / 4 / 3 |
| switcher-nurse | pass, 3 / 4 / 3 | pass, 3 / 4 / 3 |
| switcher-chef | pass, 1 / 4 / 3 | pass, 1 / 4 / 3 |
| switcher-teacher | pass, 3 / 4 / 1 | pass, 3 / 4 / 1 |
| switcher-electrician | fail, 3 / 4 / 3 | fail, 3 / 4 / 3 |
| switcher-retail-sparse | pass, 3 / 4 / 2 | pass, 3 / 4 / 2 |
| holdout-social-worker | pass, 3 / 4 / 0 | pass, 3 / 4 / 0 |
| holdout-mechanic | pass, 3 / 4 / 3 | pass, 3 / 4 / 3 |
| holdout-marketing | pass, 3 / 4 / 1 | pass, 3 / 4 / 1 |
| aria-rahman | fail, 0 / 4 / 0 | pass, 0 / 4 / 0 |

## A code added to Aria's list after the run

`15-2041.01` Biostatisticians was added to Aria's `expect_shown_any` **after** the first run,
with the owner's approval. It is a statistics career that the original list missed (the list
named only `15-2041.00` Statisticians). Without it, Aria's `shown` check fails.

Aria's Stretch: Economists, Political Scientists (interest-led), Architectural and Engineering
Managers and Biostatisticians (skills-led). Three careers from the original list pass the
skills-led door but sit in her Stretch reserve, because only two places are reserved:

| Rank among skills-led | Career |
|---|---|
| 4th | Physicists |
| 7th | Computer and Information Research Scientists |
| 9th | Data Scientists |

## Aria's components for the six original careers

| Career | Interest | Skills | Skills reproduced before v2.3.1 |
|---|---|---|---|
| Data Scientists | 0.626 | 0.545 | 0.461 |
| Computer and Information Research Scientists | 0.664 | 0.531 | 0.457 |
| Statisticians | 0.556 | 0.545 | 0.431 |
| Mathematicians | 0.596 | 0.550 | not recorded |
| Physicists | 0.571 | 0.653 | 0.455 |
| Operations Research Analysts | 0.622 | 0.525 | not recorded |
| Automotive Engineers (comparison) | 0.522 | 0.572 | 0.489 |

The last column is from the spec's offline reproduction of the first live test.

## Deferred

Both are out of v2.3.1:

1. Goal G2's target that Data Scientists' skills score beats Automotive Engineers' by 0.05.
2. The technology-share change meant to meet it. Technology overlap stays 0.2 of occupation
   coverage, with 5 shared technologies counting as full overlap.

**First attempt:** share 0.4, target 10. It met the G2 target (0.582 against 0.528). The best
thresholds were weights .35 / .45 / .20, Stretch skills minimum .10, Wildcard interest minimum
.75 and skills maximum .10, found with the caps held at 3 / 4 / 3.

| | `main` | 0.4 / 10, old thresholds | 0.4 / 10, best thresholds |
|---|---|---|---|
| Approved | 11/12 | 9/12 | 10/12 |
| Held-out | 3/3 | 3/3 | 3/3 |
| Aria `shown` (original list) | fail | pass | pass |
| Nonsense in shown tiers | 0 | 0 | 0 |
| Cross-family wildcards (approved) | 11/12 | 11/12 | 5/12 |

**Milder variant:** share 0.3, target 8, old thresholds.

| Gate | Skills formula unchanged | 0.3 / 8 |
|---|---|---|
| Approved ≥ 11/12 | 11/12 | 10/12 |
| Held-out 3/3 | 3/3 | 3/3 |
| Aria `shown` (original list) | fail | fail |
| No new nonsense | 0 | 0 |

## Resume import and Aria's `expect_reachable_any`: fails

The import now reads experience and project bullets. On Aria's resume (live run, 2026-12-09) it
returned 38 skills against 28 before, including first aid and CPR, cataloguing and strength and
conditioning programmes. Those are frozen as the `aria-rahman-imported` persona, which still
passes `shown`.

`expect_reachable_any` **fails** for it, and cannot pass under the current rules: all three
careers are far below the lowest interest floor of any tier (0.55, the skills-led door).

| Career | Interest | Skills, Skills section only | Skills, with bullets |
|---|---|---|---|
| Exercise Trainers and Group Fitness Instructors | 0.248 | 0.289 | 0.381 |
| Librarians and Media Collections Specialists | 0.263 | 0.387 | 0.411 |
| Library Technicians | 0.124 | 0.321 | 0.356 |

Changing the interest rules is a non-goal of v2.3.1, so nothing was changed to force it.

## v2.3.2: copied AI skill matches (2026-12-09)

On the live site the model gave one identical id set to ten unrelated skills, which put
Automotive, Photonics and Materials Engineers into Strong. Fixed by rejecting copied answers,
matching tool names inside phrases, and curated aliases for the affected skills. Scoring is
unchanged. The frozen entries the aliases and phrase matching settle were recomputed without the
model (one in `normalised_skills.json`, nine in `normalised_skills_mixed.json`).

Gate: approved 11/12, held-out 3/3, mixed `shown` 2/2, no nonsense in shown tiers.
`expect_reachable_any` still fails, as above.

## v2.3.3: fixes from live testing (2026-12-09)

- A copied answer that survives the chunk retry is now checked one skill at a time (6 at most)
  and believed. Coaching, teaching, customer service, group instruction, information retrieval
  and trainer phrasings have curated matches.
- Interests with a spread under 2 set no floor on the skills-led door, and skills-led careers may
  fill the Stretch places interest-led ones leave empty. Aria with all six interests at 4 gets
  Physicists, Bioengineers and Biomedical Engineers, Mathematicians and Astronomers (before: no
  career at all).
- The frozen entries the new aliases settle were recomputed without the model (two in
  `normalised_skills.json`, three in `normalised_skills_mixed.json`).

Gate: approved 11/12, held-out 3/3, mixed `shown` 2/2, no nonsense in shown tiers.

The same checks showed Groq answering 400 `json_validate_failed` ("max completion tokens reached
before generating a valid document") for a three-skill call. On identical input the model used
586 to 1,429 completion tokens, nearly all reasoning, against a limit of 1,484. Each call now has
a budget of at least 1,000 before the client's 1,024 headroom. Five runs of the live skill list
afterwards left nothing degraded.

## v2.3.4: fixes from the flat-interest live result (2026-12-09)

- Careers picked while interests were neutral (`entry_reason: "flat_interests"`) no longer carry
  interests in their evidence, so the side panel, career page, list summary, PDF and explanation
  (model and template) leave them out.
- Among those careers, any whose job zone is more than one under the education level's ceiling
  (`EDUCATION_MAX_ZONE`) ranks after the rest, fit order within each group. Other careers are
  unchanged. Statistical Assistants (43-9111.00) is job zone 4, the bachelor's ceiling, so this
  rule does not move it; the owner chose the literal rule over one that would.

Gate: approved 11/12 (switcher-electrician, as on main), held-out 3/3, mixed `shown` 2/2, no
nonsense in shown tiers.
