# Echelon Phase 3 Routes spot check

Generated on 2026-12-08 from branch `feat/phase3-star-chart`. Each of the 15 personas (12 in `backend/eval/personas.yaml`, 3 in `backend/eval/personas_holdout.yaml`) was run through the real engine in process with `llm=None`, using the loaders and `run_persona` from `backend/eval/run_eval.py` and the frozen skill matches. For each persona the top Strong career was taken by fit (all 15 had a Strong career, so no Stretch fallback was needed). Its Routes came from `build_routes` in `app/engine/routes.py`, the code behind `GET /api/careers/{code}/routes`. Nothing was changed in the engine.

Data: O*NET 31.0 (loaded release confirmed as 31.0), US data. Degree names and routes differ by country. The headline is shown the way the UI shows it: the top two levels at 10% or more, with shares. Ladder fields are the CIP titles, listed as returned (at most 6, the rest counted as "more"). The apprenticeship years are null for every career, by design (ruling R12: the RAPIDS crosswalk carries no term hours), so no years are shown anywhere.

## Summary

| Persona | Top career (tier) | Headline | Apprenticeship | Sensible? |
|---|---|---|---|---|
| student-data | Data Scientists (Strong) | no education data (fields of study shown) | yes | Gap in O*NET, fields fill it |
| student-graphic-design | Graphic Designers (Strong) | Bachelor's 65% · Secondary 15% | yes | Yes |
| student-nursing | Physical Therapist Assistants (Strong) | Associate 84% · Bachelor's 15% | yes | Yes |
| student-culinary-sparse | Painting, Coating, and Decorating Workers (Strong) | Secondary 80% · Associate 17% | yes | Yes, odd titles |
| student-teaching | Training and Development Specialists (Strong) | Bachelor's 78% · Associate 13% | yes | Yes, odd titles |
| student-undecided-sparse | Nannies (Strong) | Secondary 64% · Associate 24% | none | Yes |
| switcher-accountant | Treasurers and Controllers (Strong) | no education data (fields of study shown) | none | Gap in O*NET, fields fill it |
| switcher-nurse | Community Health Workers (Strong) | no education data (fields of study shown) | yes | Gap in O*NET, fields fill it |
| switcher-chef | Chefs and Head Cooks (Strong) | Associate 62.5% · Vocational 16.67% | yes | Yes |
| switcher-teacher | Training and Development Specialists (Strong) | Bachelor's 78% · Associate 13% | yes | Yes, odd titles |
| switcher-electrician | Elevator and Escalator Installers and Repairers (Strong) | Secondary 47% · Vocational 47% | yes | Yes |
| switcher-retail-sparse | Real Estate Sales Agents (Strong) | no education data (fields of study shown) | yes | Gap in O*NET, fields fill it |
| holdout-social-worker | Child, Family, and School Social Workers (Strong) | Bachelor's 69% · Master's 26% | none | Yes |
| holdout-mechanic | Electric Motor, Power Tool, and Related Repairers (Strong) | Vocational 39% · Secondary 33% | yes | Yes, odd titles |
| holdout-marketing | Public Relations Specialists (Strong) | Bachelor's 91% | yes | Yes, odd titles |

## Electricians (47-2111.00)

- Headline: Vocational certificate / diploma (61.71%) · Secondary school (32.89%)
- Ladder: Secondary school; Vocational certificate / diploma
- Apprenticeship: **yes**. Titles: Electrician; Electrician, Maintenance; Neon-Sign Servicer. Years: null (no term hours in the RAPIDS crosswalk, ruling R12), so the UI shows the titles and the "Apprenticeships exist in most countries under local names" note with no duration.
- Training lines: none (O*NET has no OJ, PT or RW rows for this career in the snapshot).
- Licence note: shown (Trades, services and technical with an apprenticeship).
- Verdict: the spec requirement (Electricians shows an apprenticeship route) is met. Assertion: `routes.apprenticeship is not None` and `licence_note` is true. No persona's top career is Electricians; switcher-electrician's top is the elevator trade below.

## Personas

