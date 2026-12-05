# Echelon

[![CI](https://github.com/xK3yx/Echelon/actions/workflows/ci.yml/badge.svg)](https://github.com/xK3yx/Echelon/actions/workflows/ci.yml) ![AI](https://img.shields.io/badge/AI-Groq-6366f1?style=flat-square) ![Stack](https://img.shields.io/badge/Stack-FastAPI%20%2B%20Next.js-10b981?style=flat-square) ![License](https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square)

**AI-assisted career intelligence.** Describe your skills, personality, and interests; Echelon ranks career paths against your profile using a deterministic rule engine followed by a Groq LLM re-ranker, generates a per-career skill-gap analysis with a three-phase learning roadmap, recommends YouTube playlist courses to bridge each gap, and lets you keep the conversation going with **Vantage**, an AI career-counsellor chatbot. When no strong match is found, a Stage 2.5 LLM proposal step generates speculative career suggestions tailored to your profile.

> **About this project**
> Echelon began as my final-year project for the **Diploma in Information Technology**. This repository is a refined and substantially expanded follow-on to that submission — adding resume import, dark mode, course recommendations, public share links, PDF export, an onboarding tour, deployment configs, the Vantage chatbot, and full multimodal attachment handling. The original academic version has been preserved in the v2 / v2.1 git history; the current `main` is v2.3.

## Demo

![Echelon demo: filling in the four-step profile, getting ranked career matches with a skill-gap roadmap and courses, and asking Vantage a follow-up question](docs/demo.gif)

*Recorded live on a local Docker setup with Groq. The wait for the recommendation is sped up 6x.*

---

## Features

| Feature | Details |
|---|---|
| **Profile-driven matching** | Multi-step form captures skills, interests, education, and Big Five personality scores. A deterministic rule engine scores ~25 curated tech-adjacent careers (plus optional O\*NET ingestion) on weighted skill, personality, and interest dimensions. |
| **Two-stage LLM ranking** | Top-10 rule candidates re-ranked by a Groq LLM (`openai/gpt-oss-120b` by default) with explicit guidance to question narrow-specialty bias. Returns top 5 with fit reasoning, strengths, risks, and confidence. |
| **Speculative career proposal** | When no rule score clears the threshold, a Stage 2.5 LLM generates novel career suggestions from your profile combination, persisted with a clear "AI Suggested" badge. |
| **Skill gaps + learning roadmap** | Per-career: gap skills tagged easy / medium / hard by a smaller, faster model (`openai/gpt-oss-20b`), plus a three-phase Beginner / Intermediate / Advanced roadmap. |
| **Resume import** | Upload PDF, DOCX, or TXT to pre-fill the form. Multi-stage validation: size → MIME (libmagic) → text extraction (pypdf, pdfplumber fallback for graphically-designed CVs, python-docx) → heuristic resume detection → structured LLM extraction → confidence threshold. |
| **YouTube playlist courses** | Each career card has a "Bridge the gap" section. YouTube provider returns full course **playlists** (not single videos); Tavily provider adds curated platforms (Udemy, Coursera, edX, freeCodeCamp). LLM ranks the combined pool and picks the 5 most relevant. Cached per career for 7 days. |
| **Vantage chatbot** | Floating chat widget on the results page. Knows your full profile and recommendation context, answers follow-ups ("why is full-stack ranked above frontend?", "what should I learn first?"), and accepts attachments — PDFs, DOCXs, TXT files (text-extracted into context) and images (sent to a Groq vision model). |
| **Public share links** | One-click Share button copies a `/r/{id}` URL to the clipboard; the public page renders the full analysis without authentication. |
| **PDF export** | Print-ready A4 report via WeasyPrint — includes score breakdown, skill gaps, and full roadmap. Rendered off the event loop. |
| **"How we scored this"** | Four-bar score breakdown surfacing rule sub-scores (skill 45 / optional 15 / personality 25 / interests 15) plus total rule score and LLM confidence, with inline tooltips explaining what each number means. |
| **Dark / light / system theme** | Persisted via `next-themes`. Affects every page and the Vantage widget. |
| **Onboarding tour** | First-visit four-step react-joyride walkthrough on the profile page. Dismissible; flag stored in `localStorage`. |

---

## Tech stack

**Backend** — FastAPI 0.111 · SQLAlchemy 2 (async) · Alembic · Pydantic v2 · PostgreSQL 15 · WeasyPrint + Jinja2 · pypdf / pdfplumber / python-docx / python-magic · slowapi · httpx
**LLM** — Groq Cloud (`openai/gpt-oss-120b` for ranking + chat, `openai/gpt-oss-20b` for extraction tasks, `qwen/qwen3.8-27b` for Vantage image messages). Every model is configurable via `GROQ_MODEL_*` env vars, because Groq retires models periodically
**Frontend** — Next.js 14 (App Router) · TypeScript strict · Tailwind CSS · shadcn/ui · TanStack Query · React Hook Form · Zod · next-themes · react-joyride · lucide-react
**Infra** — Docker Compose for local dev · Railway (backend + Postgres) · Vercel (frontend)

---

## Data sources

| Badge | Source | Notes |
|---|---|---|
| **O\*NET** | [O\*NET OnLine](https://www.onetonline.org/) — U.S. Department of Labor | ~200 knowledge-work occupations from O\*NET 28.x+. Optional ingestion via `make ingest-onet` (not needed in Phase 1). US-centric; international titles may differ. |
| **Curated** | Hand-authored entries in `backend/app/seed/careers.json` | ~25 tech-adjacent roles. Loaded automatically when the backend starts. Supplements O\*NET. |
| **Proposed** | LLM-generated when no O\*NET / curated career matches well | Speculative, displayed with a warning badge. Not promoted into the catalogue without admin review. |
| **YouTube** | YouTube Data API v3 | Full course playlists. No partnership with YouTube or creators. |
| **Tavily** | Tavily Search API | Web results from Udemy, Coursera, edX, Pluralsight, LinkedIn Learning, freeCodeCamp, Skillshare, DataCamp, Kaggle, YouTube. |

**O\*NET attribution (CC BY 4.0 — required):**
> "This product uses data from O\*NET OnLine by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). O\*NET® is a trademark of USDOL/ETA."

---

## Honest disclaimers

- **Academic / portfolio project** — built originally as a diploma final-year project and refined since. Not validated by career counsellors or industry research, and not a production product.
- **Curated dataset** — the career database covers ~25 hand-authored roles by default plus optional O\*NET ingestion. It does not cover every career.
- **LLM non-determinism** — rankings, reasoning, roadmaps, and Vantage replies come from Groq. Identical inputs may produce different outputs. The "Re-run" button intentionally exploits this.
- **Resume parsing is heuristic** — accuracy depends on file quality and formatting. Always review pre-filled fields before submitting.
- **Confidence scores are approximations** — the rule-based score is a weighted sum of categorical matches; the LLM confidence is a model self-assessment. Neither is a statistically validated predictor of career success.
- **Vantage is an assistant, not an advisor** — it answers questions about your specific recommendation, but its replies are AI-generated estimates.
- **No authentication** — profile submissions and recommendations are anonymous. Possession of a recommendation UUID is enough to view, share, export, or chat. Do not submit real personal data.
- **No partnerships** — Echelon has no relationships with YouTube, Tavily, course creators, employers, or educational institutions.
- **Not career advice** — output is illustrative. Consult a qualified career advisor before making major decisions.

---

## Architecture

```
Browser (Next.js 14 App Router)
    │
    ├─ /                 → landing page, dark-mode toggle
    ├─ /profile          → multi-step form, resume upload, onboarding tour
    ├─ /results/{id}     → career cards, course playlists, share / PDF buttons, Vantage widget
    └─ /r/{id}           → public share page (no auth required)
    │
    │  POST /api/profiles
    │  POST /api/recommendations
    │  GET  /api/recommendations/{id}
    │  POST /api/recommendations/{id}/share
    │  GET  /api/recommendations/{id}/public
    │  GET  /api/recommendations/{id}/pdf
    │  POST /api/resume/parse
    │  GET  /api/courses/recommend
    │  GET  /api/chat/{recommendation_id}/messages
    │  POST /api/chat/{recommendation_id}/messages   (multipart: text + optional file)
    ▼
FastAPI (Python 3.11)
    │
    ├─ Stage 1: Rule scoring (deterministic)
    │    skill × 0.45 + optional × 0.15 + personality × 0.25 + interest × 0.15
    │    Education soft penalty: high_school + high-difficulty career → score × 0.7
    │    Top 10 candidates passed to Stage 2
    │
    ├─ Stage 2: Groq re-rank (gpt-oss-120b, temp 0.3)
    │    Returns top 5 with fit_reasoning, strengths, risks, confidence
    │    Prompt explicitly warns against narrow-specialty over-fitting
    │
    ├─ Stage 2.5: LLM career proposal (only when top score < propose_threshold)
    │    Generates speculative careers not in the database
    │
    ├─ Stage 3: Batched gap tagging + roadmap
    │    3-phase roadmap per career; skill difficulty tagged by gpt-oss-20b
    │
    ├─ Resume parsing: size → MIME → extract → heuristic → LLM → confidence threshold
    │
    ├─ Course recommendations: parallel YouTube + Tavily → URL dedup → LLM rank → 7-day cache
    │
    └─ Vantage chat: load history → build context (profile + recommendation + last 12 turns)
                     → process attachment (text extract or base64-image) → Groq → persist both turns
    │
    PostgreSQL (SQLAlchemy async + Alembic migrations)
       tables: users · profiles · careers · recommendations · course_cache · chat_messages
```

---

## Required environment variables

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL connection string (`postgresql+asyncpg://...`) |
| `GROQ_API_KEY` | Yes | Groq API key — [console.groq.com](https://console.groq.com) |
| `ADMIN_TOKEN` | Recommended | Secret token for admin endpoints. Empty string disables admin routes. |
| `NEXT_PUBLIC_API_URL` | Set automatically by Docker Compose; required on Vercel | Backend API base URL, e.g. `http://localhost:8000/api` |
| `PUBLIC_BASE_URL` | Production | Deployed frontend origin, added to the backend CORS allow-list, e.g. `https://echelon.vercel.app`. Not needed locally; share links use the address in the browser. |
| `YOUTUBE_API_KEY` | Optional | YouTube Data API v3. Course recommendations omit YouTube hits when absent. |
| `TAVILY_API_KEY` | Optional | Tavily Search API. Falls back to YouTube-only when absent. |
| `MAX_UPLOAD_SIZE_MB` | Optional | Max resume file size in MB (default `5`) |
| `RESUME_CONFIDENCE_THRESHOLD` | Optional | Combined parse confidence floor (default `0.4`) |
| `GROQ_MODEL_RANKING`, `GROQ_MODEL_CHAT` | Optional | Main model for ranking, roadmaps, and Vantage (default `openai/gpt-oss-120b`) |
| `GROQ_MODEL_EXTRACTION` | Optional | Faster model for resume extraction, gap tagging, and course ranking (default `openai/gpt-oss-20b`) |
| `GROQ_MODEL_CHAT_VISION` | Optional | Image-capable model for Vantage image attachments (default `qwen/qwen3.8-27b`) |
| `PROPOSE_THRESHOLD` | Optional | Rule score below which LLM career proposal triggers (default `0.4`) |
| `COURSE_CACHE_TTL_DAYS` | Optional | Days to cache course results per career slug (default `7`) |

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

There are no manual migrate or seed steps: the backend waits for Postgres, runs migrations and seeds the curated careers on first start (when the careers table is empty). Add `YOUTUBE_API_KEY` and `TAVILY_API_KEY` to `.env` to enable the course section (optional).

**Changing ports.** The defaults are web 3000 and API 8000. If either is taken, set `ECHELON_WEB_PORT` and/or `ECHELON_API_PORT` in `.env`.

- If you change `ECHELON_API_PORT`, rebuild with `docker compose up --build -d`: the frontend bakes the API address in at build time.

### Windows

If PowerShell refuses to run the doctor, use `powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1`.

The command table below uses a one-line `dev` helper for the dev overlay. Paste it into your PowerShell session first (it lasts until you close the window):

```powershell
function dev { docker compose -f docker-compose.yml -f docker-compose.dev.yml @args }
```

### Developing

The dev overlay adds live-reload bind mounts, `next dev`, Postgres on `localhost:5432`, and mounts `./data` into the backend:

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
| `make lint` | `dev exec backend ruff check app/` and `dev exec backend black --check app/` |
| `make ingest-onet ONET_DIR=/data/onet` | `dev exec backend python scripts/ingest_onet.py --data-dir /data/onet` |
| `make migrate` (optional) | `dev exec backend alembic upgrade head` |
| `make seed` (optional) | `dev exec backend python -m app.seed.seed` |

`test`, `lint` and `ingest-onet` need the dev overlay running (`make dev`, or `dev up -d`). `migrate` and `seed` are optional: the backend already does both on start.

### O\*NET catalogue (optional)

Phase 1 does not need O\*NET. The curated careers seeded at start are enough to use the whole app. To add the full catalogue of ~200 occupations, download the O\*NET 28.x+ text files from [onetcenter.org](https://www.onetcenter.org/database.html), extract them into `./data/onet/`, start the dev overlay, then run `make ingest-onet ONET_DIR=/data/onet`.

### Running tests

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
make test
```

Tests share the dev database. The pytest session finalizer cleans up Career rows created by integration test fixtures so the dev database stays uncluttered.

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
3. Set the remaining environment variables in the Railway dashboard (`GROQ_API_KEY`, `ADMIN_TOKEN`, optional `YOUTUBE_API_KEY` / `TAVILY_API_KEY`, plus `PUBLIC_BASE_URL` once you know your Vercel URL).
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
| `POST` | `/api/profiles` | Create an anonymous profile |
| `GET` | `/api/profiles/{id}` | Read a profile |
| `GET` | `/api/profiles/{id}/matches` | Rule-based matches preview |
| `GET` | `/api/careers` | List all verified careers |
| `GET` | `/api/careers/{slug}` | Single career detail |
| `POST` | `/api/recommendations` | Run the full AI pipeline (Stage 1 → 2 → 2.5 → 3) |
| `GET` | `/api/recommendations/{id}` | Fetch a recommendation |
| `POST` | `/api/recommendations/{id}/share` | Mark as public |
| `GET` | `/api/recommendations/{id}/public` | Fetch without auth (requires `is_public = true`) |
| `GET` | `/api/recommendations/{id}/pdf` | Download PDF report |
| `POST` | `/api/resume/parse` | Parse a resume → structured profile fields |
| `GET` | `/api/courses/recommend` | Ranked course playlists for a career slug |
| `GET` | `/api/chat/{recommendation_id}/messages` | Vantage chat history |
| `POST` | `/api/chat/{recommendation_id}/messages` | Send a Vantage message (multipart, text + optional file) |
| `POST` | `/api/analyze` | Standalone gap analysis for a (profile, career) pair |

Admin endpoints (`/api/admin/...`) require `Authorization: Bearer <ADMIN_TOKEN>`.

---

## Limitations

- **US-centric career data** — O\*NET is a US government dataset. Job titles and skill expectations may differ in other countries.
- **No real-time labour market data** — salary ranges, demand trends, and hiring rates are not included.
- **LLM output is non-deterministic** — the same profile may produce different rankings across runs.
- **Resume parsing is heuristic** — accuracy depends on file quality and formatting. Scanned PDFs will fail; heavily styled CVs may need the pdfplumber fallback path.
- **Course relevance scores are estimates** — the LLM scores playlists from title, channel, and description snippet alone. It does not watch the content.
- **Vantage replies are AI-generated** — Vantage cites your profile and recommendation faithfully, but its phrasing and emphasis are model output, not professional advice.
- **No accessibility audit** — the UI has not been formally audited against WCAG 2.1.

---

## Licence and credits

Code in this repository is released under the [MIT License](LICENSE). Career data attribution to O\*NET / U.S. Department of Labor (CC BY 4.0) is required wherever the dataset is used.

Originally submitted as my final-year project for the **Diploma in Information Technology**. The version on `main` is a substantially refined and expanded follow-on with features that were beyond the scope of the original submission.
