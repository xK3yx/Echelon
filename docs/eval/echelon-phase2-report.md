# Echelon Phase 2: persona evaluation and go/no-go

Date: 2026-12-06. O*NET release 31.0. Personas: the 12 in `backend/eval/personas.yaml`, approved by the owner on 2026-12-06.

## Verdict

**Tuning `config.py` alone does not meet the targets.** The best configuration found places an expected career in Strong for 7 of 12 personas, with no nonsense results. 9 of 12 personas get a wildcard from another family.

| Target | Result | Status |
|---|---|---|
| Every persona has an expected career in Strong | 7/12 | not met |
| No nonsense career in any tier | 0 hits | met |
| At least 10 of 12 personas get a wildcard from another family | 9/12 | not met |

The limit comes from two engine behaviours that thresholds cannot change: how the skills score is calculated, and the fact that education level is never used (see "Why thresholds stop at 7/12"). A what-if run with two small engine changes reaches 10/12 with no nonsense. Those changes are not in the spec, so they need your decision: see "Options".

## What was done before tuning

1. **Skill matching fixed** (the matcher the app uses, not only the eval):
   - "Machine learning", "Data visualization" and "SQL" now map through the hand-written list to O*NET entries:
     - Machine learning: Mathematics, Computers and Electronics, Programming, plus TensorFlow, PyTorch, Scikit-learn and Keras.
     - Data visualization: Tableau and Microsoft Power BI.
     - SQL: Structured query language SQL.
   - The AI fallback was only offered the 15 names closest *in spelling* among 8,719 O*NET names. Technology names crowded out the 68 skill and knowledge elements: "Cooking" was offered booking software, and "Teaching" pattern-searching software. It is now always offered every element plus the 15 nearest technology names. It keeps at most 4 matches per skill, so a skill is not credited for loosely related elements.
   - Unmatched persona skills went from 21 of 44 to 0 of 44.
2. **AI matches frozen.** Every persona skill was matched once with the AI matcher (`openai/gpt-oss-20b`), and the results were saved to `backend/eval/normalised_skills.json`. Every eval run replays that file through the same pipeline the app uses, so runs are free and repeatable, and they are tuned against what the app sees.
3. **Searched, not guessed.** `backend/eval/grid_search.py` tries threshold, weight and Strong-cap combinations through the production tiering code and scores each against the targets. `backend/eval/analyse_components.py` shows where each persona's expected careers score.

## Config changes and their effect

| Step | Change | Strong passes | Nonsense | Cross-family wildcard |
|---|---|---|---|---|
| 0 | Starting values (Strong skills ≥ 0.55, interest ≥ 0.65; Stretch 0.65 / 0.25; Wildcard 0.70 / 0.70 / ≤ 0.25; caps 3/4/3) | 0/12 | 0 | 5/12 |
| 1 | Strong: skills ≥ 0.15, interest ≥ 0.80. Stretch: interest ≥ 0.75, skills ≥ 0.125. Wildcard: interest ≥ 0.75, work style ≥ 0.75, skills ≤ 0.125 | 5/12 | 0 | 9/12 |
| 2 | Strong cap 3 → 5 | 7/12 | 0 | 9/12 |
| – | Weights 0.35/0.45/0.20, 0.30/0.50/0.20 and 0.45/0.35/0.20 tried | no better | – | – |

The weights stay at 0.40 interest, 0.40 skills, 0.20 work style. No combination in the search beat step 2.

The thresholds came down because the skills score lives on a much smaller scale than the starting values assumed. It is the share of an occupation's important elements that the person covers, and a realistic profile covers 15–40% of an occupation it suits. At the starting threshold of 0.55, nothing could ever be Strong. Meanwhile the Wildcard ceiling of 0.25 was catching the best real matches: the data persona's Data Scientists landed in Wildcard.

## Why thresholds stop at 7/12

These are the five personas that still fail, and what they got as Strong.

