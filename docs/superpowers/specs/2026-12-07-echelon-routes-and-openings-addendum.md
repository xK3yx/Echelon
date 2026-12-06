# Echelon: "Routes in" and "Find openings" addendum

Date: 2026-12-07. Adds to `2026-12-05-echelon-rebuild-design.md` (Phase 3 surfaces, section 5.4 evidence). Approved by the owner in conversation on 2026-12-07.

## Why

Echelon gives students and professionals a direction. A career on its own isn't actionable: people also need to know *how people get into it*, through which degrees and fields of study, apprenticeships and training, and how much experience, and *where to look for work*. The owner's examples:
- an electrical engineer: which associate's, bachelor's, master's or PhD routes lead there;
- a machine learning research scientist: a computer science bachelor's, a PhD and research experience;
- electricians and plumbers: apprenticeships and training rather than degrees.

## Scope decisions (owner)

- **Degree levels and fields of study only, never specific universities or programmes.** Specific institutions go stale (new universities and programmes appear), no admission can be promised, and more options make the choice harder, not easier.
- **Levels shown:** diploma or associate degree, foundation or pre-university (as the step into a bachelor's), bachelor's with its specialisations, master's, professional degrees, and PhD. Apprenticeships and on-the-job training count as routes in their own right.
- **"Find openings" is Echelon only.** It's a quiet section of links to job sites where people run their own search. Itera, a learning app, doesn't get it.
- **International by default:** sites that work across countries come first, and the US origin of the data is stated wherever it matters.

## Data (all public, loaded into the existing O*NET snapshot)

| Need | Source | Licence |
|---|---|---|
| Share of workers at each education level | O*NET 31.0, Education, Training, and Experience, scale **RL** (Required Level of Education, 12 categories) | CC BY 4.0 (existing attribution covers it) |
| Related work experience, on-site training, on-the-job training | O*NET 31.0, Training and Experience, scales **RW**, **PT**, **OJ** | CC BY 4.0 |
| Fields of study that lead to the career | O*NET's **Education (CIP) crosswalk**: CIP 2020 programmes to O*NET-SOC (from NCES) | Public domain (US government) |
| Apprenticeships | O*NET's **Apprenticeship (RAPIDS) crosswalk**: recognised apprenticeship occupations to O*NET-SOC, with the programme term in hours where given | Public domain (US DOL) |
| Real job titles for searches | O*NET 31.0 **Sample of Reported Titles** (plus Alternate Titles as fallback) | CC BY 4.0 |

`backend/scripts/build_onet_snapshot.py` gains these files. The builder confirms each file's exact name and columns in release 31.0 before writing code. The snapshot stays one committed `.json.gz`. The added size must stay under 1 MB (trim CIP titles to codes plus a shared title table).

**No licence data.** O*NET has none, and no open dataset maps licences internationally. For careers with a RAPIDS apprenticeship in the Trades, services and technical family, the card shows a fixed note: "Many countries require a licence or certificate for this work. Check the rules where you'll work." Other careers show no licence line.

## "Routes in" (a section on every career card and in the detail view)

### What it shows, in this order

1. **Usual level.** The two most common RL buckets with their shares, from O*NET's percentages, e.g. "Bachelor's (62%) · Master's (21%)". The 12 RL categories collapse into display buckets:

| O*NET category | Shown as |
|---|---|
| Less than a high school diploma; high school | Secondary school |
| Post-secondary certificate | Vocational certificate / diploma |
| Some college courses; associate's degree | Diploma / associate degree |
| Bachelor's | Bachelor's |
| Post-baccalaureate certificate | Graduate certificate |
| Master's | Master's |
| Post-master's certificate | Post-master's certificate |
| First professional degree | Professional degree (e.g. law or medicine; names differ by country) |
| Doctoral | PhD / doctorate |
| Post-doctoral training | Postdoctoral research |

   Shares under 10% are left out of the headline but stay in the expanded view.
2. **Ladder.** The route as steps, built only from levels that carry ≥ 10% of workers, plus these rules:
   - when bachelor's is one of the levels, a first step reads "Foundation / pre-university (or equivalent school-leaving qualifications)", labelled as the usual entry to a bachelor's outside the US;
   - the bachelor's step lists **fields of study** from the CIP crosswalk (top 6 by CIP order within the career's links; the rest under "more");
   - when the CIP links span more than one 4-digit CIP series, they're grouped as **specialisations**, e.g. "Computer Science · specialisations: Artificial Intelligence, Data Science";
   - master's and PhD steps reuse the same fields, with "research experience" added to the PhD step when Related Work Experience is mostly over 4 years or the career is in Engineering and science.
3. **Apprenticeship** (when RAPIDS links exist):
   - "Apprenticeship: paid training while working";
   - the RAPIDS titles (up to 3);
   - the programme term converted to years at 2,000 hours a year, as a range across the linked programmes ("about 4–5 years in US programmes");
   - the note: "Apprenticeships exist in most countries under local names (for example vocational or TVET programmes)."
