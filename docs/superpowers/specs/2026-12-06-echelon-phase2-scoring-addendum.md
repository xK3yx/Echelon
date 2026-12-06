# Echelon Phase 2: scoring addendum

Date: 2026-12-06. Amends section 5.3 ("Scoring and tiers") of `2026-12-05-echelon-rebuild-design.md`. The owner approved options B and C at the first go/no-go of the persona evaluation (`docs/eval/echelon-phase2-report.md`).

## Why

Tuning the thresholds in `config.py` stopped at 7 of 12 personas. Two engine behaviours caused most of the failures:

- **The skills score rewards short occupations.** It only measures how much of the *occupation's* important elements the person covers. An occupation with few rated elements is easy to cover, so a person with two skills gets Hosts and Ushers ahead of Sales Representatives.
- **Education is never used.** A nurse with a bachelor's degree got physician and graduate-degree careers as Strong.

The undecided persona has one skill and near-flat interests. It cannot honestly get a confident Strong result, so its expectation changes (C).

## B1. Blended skills score

`skills` in the fit formula becomes an even blend of two views:

```
skills = (1 − b) · occupation_coverage + b · user_relevance        b = config.SKILLS_BLEND = 0.5
```

- **occupation_coverage** is the current skills score, unchanged: the importance-weighted share of the occupation's important elements (IM ≥ 3) that the person has, as 0.8 · coverage + 0.2 · technology overlap.
- **user_relevance** is the share of *what the person brings* that the occupation rates as important. For each element the person's skills map to, it takes (IM − 1) / 4 when the occupation rates that element IM ≥ 3, and 0 otherwise. The result is the mean over the person's elements. It is 0 when the person has no mapped elements.

The fit formula, its weights and the tier rules are otherwise unchanged. The reported `skills` component is the blended value.

## B2. Education gate on Strong

A career cannot be **Strong** when its O*NET job zone is above what the person's education reaches:

| Education level | Highest job zone for Strong |
|---|---|
| High school | 3 |
| Diploma | 4 |
| Bachelor's | 4 |
| Master's | 5 |
| PhD | 5 |

The table lives in `config.EDUCATION_MAX_ZONE`. A gated career is still tested for **Stretch** and then **Wildcard** with the usual rules. The gate does not change any score, so fit and ordering stay the same. Profiles with no education level (only in unit tests) are not gated.

## C. Sparse profiles get a nudge, not a forced Strong tier

A profile is **sparse** when either:

- it has fewer than `config.SPARSE["min_skills"]` = 3 skills; or
- its interests are near-flat, meaning the highest RIASEC rating minus the lowest is less than `config.SPARSE["min_interest_spread"]` = 2 on the 1–7 scale.

The results carry the reasons as `profile_hints` (`"few_skills"`, `"flat_interests"`). The results page then shows a short notice above the tiers. It says the results are broad because of those reasons, and links to start a new profile with more skills or more decisive interest ratings.

The evaluation gives a persona one of two kinds of expectation:

- **strong** (default): at least one expected code is in Strong.
- **sparse**: the results have no nonsense careers, at least one Stretch or Wildcard career, and at least one profile hint.

The undecided persona uses the **sparse** rule.

## Evaluation additions

- **Held-out personas.** Three personas are held out: a social worker, a motor-vehicle mechanic and a marketing graduate. They are in `backend/eval/personas_holdout.yaml`, with skills frozen separately in `backend/eval/normalised_skills_holdout.json`. They are written before tuning and are never used to choose a config value. The report shows them separately from the 12.
- **Tuning tools.** The grid search judges personas with the same rules as `run_eval` (both kinds of expectation), so the two always agree.

## D. Careers cut by a cap stay reachable

Approved by the owner at the second go/no-go (2026-12-06). A cap limits what is *shown*. It never removes a career that passed a tier's rules.

- **Shown tiers are unchanged.** Strong, Stretch and Wildcard keep their caps (3 / 4 / 3). The chart (Phase 3) plots only these careers.
- **Show more.** Each tier's careers past its cap become *reserve* careers. Strong's go to **Stretch's** reserve, because a career cut from Strong is shown as a Stretch option. Stretch's and Wildcard's go to their own tier's reserve. A career that passes several tiers' rules belongs to the first tier it passes (Strong, then Stretch, then Wildcard), as now. Each reserve is ranked by fit, with the code as tie-break.
  - Under Stretch and under Wildcard, a "Show more" control reveals up to `config.MORE_LIMIT` = 12 reserve careers as full cards.
  - Strong has no "Show more" of its own.
  - Reserve cards use the deterministic template explanation, never the LLM, so they cost no API calls.
- **Search.** A search box over *every* career that passed a tier's rules: shown, in a "Show more" list, or beyond it. It matches on the title, ignoring case. Careers past the 12 in "Show more" are carried as a lightweight index (code, title, family, reserve tier). Their full card is built on demand by `GET /api/recommendations/{id}/careers/{code}`, which returns 404 for a code that did not pass.
- **Invariant (tested).** Every career that passes a tier's rules (and is not dismissed) is reachable in one of three ways: as a shown career, in a "Show more" list, or through the search index.
- **Wildcard family rule.** A career that meets the Wildcard thresholds but shares a family with a Strong career does not pass the Wildcard rules (5.3), so it is not in the Wildcard reserve.
- **Evaluation.** The pass, nonsense and cross-family metrics stay on the shown tiers. The report adds a count of nonsense careers found in the reserves.