| Persona | Strong (top of tier) | Expected | Cause |
|---|---|---|---|
| switcher-retail-sparse (Sales, Customer service) | Hosts and Hostesses, Ushers, Telemarketers, Door-to-door Sales, Travel Guides | Sales Representatives, Retail Supervisors, Real Estate Agents | Skills score favours occupations with few rated elements (1) |
| switcher-nurse | Hospitalists, Nurse Midwives, Dietitians, Community Health Workers, Patient Representatives | Registered Nurses, Nurse Practitioners, Health Education Specialists | Education ignored (2); Hospitalists are physicians |
| switcher-electrician | Rail Car Repairers, Agricultural Equipment Operators, Coin and Vending Machine Repairers, Pile Driver Operators, Signal Repairers | Electricians, Solar PV Installers, Power-Line Installers | Right family, wrong jobs. Electricians clears every gate but ranks below these on fit; still fails in every what-if (3) |
| switcher-chef | Cooks, Fast Food | Chefs and Head Cooks, Food Service Managers | Near miss: Chefs and Head Cooks sits just under the Strong skills line and lands in Stretch |
| student-undecided-sparse (1 skill, near-flat interests) | Tour Guides, Personal Care Aides, Self-Enrichment Teachers, Nannies, Teaching Assistants | Customer Service Reps, Retail Salespersons | The interests are almost flat, so the expected careers score 0.44–0.56 on interest. No interest threshold admits them without flooding the other personas (4) |

1. **The skills score rewards short occupations.** It measures how much of an *occupation's* important elements the person covers. With only "Sales" and "Customer service", the retail persona covers 42–46% of Hosts or Ushers, but 17% of Electricians for the electrician persona with five trade skills.
2. **Education level is never used in scoring.** A nurse with a bachelor's degree gets Hospitalists and Nurse Midwives, both job zone 5 (graduate or medical degree).
3. **Electrician:** O*NET has no "electrical" element. The trade skills match generic elements (Repairing, Troubleshooting, Installation, Building and Construction) that many machine trades share, so Electricians does not stand out. A specific alias for electrical skills, or using Electricians' technology examples, could help. This needs more investigation.
4. **Undecided:** this may be the expectation rather than the engine. A one-skill, near-flat profile arguably should not produce confident Strong results. Its Strong tier (people-facing service and support work) is consistent with its slight Social lean.

## What-if: two engine changes (not applied)

Run offline with the same frozen skills and the production tiering, using a smaller threshold search:

| Skills score | Education gate on Strong | Strong passes | Nonsense | Cross-family wildcard* |
|---|---|---|---|---|
| Current (shipped config) | no | 7/12 | 0 | 9/12 |
| Current | yes | 8/12 | 0 | 9/12 |
| Share of what the person brings that the job rates important | no | 10/12 | 0 | 6/12 |
| 50/50 blend of current and that | yes | 10/12 (Strong cap back to 3) | 0 | 7/12 |

\*The what-if did not search the wildcard thresholds, so these cross-family figures are lower bounds.

The education gate means a career cannot be Strong if its job zone is above the person's education: high school up to zone 3, diploma or bachelor's up to 4, master's or PhD up to 5. It can still be Stretch. The two personas still failing in the best what-if are the electrician and the undecided persona.

## Options for the go/no-go

- **A. Go as is.** Ship the tuned config (7/12, no nonsense) and start Phase 3. Note the failures above.
- **B. Go after two engine changes (recommended).** Make the 50/50 blended skills score and the education gate a short spec addendum. Implement them test-first, re-tune with the same tools, then re-run this evaluation and stop for your go/no-go again. The expected result is 10/12 or better, with no nonsense. They are scoring-design changes the spec does not cover, so they wait for your decision.
- **C. Revise an expectation.** Independently of A or B, decide whether the undecided persona (1 skill, near-flat interests) should expect any Strong career at all.

## Other things you should know

- **Financial and Investment Analysts (13-2051.00)** is in O*NET 31.0 but has no skill or knowledge ratings, so it cannot be scored and is not in the snapshot. 13 occupations are in this state: Legislators, Financial and Investment Analysts, Financial Risk Specialists, Calibration Technologists, Hydrologic Technicians, Lighting Technicians, Cardiologists, Orthopedic Surgeons, Pediatric Surgeons, Emergency Medical Technicians, Health Information Technologists, Crematory Operators and Taxi Drivers.
- **Cost of the matcher fix in the app.** Offering every element makes each AI matching call about 3–4 times larger (about 1,000 tokens per unusual skill). The calls run one skill at a time. On Groq's free tier (8,000 tokens a minute), a profile with many unusual skills can hit the rate limit, and those skills are then treated as unmatched without saying so. The final review's fix wave will batch them into one call.
- **The frozen AI matches are a snapshot.** A second freeze differed on 2 of 44 skills, so it is only re-run when the matcher changes. A few matches are still loose:
  - Auditing → resource management and Economics and Accounting.
  - Electronic health records → Programming and Systems Analysis, without Medicine and Dentistry.
  - Patient education → Mathematics.
  - Typing "Mathematics" credits only the Mathematics *skill*, not the Mathematics *knowledge* element of the same name.

  All of these go to the final review.