### student-data
Diploma IT student who loves data work and design; Python, ML and statistics.
- Career: Data Scientists, 15-2051.00, Strong.
- Headline: none (no education data for this career in O*NET).
- Ladder: none. The section says "No education data for this career in O*NET." and then, under "Fields of study that lead here" (no degree level named), the CIP links grouped by series: Artificial Intelligence (plus Information Technology); Computer Science; Data Modeling/Warehousing and Database Administration (plus Modeling, Virtual Environments and Simulation); Bioinformatics; +29 more fields.
- Apprenticeship: Data Scientist; Machine Learning Data Curator (years: none).
- Training: On the job: usually over 1 month, up to 3 months. On-site training: usually none. Experience: usually none.
- Licence note: no.
- Sensible? Better: the education distribution is still missing, but the fields of study now show alongside the apprenticeship and training lines, so a degree-led career is no longer bare.

### student-graphic-design
Graphic design student with the Adobe tools and Figma.
- Career: Graphic Designers, 27-1024.00, Strong.
- Headline: Bachelor's (65%) · Secondary school (15%).
- Ladder: Foundation / pre-university (note: usual entry to a bachelor's outside the US); Secondary school; Diploma / associate degree; Bachelor's with specialisations Web Page, Digital/Multimedia and Information Resources Design (plus Computer Graphics), Digital Arts, Design and Visual Communications, General (plus Commercial and Advertising Art, Industrial and Product Design), +1 more field; Master's with the same specialisations.
- Apprenticeship: Graphic Designer (years: none).
- Training: On the job: usually beyond a short demonstration, up to 1 month. On-site training: usually none. Experience: usually 2-4 years in related work.
- Licence note: no.
- Sensible? Yes.

### student-nursing
Nursing student, caring and cooperative.
- Career: Physical Therapist Assistants, 31-2021.00, Strong.
- Headline: Diploma / associate degree (84.16%) · Bachelor's (14.88%).
- Ladder: Foundation / pre-university; Diploma / associate degree; Bachelor's, fields: Physical Therapy Assistant.
- Apprenticeship: Physical Therapist Assistant (years: none).
- Training: On the job: usually over 3 months, up to 6 months. On-site training: usually up to 1 month. Experience: usually none.
- Licence note: no (family is Health, not Trades).
- Sensible? Yes. The "(Nof)" marker RAPIDS puts on this title is stripped (R29).

### student-culinary-sparse
Sparse profile: school leaver who cooks and bakes.
- Career: Painting, Coating, and Decorating Workers, 51-9123.00, Strong.
- Headline: Secondary school (80.22%) · Diploma / associate degree (17.01%).
- Ladder: Secondary school; Diploma / associate degree.
- Apprenticeship: Screen Printer; Sign Writer, Hand; Decorator (Glass Mfg) (years: none).
- Training: On the job: usually beyond a short demonstration, up to 1 month. On-site training: usually none. Experience: none shown.
- Licence note: yes.
- Sensible? Routes are plausible for the career. The career as a top Strong match for a cook is the engine's call, not Routes'. The licence note for a painting and decorating career is a bit broad but follows the fixed rule.

### student-teaching
Education student, maths subject, mentors younger pupils.
- Career: Training and Development Specialists, 13-1151.00, Strong.
- Headline: Bachelor's (78.26%) · Diploma / associate degree (13.05%).
- Ladder: Foundation / pre-university; Diploma / associate degree; Bachelor's, fields: Organizational Communication, General; Educational/Instructional Technology; Adult and Continuing Education and Teaching; Industrial and Organizational Psychology; Human Resources Management/Personnel Administration, General (plus Human Resources Development); +1 more field.
- Apprenticeship: Workforce Development Analyst; Fire Department Training Officer; Workforce Development Specialist (years: none).
- Training: On the job: usually over 6 months, up to 1 year. On-site training: usually over 1 month, up to 3 months. Experience: usually 2-4 years in related work.
- Licence note: no.
- Sensible? Yes for levels and fields. "Fire Department Training Officer" is an odd apprenticeship title for this career.

### student-undecided-sparse
Sparse profile: school leaver with a part-time customer service job and no clear direction.
- Career: Nannies, 39-9011.01, Strong.
- Headline: Secondary school (64%) · Diploma / associate degree (24%).
- Ladder: Secondary school; Diploma / associate degree.
- Apprenticeship: none.
- Training: On the job: usually beyond a short demonstration, up to 1 month. On-site training: usually none. Experience: usually 1-2 years in related work.
- Licence note: no.
- Sensible? Yes.

### switcher-accountant
Accountant of eight years who wants a change but keeps the numbers.
- Career: Treasurers and Controllers, 11-3031.01, Strong.
- Headline: none (no education data for this career in O*NET).
- Ladder: none. After the empty-state sentence, "Fields of study that lead here": Accounting and Computer Science; Financial Analytics; Risk Management; Accounting and Finance (plus Accounting and Business/Management); Finance, General; +5 more fields.
- Apprenticeship: none.
- Training: On the job: usually beyond a short demonstration, up to 1 month. On-site training: usually none. Experience: usually over 10 years in related work.
- Licence note: no.
- Sensible? Better: a finance management career with no education distribution now shows its fields of study, and the experience line is still useful.

### switcher-nurse
Registered nurse leaving ward work.
- Career: Community Health Workers, 21-1094.00, Strong.
- Headline: none (no education data for this career in O*NET).
- Ladder: none. After the empty-state sentence, "Fields of study that lead here": Health Communication; Health and Wellness, General; Community Health Services/Liaison/Counseling; Public Health, General (plus Public Health Education and Promotion, Community Health and Preventive Medicine); +3 more fields.
- Apprenticeship: Community Health Worker; Wellness Coach (years: none).
- Training: none (no OJ, PT or RW rows).
- Licence note: no.
- Sensible? Less thin: no education data and no training lines, but the fields of study now show next to the apprenticeship. The "(Nof)" duplicate of "Community Health Worker" is merged (R29).

### switcher-chef
Head chef tired of kitchen hours.
- Career: Chefs and Head Cooks, 35-1011.00, Strong.
- Headline: Diploma / associate degree (62.5%) · Vocational certificate / diploma (16.67%).
- Ladder: Secondary school; Vocational certificate / diploma; Diploma / associate degree.
- Apprenticeship: Chief, Cook (years: none).
- Training: On the job: usually beyond a short demonstration, up to 1 month. On-site training: usually up to 1 month. Experience: usually 2-4 years in related work.
- Licence note: yes.
- Sensible? Yes. The reversed-order duplicate "Cook, Chief" is merged into "Chief, Cook" (R29).

### switcher-teacher
Secondary maths teacher looking beyond the classroom.
- Career: Training and Development Specialists, 13-1151.00, Strong. Routes identical to student-teaching above.
- Headline: Bachelor's (78.26%) · Diploma / associate degree (13.05%).
- Ladder, apprenticeship and training: as for student-teaching (same career).
- Licence note: no.
- Sensible? Yes, same caveat about "Fire Department Training Officer".

### switcher-electrician
Electrician of ten years interested in renewables.
- Career: Elevator and Escalator Installers and Repairers, 47-4021.00, Strong.
- Headline: Secondary school (47.49%) · Vocational certificate / diploma (47.14%).
- Ladder: Secondary school; Vocational certificate / diploma.
- Apprenticeship: Elevator Repairer; Elevator Constructor; Transit Elevator Escalator Technician (years: none).
- Training: On the job: usually over 4 years, up to 10 years. On-site training: usually over 1 month, up to 3 months. Experience: none shown.
- Licence note: yes.
- Sensible? Yes, a trade route with apprenticeship and a long on-the-job line.

### switcher-retail-sparse
Sparse profile: retail worker of five years who wants something better.
- Career: Real Estate Sales Agents, 41-9022.00, Strong.
- Headline: none (no education data for this career in O*NET).
- Ladder: none. After the empty-state sentence, "Fields of study that lead here": Real Estate Development; Real Estate (no further fields).
- Apprenticeship: Real Estate Sales Agent (years: none).
- Training: On the job: usually over 1 month, up to 3 months. On-site training: usually none. Experience: usually none.
- Licence note: no.
- Sensible? Thin but not bare: no education data, two fields of study shown. In many countries this work is licensed, but the licence note is by design limited to Trades, so none is shown.

### holdout-social-worker
Social work graduate who did placements in family support.
- Career: Child, Family, and School Social Workers, 21-1021.00, Strong.
- Headline: Bachelor's (68.66%) · Master's (25.83%).
- Ladder: Foundation / pre-university; Bachelor's with specialisations Developmental and Child Psychology (plus Developmental and Adolescent Psychology), Juvenile Corrections, Social Work (plus Youth Services/Administration, Forensic Social Work), +2 more fields; Master's with the same specialisations.
- Apprenticeship: none.
- Training: On the job: none shown. On-site training: usually up to 1 month. Experience: usually 2-4 years in related work.
- Licence note: no.
- Sensible? Yes, a clean degree ladder.

### holdout-mechanic
Car mechanic with a trade diploma, works on engines and brakes and runs the diagnostic scanner.
- Career: Electric Motor, Power Tool, and Related Repairers, 49-2092.00, Strong.
- Headline: Vocational certificate / diploma (39.17%) · Secondary school (32.79%).
- Ladder: Secondary school; Vocational certificate / diploma; Diploma / associate degree.
- Apprenticeship: Battery Repairer; Repairer, Handtools; Transformer Repairer (years: none).
- Training: On the job: usually over 6 months, up to 1 year. On-site training: usually up to 1 month. Experience: usually 2-4 years in related work.
- Licence note: yes.
- Sensible? Yes. The apprenticeship titles are loosely related (RAPIDS crosswalk titles).

### holdout-marketing
Marketing graduate who ran social media for a student society.
- Career: Public Relations Specialists, 27-3031.00, Strong.
- Headline: Bachelor's (90.91%).
- Ladder: Foundation / pre-university; Bachelor's with specialisations Communication, General (plus Speech Communication and Rhetoric); Public Relations, Advertising, and Applied Communication (plus Public Relations/Image Management, Political Communication, Health Communication); +5 more fields.
- Apprenticeship: Public Affairs; Marketing Coordinator (years: none).
- Training: On the job: usually over 1 month, up to 3 months. On-site training: usually none. Experience: usually 2-4 years in related work.
- Licence note: no.
- Sensible? Levels and fields yes. "Services (Base Facilities), (3m0x1)", a US Air Force specialty code, is dropped (R29).

## Observations

Reported only, except items 1, 3 and 4: item 1 is addressed by showing fields of study when there is no education data, items 3 and 4 were fixed by R29 (and the military-title cleaning later tightened: a "(Mil Only)" marker drops a title, and only a short code-only token with a digit counts as a specialty code).

1. Four personas' top careers have no RL data: Data Scientists (student-data), Treasurers and Controllers (switcher-accountant), Community Health Workers (switcher-nurse), Real Estate Sales Agents (switcher-retail-sparse). This is a O*NET 31.0 data gap, shown honestly. It was a thin result for 4 of 15 (27%) personas. All four have CIP links, so Routes now keeps the empty-state sentence and adds "Fields of study that lead here" below it (top 6 fields or series in CIP order, the rest under "more", no degree level or ladder step invented), still followed by the apprenticeship, training lines and footer. The gap itself remains: no usual level is shown for them.
2. Every apprenticeship has null years, as designed (R12). No persona or Electricians shows a duration.
3. Some RAPIDS apprenticeship titles were not civilian-readable. Ruling R29 now cleans them before the cut to 3: a title with a parenthesised token containing a digit (a military specialty code such as "(3m0x1)", Public Relations Specialists) is dropped, and "(Nof)" markers are stripped (Physical Therapist Assistants, Community Health Workers). Cleaned-out titles let the next ones in. Odd but legitimate crosswalk titles remain ("Fire Department Training Officer" for Training and Development Specialists, "Neon-Sign Servicer" for Electricians, "Machine Learning Data Curator" for Data Scientists): the crosswalk drives those and is left alone.
4. Duplicates are merged after stripping, case-insensitively, with comma-reversed variants counting as one (R29): "Cook, Chief" folds into "Chief, Cook" for Chefs and Head Cooks, and "Community Health Worker (Nof)" into "Community Health Worker". If every title were cleaned out, the apprenticeship would stay with an empty titles list; no persona's top career hits that case.
5. The Foundation step appears whenever Bachelor's is at 10% or more, even when it is a minority (Physical Therapist Assistants, Bachelor's 14.88%, headline led by associate degree). This follows the spec rule but may read as if a bachelor's is the main route.
6. Master's repeats the bachelor's specialisations verbatim (Graphic Designers, Social Workers), by spec.
7. The licence note appears for Painting, Coating, and Decorating Workers and Chefs and Head Cooks, since the rule is only "Trades family with a RAPIDS link". Real Estate Sales Agents, which is licensed in many countries, gets none, since it is not in the Trades family.
8. switcher-electrician's top Strong career is the elevator trade, not Electricians (47-2111.00). That is an engine result, not a Routes issue. Electricians still shows its apprenticeship route.
9. The persona-to-career match for student-culinary-sparse (painting and decorating) and holdout-mechanic (electric motor repair rather than automotive) is an engine ranking matter, out of scope for this check.