4. **Training and experience.** One line each from OJ, PT and RW, using the modal category in plain words, e.g. "On the job: usually over 1 year of training" and "Experience: most have 2–4 years in related work". These are labelled "O*NET, US data".
5. **Licence note** (apprenticeable trades only, as above).
6. **A footer on every Routes card:** "Based on US data (O*NET). Degree names and routes differ by country."

### Rules

- **Nothing invented.** Every line comes from the loaded data or is one of the fixed sentences above. The explanation LLM and Vantage may *refer* to Routes data in their context, but the existing time guard still blocks durations not present in the context.
- **Tie-in with the education gate (section 5.3 B2):** when a career is Stretch *because* the gate blocked Strong, the card's Routes section opens by default and starts with "This usually needs a <bucket>; you've told us <your level>." That's the "suggest a degree when they need one" behaviour.
- **Empty data:** if a career has no RL data, the section says "No education data for this career in O*NET." It doesn't hide silently.
- **PDF and share page:** Routes is included in both; Find openings is excluded from the PDF but included on the share page.

## "Find openings" (bottom of the career card and detail view, collapsed by default)

- A curated, committed file `backend/data/job_sites.yaml` lists job sites per career family (the 8 families) plus a general group: `{name, url, search_url_template?, scope: international|remote|regional, families: [...]}`.
- **Order:** international and remote-friendly sites first, then the big general boards.
- **Candidates for the builder to verify before adding** (each must be live, free to search, and usable from outside the US; drop any that fail):
  - general: LinkedIn Jobs, Indeed, Glassdoor;
  - remote: We Work Remotely, Remote OK, Himalayas;
  - tech and startups: Wellfound;
  - design: Dribbble Jobs;
  - research and academia: Nature Careers, EURAXESS;
  - non-profit and social work: Idealist;
  - finance: eFinancialCareers;
  - teaching: Tes Jobs.
- **Search links:**
  - the career's job titles come from Sample of Reported Titles: the first 3 titles as O*NET lists them (they're already singular and everyday, e.g. "Electrician"), never the plural SOC title;
  - where a site has a stable, documented search URL (e.g. LinkedIn's `jobs/search/?keywords=`), the card shows "Search "<title>" on <site>";
  - otherwise it links the site's home page with "Search there for "<title>"";
  - every link opens in a new tab with `rel="noopener noreferrer"`.
- **Privacy:** links only. Nothing about the person is sent anywhere, and no API calls or scraping.
- **Upkeep:** a weekly CI job runs the existing link checker over `job_sites.yaml` and fails on dead links, so a dead board gets removed rather than shown.

## Fit with the star-chart world (direction B)

Checked against the Phase 3 world rules and the mockups (`Starchart`, `StarchartList`, `StarchartPhone`):

- **Coral stays reserved** for the career in focus and the person's own steering. Routes and Openings use ink and silver only. Links are ink with an underline, and the gate reason line is ink, not coral.
- **The chart stays clean.** Routes and Openings never add marks to the chart: no badges, no "degree needed" stars, nothing on list rows either. They live in the evidence panel (one line) and the detail page.
- **Numbers on screen.** The world shows no number unless it's evidence. Education shares and apprenticeship years *are* evidence from data, and the design doc allows durations only when derived from data and labelled with their source. So each one carries "O*NET, US data" (shares, training lines) or "US programmes" (apprenticeship years). Fit, components and confidence stay hidden as before.
- **Placement in the layout:**
  - the 360 px evidence panel holds only the Routes headline ("Usually: Bachelor's · Master's") plus a "Routes in" link to the detail page;
  - the full Routes and Openings sections are on the career detail page (Read mode);
  - on phones the sticky bar stays as drawn ("Ask Vantage", "Open <career>"), and Routes is reached through "Open".
- **Type:** ladder step names in EB Garamond small caps (like chart labels), level names in italic serif (like tier names), everything else in Hanken Grotesk.
- **Motion:** the surfaces' one motion is already used (the sky turning, steering re-settling), so Routes and Openings open and close with no animation.
- **Share page and PDF:** Routes appears in both, typeset the same way. The PDF keeps its light paper ground.

## API

- `GET /api/careers/{code}/routes` → `{levels:[{bucket, share}], ladder:[{step, fields?, specialisations?, note?}], apprenticeship?:{titles, years_min, years_max}, training:{on_the_job, on_site, experience}, licence_note: bool, source_note}`
- `GET /api/careers/{code}/openings` → `{titles:[...], sites:[{name, url, search_url?, scope}]}`

Both are deterministic and cached, with no LLM. They're served from the snapshot.

## Done when

- Routes and Find openings appear on every career card and detail view, plus Routes on the share page and PDF, in the Phase 3 world.
- Tests cover the bucket mapping, the ladder rules (including foundation, specialisations and the research-experience rule), RAPIDS years, the gate tie-in, empty data, and the job-site file schema and link check.
- Spot checks in the phase 3 eval show sensible routes for the 12 + 3 personas' top careers, with Electricians showing an apprenticeship route.