- **To try it yourself** (plan step 5): the app at http://localhost:3000 runs the tuned config. Enter your own profile and see whether the tiers feel right.

## How to reproduce

```
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d backend
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec backend python -m eval.run_eval
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec backend python -m eval.grid_search
```

The full per-persona results follow, as generated by `eval/run_eval.py` with the shipped config.

---

## Appendix: generated results

- Date: 2026-12-06
- O*NET release: 31.0
- Git: unavailable
- Skills normalised once with the AI matcher (openai/gpt-oss-20b, frozen 2026-12-06, release 31.0) from eval/normalised_skills.json
- Config (`app/engine/config.py`):
  - `WEIGHTS` = `{'interest': 0.4, 'skills': 0.4, 'work_style': 0.2}`
  - `STRONG` = `{'skills_min': 0.15, 'interest_min': 0.8}`
  - `STRETCH` = `{'interest_min': 0.75, 'skills_min': 0.125}`
  - `WILDCARD` = `{'interest_min': 0.75, 'work_style_min': 0.75, 'skills_max': 0.125}`
  - `CAPS` = `{'strong': 5, 'stretch': 4, 'wildcard': 3}`

### Summary

| Persona | Expect Strong | Nonsense hits | Unmatched skills | Strong / Stretch / Wildcard | Cross-family wildcard |
|---|---|---|---|---|---|
| student-data | PASS | 0 | 0 | 5 / 4 / 3 | yes |
| student-graphic-design | PASS | 0 | 0 | 5 / 4 / 1 | yes |
| student-nursing | PASS | 0 | 0 | 5 / 4 / 2 | yes |
| student-culinary-sparse | PASS | 0 | 0 | 5 / 4 / 3 | yes |
| student-teaching | PASS | 0 | 0 | 5 / 4 / 0 | no |
| student-undecided-sparse | FAIL | 0 | 0 | 5 / 4 / 3 | yes |
| switcher-accountant | PASS | 0 | 0 | 5 / 4 / 3 | yes |
| switcher-nurse | FAIL | 0 | 0 | 5 / 4 / 0 | no |
| switcher-chef | FAIL | 0 | 0 | 1 / 4 / 3 | yes |
| switcher-teacher | PASS | 0 | 0 | 5 / 4 / 0 | no |
| switcher-electrician | FAIL | 0 | 0 | 5 / 4 / 3 | yes |
| switcher-retail-sparse | FAIL | 0 | 0 | 5 / 4 / 1 | yes |

**Expect Strong passes 7/12. Nonsense hits: 0. Personas with a cross-family wildcard: 9/12.**

Targets: expect_strong_any 12/12, nonsense 0, cross-family wildcard >= 10/12 -> expect 7/12 NOT MET, nonsense 0 MET, cross-family 9/12 NOT MET; overall NOT MET

Note: when the Strong tier is non-empty, `assign_tiers` already excludes wildcards from Strong families, so the cross-family metric is then a presence check for a wildcard. The empty-basis case (no Strong and no Stretch) counts as "no"; please confirm that choice.

### student-data

Diploma IT student who loves data work and design; Python, ML and statistics. Investigative and Artistic, curious, likes working alone.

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
| 15-2051.00 | Data Scientists | Computing and maths | 0.68 | 0.86 | 0.38 | 0.91 |
| 15-2021.00 | Mathematicians | Computing and maths | 0.64 | 0.88 | 0.25 | 0.93 |
| 15-1255.00 | Web and Digital Interface Designers | Computing and maths | 0.63 | 0.92 | 0.23 | 0.83 |
| 15-1221.00 | Computer and Information Research Scientists | Computing and maths | 0.63 | 0.82 | 0.30 | 0.89 |
| 15-2041.01 | Biostatisticians | Computing and maths | 0.62 | 0.88 | 0.23 | 0.89 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 15-2041.00 | Statisticians | Computing and maths | 0.62 | 0.78 | 0.30 | 0.92 |
| 15-1252.00 | Software Developers | Computing and maths | 0.61 | 0.76 | 0.34 | 0.85 |
| 15-1254.00 | Web Developers | Computing and maths | 0.60 | 0.79 | 0.27 | 0.90 |
| 19-3094.00 | Political Scientists | Engineering and science | 0.59 | 0.90 | 0.13 | 0.86 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 19-3091.00 | Anthropologists and Archeologists | Engineering and science | 0.56 | 0.89 | 0.11 | 0.80 |
| 19-3093.00 | Historians | Engineering and science | 0.55 | 0.91 | 0.04 | 0.87 |
| 19-3041.00 | Sociologists | Engineering and science | 0.55 | 0.91 | 0.06 | 0.80 |

