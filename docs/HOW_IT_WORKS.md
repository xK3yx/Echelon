# How Echelon works

The details behind the [README](../README.md): every feature, the architecture, where the data comes from, the API, and what Echelon does not do.

- [Features in detail](#features-in-detail)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Data sources](#data-sources)
- [API reference](#api-reference)
- [Disclaimers](#disclaimers)
- [Limitations](#limitations)

## Features in detail

| Feature | Details |
|---|---|
| **O\*NET-grounded matching** | Every O\*NET occupation is scored on three parts: your RIASEC interests, how your skills map onto O\*NET skill and knowledge elements, and your work styles. Scoring is deterministic: the same profile gives the same results. |
| **Evidence for every career** | Each career shows its transferable skills, its gaps (with the O\*NET level required), the interests and work styles that line up, and its O\*NET job zone. Explanations are worded by an LLM from that evidence only, validated in code, and replaced by a template if they are not backed by it. |
| **Steering** | "More like this" and "Not for me" re-rank the results; "Restore" undoes a dismissal. The steering history is stored and replayed, so results stay reproducible. |
| **Routes in** | On each career's page: the usual education levels for the career (O\*NET's own shares), the fields of study that lead to it, recognised apprenticeships, and typical on-the-job training and experience. Every number is labelled with its source ("O\*NET, US data" or "US programmes"), and no universities or programmes are named. **This is US data (O\*NET): degree names and routes differ by country**, and each Routes section says so. Careers that usually need a higher education level than you entered say so in plain words rather than being hidden. |
| **Find openings** | On each career's page (and the share page; not the PDF): the career's everyday job titles and links to job sites' own search pages, international and remote-friendly sites first. **Links only**: they open in a new tab with `rel="noopener noreferrer"`, and nothing about you is sent. CI checks the site list for dead links every week and fails the run when one is found; the list is then edited by hand. |
| **Learning paths on demand** | One step per gap, each with real course playlists. Each course shows its own length where the provider gives one; Echelon never totals or estimates time. |
| **Resume import** | Upload PDF, DOCX, or TXT to pre-fill your skills. Multi-stage validation: size → MIME (libmagic) → text extraction (pypdf, pdfplumber fallback for graphically-designed CVs, python-docx) → heuristic resume detection → structured LLM extraction → confidence threshold. |
| **YouTube playlist courses** | YouTube returns full course **playlists** (not single videos); Tavily adds curated platforms (Udemy, Coursera, edX, freeCodeCamp). An LLM ranks the pool. Cached for 30 days. |
| **Vantage chatbot** | Floating chat widget on the results page. On a career's page it is scoped to that career and sees its Routes in too. Knows your profile, your results with their evidence and your steering history; answers follow-ups ("why is full-stack ranked above frontend?", "what should I learn first?"), and accepts attachments — PDFs, DOCXs, TXT files (text-extracted into context) and images (sent to a Groq vision model). |
| **Public share links** | One-click Share button copies a `/r/{share_id}` URL (a random id, never the recommendation's own) to the clipboard; the public page renders the full analysis, including Routes in and Find openings, without authentication. |
| **PDF export** | Print-ready A4 report via WeasyPrint on a light paper ground: the star chart drawn as a plate, the three tiers, each career's explanation, transferable skills, gaps, learning path and Routes in, the skills not matched to O\*NET, and the O\*NET attribution. Missing learning paths for strong matches are built when you export. |
| **One night palette (no light mode)** | The interface uses one fixed night palette, chosen for the star chart, so there is no theme toggle and `next-themes` has been removed. The design system is written up in [DESIGN.md](../DESIGN.md). The PDF is the one exception: it is printed, so it uses a light paper ground. |
| **Accessible by design** | The list view is the full equivalent of the chart; the chart is keyboard-operable (arrow keys, Home, End) with a live announcement; motion is off under `prefers-reduced-motion`; layouts work at 360 px and respect device safe areas. |

## Architecture

```
Browser (Next.js 16 App Router)
    │
    ├─ /                 → landing page
    ├─ /profile          → skills, interests, work styles, education; resume upload
    ├─ /results/{id}     → star chart / list of tiered careers, evidence panel, steering, Vantage
    ├─ /results/{id}/career/{code} → one career: evidence, learning path, Routes in, Find openings
    └─ /r/{share_id}     → public share page (no auth required)
    │
    │  GET  /api/profiles/questionnaire
    │  POST /api/profiles
    │  POST /api/recommendations
    │  GET  /api/recommendations/{id}
    │  POST /api/recommendations/{id}/steer
    │  GET  /api/recommendations/{id}/careers/{code}/path
    │  POST /api/recommendations/{id}/share
    │  GET  /api/recommendations/public/{share_id}
    │  GET  /api/recommendations/{id}/pdf
    │  GET  /api/careers/{code}
    │  GET  /api/careers/{code}/routes
    │  GET  /api/careers/{code}/openings
    │  POST /api/resume/parse
    │  GET  /api/courses/recommend
    │  GET  /api/chat/{recommendation_id}/messages
    │  POST /api/chat/{recommendation_id}/messages   (multipart: text + optional file)
    ▼
FastAPI (Python 3.11)
    │
    ├─ Skill normalisation: your skills → O*NET elements (dictionary first, small LLM for the rest)
    ├─ Scoring: interest (RIASEC) + skills + work styles over every occupation, deterministic
    ├─ Steering replay, tiering (strong / stretch / wildcard), placement
    ├─ Evidence per career, then explanations (LLM wording, validated, template fallback)
    ├─ Learning paths: built on demand from course playlists, stored in the result
    ├─ Resume parsing: size → MIME → extract → heuristic → LLM → confidence threshold
    ├─ Course recommendations: YouTube + Tavily for every gap at once → filters and dedup → one LLM ranking → 30-day cache
    └─ Vantage chat: profile + results with evidence + steering history + last 12 turns → Groq
    │
    PostgreSQL (SQLAlchemy async + Alembic migrations)
       tables: profiles · recommendations · course_cache · chat_messages · onet_*
```

## Tech stack

**Backend** — FastAPI 0.111 · SQLAlchemy 2 (async) · Alembic · Pydantic v2 · PostgreSQL 15 · WeasyPrint + Jinja2 · pypdf / pdfplumber / python-docx / python-magic · slowapi · httpx
**LLM** — Groq Cloud (`openai/gpt-oss-120b` for Vantage chat, `openai/gpt-oss-20b` for skill normalisation, explanations and extraction, `qwen/qwen3.8-27b` for Vantage image messages). Every model is configurable via `GROQ_MODEL_*` env vars, because Groq retires models periodically
**Frontend** — Next.js 16 (App Router) · TypeScript strict · Tailwind CSS · Radix primitives · TanStack Query · React Hook Form · Zod · lucide-react · EB Garamond and Hanken Grotesk, self-hosted via `next/font`
**Infra** — Docker Compose for local dev · Vercel (frontend) · Render (backend) · Neon (Postgres)

## Data sources

| Badge | Source | Notes |
|---|---|---|
| **O\*NET** | [O\*NET](https://www.onetcenter.org/) — U.S. Department of Labor | A processed snapshot of O\*NET 31.0 (910 occupations) is committed to the repo and loaded into Postgres on first start. US-centric; international titles may differ. |
| **YouTube** | YouTube Data API v3 | Full course playlists. No partnership with YouTube or creators. |
| **O\*NET crosswalks and titles** | O\*NET Education (CIP) crosswalk, Apprenticeship (RAPIDS) crosswalk, and Sample of Reported Titles | Fields of study, apprenticeships and everyday job titles for Routes in and Find openings. CIP and RAPIDS are US government data; the titles are CC BY 4.0. Committed in the same processed snapshot. US-centric. |
| **Job sites** | A curated list (`backend/data/job_sites.yaml`) | Links only, to each site's own search. Checked weekly by CI, which fails the run on a dead link; the list is then edited by hand, so nothing is removed automatically. |
| **Tavily** | Tavily Search API | Web results from Udemy, Coursera, edX, Pluralsight, LinkedIn Learning, freeCodeCamp, Skillshare, DataCamp, Kaggle, YouTube. |

**O\*NET attribution (CC BY 4.0, required):**
> Includes information from O\*NET (onetcenter.org) by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license.

**Interest questions.** Echelon asks people to rate the six RIASEC interest areas directly (1 to 7) instead of embedding the O\*NET Interest Profiler's items, because the Interest Profiler's licence does not clearly allow embedding its items in an app. The questionnaire endpoint is built to accept an item set later, if the licence is clarified.

## API reference

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Liveness check, returns version |
| `GET` | `/api/profiles/questionnaire` | Interest questionnaire source and the O\*NET work styles |
| `POST` | `/api/profiles` | Create an anonymous profile (skills, interests, work styles, education) |
| `GET` | `/api/profiles/{id}` | Read a profile |
| `GET` | `/api/careers/{code}` | One O\*NET occupation: title, family, description, tasks, job zone |
| `GET` | `/api/careers/{code}/routes` | Routes in: education levels, fields of study, apprenticeships, training (O\*NET, US data) |
| `GET` | `/api/careers/{code}/openings` | Find openings: job titles and job-site search links for the career |
| `POST` | `/api/recommendations` | Run the engine and return the tiered results |
| `GET` | `/api/recommendations/{id}` | Fetch a recommendation |
| `POST` | `/api/recommendations/{id}/steer` | "more" / "less" / "restore" a career; results are re-derived |
| `GET` | `/api/recommendations/{id}/careers/{code}/path` | A career's learning path (built on first request, then stored) |
| `POST` | `/api/recommendations/{id}/share` | Make it public; returns a random `share_id` (created once) |
| `GET` | `/api/recommendations/public/{share_id}` | Fetch a shared result without auth, by its share id (no owner ids in the payload) |
| `GET` | `/api/recommendations/{id}/pdf` | Download PDF report |
| `POST` | `/api/resume/parse` | Parse a resume → structured profile fields |
| `GET` | `/api/courses/recommend` | Ranked course playlists for a career slug |
| `GET` | `/api/chat/{recommendation_id}/messages` | Vantage chat history |
| `POST` | `/api/chat/{recommendation_id}/messages` | Send a Vantage message (multipart, text + optional file) |

## Disclaimers

- **Academic / portfolio project** — built originally as a diploma final-year project and refined since. Not validated by career counsellors or industry research, and not a production product.
- **O\*NET coverage** — the engine covers the 910 occupations in the O\*NET snapshot. It does not cover every career, and O\*NET data is US-centric.
- **LLM wording** — scores, tiers and evidence are deterministic; only the explanations' wording and Vantage's replies come from Groq, so those may differ between runs.
- **Resume parsing is heuristic** — accuracy depends on file quality and formatting. Always review pre-filled fields before submitting.
- **Scores are approximations** — a fit score is a weighted blend of interest, skill and work-style similarity. It is not a statistically validated predictor of career success.
- **Vantage is an assistant, not an advisor** — it answers questions about your specific recommendation, but its replies are AI-generated estimates.
- **No authentication** — profile submissions and recommendations are anonymous. Possession of a recommendation UUID is enough to view, steer, share, export, or chat. Do not submit real personal data.
- **No partnerships** — Echelon has no relationships with YouTube, Tavily, course creators, employers, or educational institutions.
- **Not career advice** — output is illustrative. Consult a qualified career advisor before making major decisions.

## Limitations

- **US-centric career data** — O\*NET is a US government dataset. Job titles and skill expectations may differ in other countries. Routes in (education levels, fields of study, apprenticeships, training) is US data too: degree names and routes differ by country.
- **Find openings is links only** — Echelon does not search job boards, list vacancies or send anything about you; it links to each site's own search.
- **No real-time labour market data** — salary ranges, demand trends, and hiring rates are not included.
- **LLM wording is non-deterministic** — scores and tiers are not, but explanations and Vantage replies can differ between runs.
- **Resume parsing is heuristic** — accuracy depends on file quality and formatting. Scanned PDFs will fail; heavily styled CVs may need the pdfplumber fallback path.
- **Course relevance scores are estimates** — the LLM scores playlists from title, channel, and description snippet alone. It does not watch the content.
- **Vantage replies are AI-generated** — Vantage works from your profile and results, but its phrasing and emphasis are model output, not professional advice.
- **Accessibility** — text pairs are designed to WCAG AA contrast and the list view is the full equivalent of the chart, but the UI has not had a formal third-party audit.
