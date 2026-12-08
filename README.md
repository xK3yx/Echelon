# Echelon

[![CI](https://github.com/xK3yx/Echelon/actions/workflows/ci.yml/badge.svg)](https://github.com/xK3yx/Echelon/actions/workflows/ci.yml) ![AI](https://img.shields.io/badge/AI-Groq-6366f1?style=flat-square) ![Stack](https://img.shields.io/badge/Stack-FastAPI%20%2B%20Next.js-10b981?style=flat-square) ![License](https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square)

**AI-assisted career intelligence, grounded in O\*NET.** Describe your skills, interests and work styles; Echelon scores every O\*NET occupation against your profile with a deterministic engine, shows the careers that fit in three tiers (strong, stretch, wildcard) with the evidence behind each one, builds learning paths from real course playlists, and lets you keep the conversation going with **Vantage**, an AI career-counsellor chatbot. You can steer the results ("More like this", "Not for me") and every change replays over the same scores.

> **About this project**
> Echelon began as my final-year project for the **Diploma in Information Technology**. This repository is a refined and substantially expanded follow-on to that submission — adding an O\*NET-grounded career engine, resume import, course recommendations, public share links, PDF export, deployment configs, the Vantage chatbot, and full multimodal attachment handling. The original academic version has been preserved in the v2 / v2.1 git history; the current `main` is v2.3.

## Demo

Your results are drawn as a night star chart: you are the pole, three rings are the tiers (Strong fit, Stretch, Wildcard), eight sectors are the career families, and each career is a star whose size and brightness come from how well it fits.

![Results as a star chart: you at the centre, tier rings, career families around the rim, and the focused career's evidence in a side panel](docs/screenshots/results-chart.png)

The list view is the full equivalent of the chart, for keyboard and screen-reader use:

![Results as a list: careers grouped by tier, brightest first, with the focused career's evidence beside it](docs/screenshots/results-list.png)

A career's page holds its evidence, learning path, **Routes in** and **Find openings** (both expanded here):

![A career page with Routes in and Find openings expanded](docs/screenshots/career-detail.png)

| Landing | Results on a phone (390 x 844) |
|---|---|
| ![Landing page](docs/screenshots/landing.png) | ![Results on a phone: chart above, evidence and a sticky action bar below](docs/screenshots/results-phone.png) |

The earlier recording below shows the previous design of the app (a card-based results page and a light/dark theme); it is kept for the flow and will be re-recorded for the star chart.

![Echelon demo (previous design): filling in the profile, getting career matches, and asking Vantage a follow-up question](docs/demo.gif)

---

## Features

| Feature | Details |
|---|---|
| **O\*NET-grounded matching** | Every O\*NET occupation is scored on three parts: your RIASEC interests, how your skills map onto O\*NET skill and knowledge elements, and your work styles. Scoring is deterministic: the same profile gives the same results. |
| **Evidence for every career** | Each career shows its transferable skills, its gaps (with the O\*NET level required), the interests and work styles that line up, and its O\*NET job zone. Explanations are worded by an LLM from that evidence only, validated in code, and replaced by a template if they are not backed by it. |
| **Steering** | "More like this" and "Not for me" re-rank the results; "Restore" undoes a dismissal. The steering history is stored and replayed, so results stay reproducible. |
| **Routes in** | On each career's page: the usual education levels for the career (O\*NET's own shares), the fields of study that lead to it, recognised apprenticeships, and typical on-the-job training and experience. Every number is labelled with its source ("O\*NET, US data" or "US programmes"), and no universities or programmes are named. **This is US data (O\*NET): degree names and routes differ by country**, and each Routes section says so. Careers that usually need a higher education level than you entered say so in plain words rather than being hidden. |
| **Find openings** | On each career's page (and the share page; not the PDF): the career's everyday job titles and links to job sites' own search pages, international and remote-friendly sites first. **Links only**: they open in a new tab with `rel="noopener noreferrer"`, and nothing about you is sent. CI checks the site list for dead links every week and fails the run when one is found; the list is then edited by hand. |
| **Learning paths on demand** | One step per gap, each with real course playlists. Each course shows its own length where the provider gives one; Echelon never totals or estimates time. |
| **Resume import** | Upload PDF, DOCX, or TXT to pre-fill your skills. Multi-stage validation: size → MIME (libmagic) → text extraction (pypdf, pdfplumber fallback for graphically-designed CVs, python-docx) → heuristic resume detection → structured LLM extraction → confidence threshold. |
| **YouTube playlist courses** | YouTube returns full course **playlists** (not single videos); Tavily adds curated platforms (Udemy, Coursera, edX, freeCodeCamp). An LLM ranks the pool. Cached for 7 days. |
| **Vantage chatbot** | Floating chat widget on the results page. On a career's page it is scoped to that career and sees its Routes in too. Knows your profile, your results with their evidence and your steering history; answers follow-ups ("why is full-stack ranked above frontend?", "what should I learn first?"), and accepts attachments — PDFs, DOCXs, TXT files (text-extracted into context) and images (sent to a Groq vision model). |
| **Public share links** | One-click Share button copies a `/r/{share_id}` URL (a random id, never the recommendation's own) to the clipboard; the public page renders the full analysis, including Routes in and Find openings, without authentication. |
| **PDF export** | Print-ready A4 report via WeasyPrint on a light paper ground: the star chart drawn as a plate, the three tiers, each career's explanation, transferable skills, gaps, learning path and Routes in, the skills not matched to O\*NET, and the O\*NET attribution. Missing learning paths for strong matches are built when you export. |
| **One night palette (no light mode)** | The interface uses one fixed night palette, chosen for the star chart, so there is no theme toggle and `next-themes` has been removed. The design system is written up in [DESIGN.md](DESIGN.md). The PDF is the one exception: it is printed, so it uses a light paper ground. |
| **Accessible by design** | The list view is the full equivalent of the chart; the chart is keyboard-operable (arrow keys, Home, End) with a live announcement; motion is off under `prefers-reduced-motion`; layouts work at 360 px and respect device safe areas. |

---

## Tech stack

**Backend** — FastAPI 0.111 · SQLAlchemy 2 (async) · Alembic · Pydantic v2 · PostgreSQL 15 · WeasyPrint + Jinja2 · pypdf / pdfplumber / python-docx / python-magic · slowapi · httpx
**LLM** — Groq Cloud (`openai/gpt-oss-120b` for Vantage chat, `openai/gpt-oss-20b` for skill normalisation, explanations and extraction, `qwen/qwen3.8-27b` for Vantage image messages). Every model is configurable via `GROQ_MODEL_*` env vars, because Groq retires models periodically
**Frontend** — Next.js 14 (App Router) · TypeScript strict · Tailwind CSS · Radix primitives · TanStack Query · React Hook Form · Zod · lucide-react · EB Garamond and Hanken Grotesk, self-hosted via `next/font`
**Infra** — Docker Compose for local dev · Railway (backend + Postgres) · Vercel (frontend)

---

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

---

## Honest disclaimers

- **Academic / portfolio project** — built originally as a diploma final-year project and refined since. Not validated by career counsellors or industry research, and not a production product.
- **O\*NET coverage** — the engine covers the 910 occupations in the O\*NET snapshot. It does not cover every career, and O\*NET data is US-centric.
- **LLM wording** — scores, tiers and evidence are deterministic; only the explanations' wording and Vantage's replies come from Groq, so those may differ between runs.
- **Resume parsing is heuristic** — accuracy depends on file quality and formatting. Always review pre-filled fields before submitting.
- **Scores are approximations** — a fit score is a weighted blend of interest, skill and work-style similarity. It is not a statistically validated predictor of career success.
- **Vantage is an assistant, not an advisor** — it answers questions about your specific recommendation, but its replies are AI-generated estimates.
- **No authentication** — profile submissions and recommendations are anonymous. Possession of a recommendation UUID is enough to view, steer, share, export, or chat. Do not submit real personal data.
- **No partnerships** — Echelon has no relationships with YouTube, Tavily, course creators, employers, or educational institutions.
- **Not career advice** — output is illustrative. Consult a qualified career advisor before making major decisions.

---

## Architecture

```
Browser (Next.js 14 App Router)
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
    ├─ Course recommendations: parallel YouTube + Tavily → URL dedup → LLM rank → 7-day cache
    └─ Vantage chat: profile + results with evidence + steering history + last 12 turns → Groq
    │
    PostgreSQL (SQLAlchemy async + Alembic migrations)
       tables: profiles · recommendations · course_cache · chat_messages · onet_*
```

---

## Required environment variables

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL connection string (`postgresql+asyncpg://...`) |
| `GROQ_API_KEY` | Yes | Groq API key — [console.groq.com](https://console.groq.com) |
| `NEXT_PUBLIC_API_URL` | Set automatically by Docker Compose; required on Vercel | Backend API base URL, e.g. `http://localhost:8000/api` |
| `PUBLIC_BASE_URL` | Production | Deployed frontend origin, added to the backend CORS allow-list, e.g. `https://echelon.vercel.app`. Not needed locally; share links use the address in the browser. |
| `YOUTUBE_API_KEY` | Optional | YouTube Data API v3. Course recommendations omit YouTube hits when absent. |
| `TAVILY_API_KEY` | Optional | Tavily Search API. Falls back to YouTube-only when absent. |
| `MAX_UPLOAD_SIZE_MB` | Optional | Max resume file size in MB (default `5`) |
| `RESUME_CONFIDENCE_THRESHOLD` | Optional | Combined parse confidence floor (default `0.4`) |
| `GROQ_MODEL_CHAT` | Optional | Main model for Vantage (default `openai/gpt-oss-120b`) |
| `GROQ_MODEL_EXTRACTION` | Optional | Faster model for skill normalisation, explanations, resume extraction, and course ranking (default `openai/gpt-oss-20b`) |
| `GROQ_MODEL_CHAT_VISION` | Optional | Image-capable model for Vantage image attachments (default `qwen/qwen3.8-27b`) |
| `COURSE_CACHE_TTL_DAYS` | Optional | Days to cache course results (default `7`) |

Run the doctor (see Quick start) to create `.env` from `.env.example`, then fill in the required values. `DATABASE_URL` is set for you by Docker Compose.

---

## Running locally

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop) (Windows, macOS or Linux). Nothing else is needed: Python, Node and Postgres all run in containers.
- A free [Groq API key](https://console.groq.com/keys).

### Quick start

```powershell
git clone https://github.com/xK3yx/Echelon.git
cd Echelon

# Check your machine. Offers to create .env, then tells you what to fix.
.\scripts\doctor.ps1            # Windows PowerShell
# sh scripts/doctor.sh          # macOS, Linux, Git Bash

# Paste your Groq key into .env (GROQ_API_KEY=...), then:
docker compose up --build -d
```

Open [http://localhost:3000](http://localhost:3000). The first build takes a few minutes; later starts are fast.

There are no manual migrate or seed steps: the backend waits for Postgres, runs migrations and loads the O\*NET snapshot on first start (when no O\*NET data is loaded yet). Add `YOUTUBE_API_KEY` and `TAVILY_API_KEY` to `.env` to enable the course section (optional).

**Changing ports.** The defaults are web 3000 and API 8000. If either is taken, set `ECHELON_WEB_PORT` and/or `ECHELON_API_PORT` in `.env`.

- If you change `ECHELON_API_PORT`, rebuild with `docker compose up --build -d`: the frontend bakes the API address in at build time.

### Windows

If PowerShell refuses to run the doctor, use `powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1`.

The command table below uses a one-line `dev` helper for the dev overlay. Paste it into your PowerShell session first (it lasts until you close the window):

```powershell
function dev { docker compose -f docker-compose.yml -f docker-compose.dev.yml @args }
```

### Developing

The dev overlay adds live-reload bind mounts, `next dev`, Postgres on `localhost:5432`, and mounts `./data` into the backend at `/data`:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

`make dev` runs the same command.

### Commands (make and plain Docker)

`make` is optional. On Windows, run the right-hand column directly; rows starting with `dev` use the helper from the [Windows](#windows) section.

| `make` target | Plain command |
|---|---|
| `make doctor` | `.\scripts\doctor.ps1` (or `sh scripts/doctor.sh`) |
| `make up` | `docker compose up --build -d` |
| `make dev` | `dev up --build` |
| `make down` | `docker compose down` |
| `make test` | `dev exec backend pytest tests/ -v` |
| `make lint` | `dev exec backend ruff check app eval tests` and `dev exec backend black --check app eval tests` |
| `make migrate` (optional) | `dev exec backend alembic upgrade head` |

`test` and `lint` need the dev overlay running (`make dev`, or `dev up -d`). `migrate` is optional: the backend already migrates and loads O\*NET on start.

### Running tests

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
make test
```

Tests run against a separate `<database>_test` database, which the session resets, so the dev database is never touched.

### Updating backend dependencies

Backend dependencies are pinned in `backend/requirements.lock` and `backend/requirements-dev.lock`. After editing `backend/pyproject.toml`, regenerate both with [uv](https://docs.astral.sh/uv/) (the lockfiles were generated with uv 0.12.13), from the `backend/` directory:

```bash
uv pip compile pyproject.toml --universal --python-version 3.11 -o requirements.lock
uv pip compile pyproject.toml --universal --extra dev --python-version 3.11 -o requirements-dev.lock
```

### Troubleshooting

Run the doctor first; it catches most of these. Each row is one line you can act on.

| What you see | What to do |
|---|---|
| `FIX docker: ...` | Start Docker Desktop and wait until it says Engine running. |
| `FIX .env: ...` / `env file ... .env not found` | Copy `.env.example` to `.env` (`Copy-Item .env.example .env` in PowerShell, `cp .env.example .env` elsewhere), or let the doctor create it. |
| `FIX GROQ_API_KEY: ...` | Get a key at [console.groq.com/keys](https://console.groq.com/keys) and paste it into `.env` as `GROQ_API_KEY=...`. |
| `FIX port 3000: ...` / `Bind for 0.0.0.0:3000 failed: port is already allocated` | Another program (or a previous Echelon stack) holds the port. Set `ECHELON_WEB_PORT=3001` in `.env`, or run `docker compose down` to stop the old stack. |
| `FIX port 8000: ...` / `port is already allocated` on 8000 | Set `ECHELON_API_PORT=8001` in `.env`, then `docker compose up --build -d`. |
| `Echelon: cannot reach the database at <host>:<port> after 30 tries. Is the postgres container running? Try: docker compose ps` | Run `docker compose ps`. If postgres is not healthy, check `docker compose logs postgres`, then `docker compose up -d`. |
| `Echelon: fix these in your .env file:` followed by variable names | Open `.env` and correct the listed variables. |
| Backend log warns that `GROQ_API_KEY` is a placeholder | Paste a real key into `.env`, then `docker compose up -d` to restart. |
| `WARN .env was saved with Windows line endings` | Safe to ignore: Echelon handles Windows line endings and byte-order marks. |

---

## Deployment

### Backend → Railway

1. Create a Railway project and add a Postgres plugin (provides `DATABASE_URL` automatically).
2. Point the service at this repo and set `RAILWAY_DOCKERFILE_PATH=backend/Dockerfile.production`.
3. Set the remaining environment variables in the Railway dashboard (`GROQ_API_KEY`, optional `YOUTUBE_API_KEY` / `TAVILY_API_KEY`, plus `PUBLIC_BASE_URL` once you know your Vercel URL).
4. Deploy. Migrations run automatically on startup (`alembic upgrade head`).

Rate limits are keyed on the client IP from `X-Forwarded-For`, trusting only proxies in private address ranges (`FORWARDED_ALLOW_IPS` in `backend/Dockerfile.production`). If your platform's proxy connects from elsewhere, set `FORWARDED_ALLOW_IPS` to its address range. Never set it to `*`, which lets clients reset their own limits with a forged header.

### Frontend → Vercel

1. Import the repository into Vercel and set the root directory to `frontend/`.
2. Add `NEXT_PUBLIC_API_URL` pointing to your Railway backend (e.g. `https://echelon-backend.up.railway.app/api`).
3. Deploy.

After both are live, set `PUBLIC_BASE_URL` on the Railway service to your Vercel URL so CORS allows the production frontend.

---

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

---

## Limitations

- **US-centric career data** — O\*NET is a US government dataset. Job titles and skill expectations may differ in other countries. Routes in (education levels, fields of study, apprenticeships, training) is US data too: degree names and routes differ by country.
- **Find openings is links only** — Echelon does not search job boards, list vacancies or send anything about you; it links to each site's own search.
- **No real-time labour market data** — salary ranges, demand trends, and hiring rates are not included.
- **LLM wording is non-deterministic** — scores and tiers are not, but explanations and Vantage replies can differ between runs.
- **Resume parsing is heuristic** — accuracy depends on file quality and formatting. Scanned PDFs will fail; heavily styled CVs may need the pdfplumber fallback path.
- **Course relevance scores are estimates** — the LLM scores playlists from title, channel, and description snippet alone. It does not watch the content.
- **Vantage replies are AI-generated** — Vantage works from your profile and results, but its phrasing and emphasis are model output, not professional advice.
- **Accessibility** — text pairs are designed to WCAG AA contrast and the list view is the full equivalent of the chart, but the UI has not had a formal third-party audit.

---

## Licence and credits

Code in this repository is released under the [MIT License](LICENSE). Career data comes from O\*NET (U.S. Department of Labor, CC BY 4.0); attribution is required wherever the dataset is used.

Originally submitted as my final-year project for the **Diploma in Information Technology**. The version on `main` is a substantially refined and expanded follow-on with features that were beyond the scope of the original submission.