#### Nonsense hits

_none_

Wildcard families: Engineering and science. Strong families: Computing and maths. Cross-family wildcard: yes.

### student-graphic-design

Graphic design student with the Adobe tools and Figma. Strongly Artistic, some Enterprising, optimistic.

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
| 27-1013.00 | Fine Artists, Including Painters, Sculptors, and Illustrators | Arts, design and media | 0.65 | 0.94 | 0.24 | 0.89 |
| 27-1024.00 | Graphic Designers | Arts, design and media | 0.64 | 0.92 | 0.25 | 0.85 |
| 27-1014.00 | Special Effects Artists and Animators | Arts, design and media | 0.63 | 0.93 | 0.21 | 0.87 |
| 27-1027.00 | Set and Exhibit Designers | Arts, design and media | 0.62 | 0.97 | 0.18 | 0.81 |
| 27-1011.00 | Art Directors | Arts, design and media | 0.62 | 0.95 | 0.22 | 0.77 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 27-2042.00 | Musicians and Singers | Arts, design and media | 0.61 | 0.96 | 0.14 | 0.82 |
| 27-1025.00 | Interior Designers | Arts, design and media | 0.57 | 0.89 | 0.14 | 0.79 |
| 27-1012.00 | Craft Artists | Arts, design and media | 0.56 | 0.80 | 0.17 | 0.88 |
| 39-3092.00 | Costume Attendants | Education and social | 0.52 | 0.76 | 0.16 | 0.78 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 41-9012.00 | Models | Business and finance | 0.52 | 0.90 | 0.00 | 0.82 |

#### Nonsense hits

_none_

Wildcard families: Business and finance. Strong families: Arts, design and media. Cross-family wildcard: yes.

### student-nursing

Nursing student, caring and cooperative. Social first, some Investigative.

Expect Strong (any of): 29-1141.00, 29-1171.00, 29-1071.00, 31-2021.00 -> **PASS**

#### Normalised skills

- Patient care -> Coordination, Service Orientation, Medicine and Dentistry, Therapy and Counseling
- First aid -> Biology, Medicine and Dentistry, Therapy and Counseling
- Anatomy -> Biology, Medicine and Dentistry
- Communication -> Active Listening, Writing, Speaking

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 31-1133.00 | Psychiatric Aides | Health | 0.68 | 0.99 | 0.26 | 0.90 |
| 31-9011.00 | Massage Therapists | Health | 0.68 | 0.89 | 0.37 | 0.86 |
| 31-1131.00 | Nursing Assistants | Health | 0.68 | 0.91 | 0.32 | 0.92 |
| 31-2012.00 | Occupational Therapy Aides | Health | 0.67 | 0.95 | 0.25 | 0.92 |
| 31-2021.00 | Physical Therapist Assistants | Health | 0.67 | 0.96 | 0.28 | 0.86 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 29-2051.00 | Dietetic Technicians | Health | 0.61 | 0.97 | 0.14 | 0.85 |
| 25-1194.00 | Career/Technical Education Teachers, Postsecondary | Education and social | 0.60 | 0.97 | 0.13 | 0.81 |
| 25-1081.00 | Education Teachers, Postsecondary | Education and social | 0.59 | 0.96 | 0.15 | 0.75 |
| 25-1041.00 | Agricultural Sciences Teachers, Postsecondary | Education and social | 0.58 | 0.95 | 0.15 | 0.73 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 25-1192.00 | Family and Consumer Sciences Teachers, Postsecondary | Education and social | 0.59 | 0.96 | 0.12 | 0.78 |
| 11-9031.00 | Education and Childcare Administrators, Preschool and Daycare | Business and finance | 0.53 | 0.80 | 0.12 | 0.78 |

#### Nonsense hits

_none_

Wildcard families: Education and social, Business and finance. Strong families: Health. Cross-family wildcard: yes.

### student-culinary-sparse

Sparse profile: school leaver who cooks and bakes. Realistic and Artistic.

Expect Strong (any of): 35-1011.00, 35-2014.00, 51-3011.00, 11-9051.00 -> **PASS**

#### Normalised skills

- Cooking -> Food Production
- Baking -> Equipment Maintenance, Production and Processing, Food Production

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 51-9123.00 | Painting, Coating, and Decorating Workers | Trades, services and technical | 0.85 | 0.89 | 0.80 | 0.90 |
| 51-9031.00 | Cutters and Trimmers, Hand | Trades, services and technical | 0.82 | 0.83 | 0.80 | 0.85 |
| 51-3011.00 | Bakers | Trades, services and technical | 0.65 | 0.83 | 0.33 | 0.92 |
| 51-6021.00 | Pressers, Textile, Garment, and Related Materials | Trades, services and technical | 0.61 | 0.83 | 0.26 | 0.85 |
| 51-6041.00 | Shoe and Leather Workers and Repairers | Trades, services and technical | 0.60 | 0.89 | 0.17 | 0.90 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 51-9198.00 | Helpers--Production Workers | Trades, services and technical | 0.65 | 0.76 | 0.42 | 0.90 |
| 51-3023.00 | Slaughterers and Meat Packers | Trades, services and technical | 0.64 | 0.77 | 0.40 | 0.86 |
| 35-2014.00 | Cooks, Restaurant | Trades, services and technical | 0.60 | 0.88 | 0.15 | 0.93 |
| 51-9195.00 | Molders, Shapers, and Casters, Except Metal and Plastic | Trades, services and technical | 0.59 | 0.76 | 0.28 | 0.87 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 27-1012.00 | Craft Artists | Arts, design and media | 0.58 | 0.96 | 0.07 | 0.86 |
| 27-1023.00 | Floral Designers | Arts, design and media | 0.58 | 0.95 | 0.06 | 0.86 |
| 27-4021.00 | Photographers | Arts, design and media | 0.56 | 0.93 | 0.03 | 0.86 |

#### Nonsense hits

_none_

Wildcard families: Arts, design and media. Strong families: Trades, services and technical. Cross-family wildcard: yes.

### student-teaching

Education student, maths subject, mentors younger pupils. Social and warm.

Expect Strong (any of): 25-2021.00, 25-2031.00, 25-9031.00, 21-1012.00, 13-1151.00 -> **PASS**

#### Normalised skills

- Lesson planning -> Instructing, Education and Training
- Public speaking -> Speaking, Critical Thinking, Persuasion, Judgment and Decision Making
- Mathematics -> Mathematics
- Mentoring -> Instructing, Management of Personnel Resources

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 25-3021.00 | Self-Enrichment Teachers | Education and social | 0.67 | 0.96 | 0.27 | 0.88 |
| 21-1012.00 | Educational, Guidance, and Career Counselors and Advisors | Education and social | 0.65 | 0.99 | 0.20 | 0.89 |
| 13-1151.00 | Training and Development Specialists | Business and finance | 0.65 | 0.98 | 0.21 | 0.84 |
| 21-1021.00 | Child, Family, and School Social Workers | Education and social | 0.65 | 0.99 | 0.18 | 0.89 |
| 25-3011.00 | Adult Basic Education, Adult Secondary Education, and English as a Second Language Instructors | Education and social | 0.65 | 0.97 | 0.21 | 0.87 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 29-1161.00 | Nurse Midwives | Health | 0.58 | 0.86 | 0.15 | 0.90 |
| 39-7011.00 | Tour Guides and Escorts | Education and social | 0.57 | 0.86 | 0.13 | 0.88 |
| 29-9092.00 | Genetic Counselors | Health | 0.57 | 0.84 | 0.15 | 0.87 |
| 29-9099.01 | Midwives | Health | 0.57 | 0.79 | 0.18 | 0.90 |

#### Wildcard

_none_

#### Nonsense hits

_none_

Wildcard families: none. Strong families: Education and social, Business and finance. Cross-family wildcard: no.

### student-undecided-sparse

Sparse profile: school leaver with a part-time customer service job and no clear direction. Interests mostly flat, slightly Social.

Expect Strong (any of): 43-4051.00, 41-2031.00, 41-3091.00, 41-1011.00 -> **FAIL**

#### Normalised skills

- Customer service -> Active Listening, Coordination, Service Orientation, Customer and Personal Service

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 39-7011.00 | Tour Guides and Escorts | Education and social | 0.65 | 0.95 | 0.25 | 0.85 |
| 31-1122.00 | Personal Care Aides | Health | 0.63 | 0.93 | 0.22 | 0.87 |
| 25-3021.00 | Self-Enrichment Teachers | Education and social | 0.63 | 0.97 | 0.20 | 0.81 |
| 39-9011.01 | Nannies | Education and social | 0.62 | 0.97 | 0.15 | 0.86 |
| 25-9043.00 | Teaching Assistants, Special Education | Education and social | 0.62 | 0.97 | 0.15 | 0.85 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 35-9031.00 | Hosts and Hostesses, Restaurant, Lounge, and Coffee Shop | Trades, services and technical | 0.67 | 0.79 | 0.42 | 0.91 |
| 25-3031.00 | Substitute Teachers, Short-Term | Education and social | 0.62 | 0.97 | 0.14 | 0.86 |
| 25-9042.00 | Teaching Assistants, Preschool, Elementary, Middle, and Secondary School, Except Special Education | Education and social | 0.61 | 0.95 | 0.15 | 0.87 |
| 25-3041.00 | Tutors | Education and social | 0.61 | 0.97 | 0.14 | 0.83 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 13-1151.00 | Training and Development Specialists | Business and finance | 0.57 | 0.90 | 0.12 | 0.79 |
| 19-3034.00 | School Psychologists | Engineering and science | 0.55 | 0.87 | 0.12 | 0.78 |
| 11-9179.01 | Fitness and Wellness Coordinators | Business and finance | 0.54 | 0.81 | 0.12 | 0.84 |

#### Nonsense hits

_none_

Wildcard families: Engineering and science, Business and finance. Strong families: Health, Education and social. Cross-family wildcard: yes.

### switcher-accountant

Accountant of eight years who wants a change but keeps the numbers. Conventional and Enterprising, curious.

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
| 13-2031.00 | Budget Analysts | Business and finance | 0.63 | 0.92 | 0.20 | 0.93 |
| 13-2041.00 | Credit Analysts | Business and finance | 0.62 | 0.92 | 0.18 | 0.90 |
| 13-2061.00 | Financial Examiners | Business and finance | 0.62 | 0.92 | 0.18 | 0.91 |
| 11-3031.01 | Treasurers and Controllers | Business and finance | 0.61 | 0.88 | 0.21 | 0.88 |
| 13-2099.04 | Fraud Examiners, Investigators and Analysts | Business and finance | 0.61 | 0.92 | 0.16 | 0.88 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 23-1021.00 | Administrative Law Judges, Adjudicators, and Hearing Officers | Public service and law | 0.62 | 0.98 | 0.13 | 0.88 |
| 23-1012.00 | Judicial Law Clerks | Public service and law | 0.62 | 0.98 | 0.13 | 0.87 |
| 11-9121.01 | Clinical Research Coordinators | Business and finance | 0.61 | 0.97 | 0.15 | 0.81 |
| 13-1199.04 | Business Continuity Planners | Business and finance | 0.61 | 0.96 | 0.13 | 0.85 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 23-2011.00 | Paralegals and Legal Assistants | Public service and law | 0.61 | 0.96 | 0.12 | 0.88 |
| 23-1011.00 | Lawyers | Public service and law | 0.60 | 0.99 | 0.11 | 0.83 |
| 23-1023.00 | Judges, Magistrate Judges, and Magistrates | Public service and law | 0.59 | 0.93 | 0.12 | 0.87 |

#### Nonsense hits

_none_

Wildcard families: Public service and law. Strong families: Business and finance. Cross-family wildcard: yes.

### switcher-nurse

Registered nurse leaving ward work. Social and Investigative, empathetic, wants to keep using clinical knowledge.

Expect Strong (any of): 29-1141.00, 29-1171.00, 21-1091.00, 29-9092.00, 11-9111.00 -> **FAIL**

#### Normalised skills

- Patient care -> Coordination, Service Orientation, Medicine and Dentistry, Therapy and Counseling
- Medication administration -> Operation and Control, Medicine and Dentistry
- Triage -> Coordination, Complex Problem Solving, Troubleshooting, Judgment and Decision Making
- Electronic health records -> Programming, Operation and Control, Systems Analysis, Computers and Electronics
- Patient education -> Writing, Mathematics, Active Learning, Instructing

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 29-1229.02 | Hospitalists | Health | 0.69 | 0.97 | 0.30 | 0.88 |
| 29-1161.00 | Nurse Midwives | Health | 0.69 | 0.97 | 0.30 | 0.90 |
| 29-1031.00 | Dietitians and Nutritionists | Health | 0.68 | 0.98 | 0.28 | 0.87 |
| 21-1094.00 | Community Health Workers | Education and social | 0.68 | 0.94 | 0.33 | 0.87 |
| 29-2099.08 | Patient Representatives | Health | 0.68 | 0.97 | 0.29 | 0.88 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 29-1292.00 | Dental Hygienists | Health | 0.63 | 0.80 | 0.35 | 0.85 |
| 31-9092.00 | Medical Assistants | Health | 0.62 | 0.79 | 0.33 | 0.86 |
| 31-2022.00 | Physical Therapist Aides | Health | 0.62 | 0.80 | 0.34 | 0.82 |
| 29-1124.00 | Radiation Therapists | Health | 0.61 | 0.78 | 0.29 | 0.89 |

#### Wildcard

_none_

#### Nonsense hits

_none_

Wildcard families: none. Strong families: Health, Education and social. Cross-family wildcard: no.

### switcher-chef

Head chef tired of kitchen hours. Realistic, Enterprising and Artistic, leads a team.

Expect Strong (any of): 35-1011.00, 11-9051.00, 13-1121.00 -> **FAIL**

#### Normalised skills

- Cooking -> Food Production
- Menu planning -> Operations Analysis, Food Production
- Food safety -> Equipment Maintenance, Quality Control Analysis, Production and Processing, Food Production
- Kitchen management -> Management of Financial Resources, Management of Material Resources, Management of Personnel Resources, Food Production
- Inventory control -> Operations Analysis, Operations Monitoring, Management of Material Resources

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 35-2011.00 | Cooks, Fast Food | Trades, services and technical | 0.55 | 0.80 | 0.18 | 0.80 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 51-3011.00 | Bakers | Trades, services and technical | 0.60 | 0.76 | 0.33 | 0.83 |
| 35-1011.00 | Chefs and Head Cooks | Trades, services and technical | 0.59 | 0.88 | 0.15 | 0.89 |
| 35-2014.00 | Cooks, Restaurant | Trades, services and technical | 0.58 | 0.86 | 0.15 | 0.87 |
| 51-6041.00 | Shoe and Leather Workers and Repairers | Trades, services and technical | 0.54 | 0.78 | 0.17 | 0.81 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 27-1023.00 | Floral Designers | Arts, design and media | 0.56 | 0.92 | 0.06 | 0.83 |
| 27-1026.00 | Merchandise Displayers and Window Trimmers | Arts, design and media | 0.56 | 0.96 | 0.00 | 0.87 |
| 27-2012.05 | Media Technical Directors/Managers | Arts, design and media | 0.55 | 0.87 | 0.05 | 0.89 |

#### Nonsense hits

_none_

Wildcard families: Arts, design and media. Strong families: Trades, services and technical. Cross-family wildcard: yes.

### switcher-teacher

Secondary maths teacher looking beyond the classroom. Social and Investigative, organised.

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
| 25-1112.00 | Law Teachers, Postsecondary | Education and social | 0.70 | 0.97 | 0.34 | 0.87 |
| 25-1063.00 | Economics Teachers, Postsecondary | Education and social | 0.69 | 0.94 | 0.35 | 0.88 |
| 25-1065.00 | Political Science Teachers, Postsecondary | Education and social | 0.69 | 0.97 | 0.32 | 0.85 |
| 25-3021.00 | Self-Enrichment Teachers | Education and social | 0.69 | 0.87 | 0.41 | 0.88 |
| 13-1151.00 | Training and Development Specialists | Business and finance | 0.68 | 0.98 | 0.30 | 0.85 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 11-9121.01 | Clinical Research Coordinators | Business and finance | 0.61 | 0.77 | 0.32 | 0.88 |
| 39-9011.01 | Nannies | Education and social | 0.61 | 0.78 | 0.32 | 0.85 |
| 13-2071.00 | Credit Counselors | Business and finance | 0.61 | 0.79 | 0.29 | 0.90 |
| 25-1194.00 | Career/Technical Education Teachers, Postsecondary | Education and social | 0.60 | 0.80 | 0.25 | 0.91 |

#### Wildcard

_none_

#### Nonsense hits

_none_

Wildcard families: none. Strong families: Education and social, Business and finance. Cross-family wildcard: no.

### switcher-electrician

Electrician of ten years interested in renewables. Strongly Realistic, practical, some Investigative.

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
| 49-3043.00 | Rail Car Repairers | Trades, services and technical | 0.69 | 0.98 | 0.30 | 0.90 |
| 45-2091.00 | Agricultural Equipment Operators | Trades, services and technical | 0.68 | 0.99 | 0.28 | 0.89 |
| 49-9091.00 | Coin, Vending, and Amusement Machine Servicers and Repairers | Trades, services and technical | 0.68 | 0.91 | 0.34 | 0.89 |
| 47-2072.00 | Pile Driver Operators | Trades, services and technical | 0.67 | 0.98 | 0.28 | 0.85 |
| 49-9097.00 | Signal and Track Switch Repairers | Trades, services and technical | 0.67 | 0.97 | 0.26 | 0.90 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 47-5041.00 | Continuous Mining Machine Operators | Trades, services and technical | 0.63 | 0.98 | 0.15 | 0.87 |
| 51-2011.00 | Aircraft Structure, Surfaces, Rigging, and Systems Assemblers | Trades, services and technical | 0.62 | 0.98 | 0.13 | 0.88 |
| 47-5011.00 | Derrick Operators, Oil and Gas | Trades, services and technical | 0.62 | 0.99 | 0.13 | 0.86 |
| 51-8031.00 | Water and Wastewater Treatment Plant and System Operators | Trades, services and technical | 0.62 | 0.97 | 0.13 | 0.89 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 17-3029.01 | Non-Destructive Testing Specialists | Engineering and science | 0.61 | 0.95 | 0.12 | 0.90 |
| 17-3021.00 | Aerospace Engineering and Operations Technologists and Technicians | Engineering and science | 0.60 | 0.94 | 0.11 | 0.87 |
| 17-3031.00 | Surveying and Mapping Technicians | Engineering and science | 0.60 | 0.92 | 0.12 | 0.89 |

#### Nonsense hits

_none_

Wildcard families: Engineering and science. Strong families: Trades, services and technical. Cross-family wildcard: yes.

### switcher-retail-sparse

Sparse profile: retail worker of five years who wants something better. Enterprising and Social.

Expect Strong (any of): 41-3091.00, 41-1011.00, 41-9022.00, 41-2031.00 -> **FAIL**

#### Normalised skills

- Sales -> Coordination, Persuasion, Negotiation, Sales and Marketing
- Customer service -> Active Listening, Coordination, Service Orientation, Customer and Personal Service

#### Strong

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 35-9031.00 | Hosts and Hostesses, Restaurant, Lounge, and Coffee Shop | Trades, services and technical | 0.71 | 0.90 | 0.42 | 0.89 |
| 39-3031.00 | Ushers, Lobby Attendants, and Ticket Takers | Education and social | 0.70 | 0.86 | 0.46 | 0.88 |
| 41-9041.00 | Telemarketers | Business and finance | 0.69 | 0.92 | 0.37 | 0.89 |
| 41-9091.00 | Door-to-Door Sales Workers, News and Street Vendors, and Related Workers | Business and finance | 0.69 | 0.84 | 0.42 | 0.90 |
| 39-7012.00 | Travel Guides | Education and social | 0.68 | 0.95 | 0.32 | 0.85 |

#### Stretch

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 35-3031.00 | Waiters and Waitresses | Trades, services and technical | 0.68 | 0.79 | 0.45 | 0.90 |
| 11-9151.00 | Social and Community Service Managers | Business and finance | 0.62 | 0.98 | 0.15 | 0.82 |
| 39-3091.00 | Amusement and Recreation Attendants | Education and social | 0.62 | 0.76 | 0.35 | 0.86 |
| 43-4171.00 | Receptionists and Information Clerks | Business and finance | 0.61 | 0.80 | 0.28 | 0.88 |

#### Wildcard

| Code | Title | Family | Fit | Interest | Skills | Work style |
|---|---|---|---|---|---|---|
| 23-1012.00 | Judicial Law Clerks | Public service and law | 0.50 | 0.77 | 0.10 | 0.76 |

#### Nonsense hits

_none_

Wildcard families: Public service and law. Strong families: Education and social, Business and finance, Trades, services and technical. Cross-family wildcard: yes.
