# Echelon Free Hosting Implementation Plan

> **For agentic workers:** use the `lean-plan-execution` skill: do these tasks yourself (no subagents unless a task grows), test-first, one review at the end. Steps use checkbox (`- [ ]`) syntax.

**Goal:** A public Echelon at $0: Vercel (frontend) + Render free (backend) + Neon free (Postgres), safe against strangers draining the free AI quotas, with a friendly waking-up screen.

**Spec:** `docs/superpowers/specs/2026-12-09-echelon-free-hosting-design.md`

## Global Constraints

- **Branch:** `feat/free-hosting` from `main`; PR into `main`. Commits by xK3yx, conventional, no AI trailers.
- **Local development is unchanged:** `docker compose up` still works exactly as before.
- **No secrets in the repo.** Every key is set in a host dashboard. `render.yaml` marks secrets `sync: false`.

---

### Task 1: Real visitor IPs behind the proxy

**Files:** `backend/Dockerfile.production` (uvicorn flags, or the bootstrap's uvicorn call reading `FORWARDED_ALLOW_IPS`), `backend/tests/test_rate_limit_proxy.py`

- [ ] **Test:** two requests to `POST /api/recommendations` with different `X-Forwarded-For` values are counted separately; the 21st from one IP within the hour is 429 and the other IP's first is not.
- [ ] Implement, run, commit `fix: rate limits key on the real visitor IP behind a proxy`.

### Task 2: Daily AI budget

**Files:** `backend/app/budget.py`, migration `0013_ai_budget.py` (table `ai_budget(day date PK, count int)`), `backend/app/config.py` (`daily_ai_request_cap: int = 300`), wire into the recommendation explanation step, chat, course search and learning-path building.

- **Interface:** `async try_spend(db, n=1) -> bool` (atomic upsert-increment for today's UTC date; False when it would exceed the cap).
- [ ] **Tests:**
  - at the cap, `try_spend` returns False
  - a recommendation still returns, with `explanation_source == "template"` for every career
  - chat returns 503 with the exact message from the spec
  - the count resets on a new UTC day (freeze time)
- [ ] Implement, run, commit `feat: daily AI budget to protect free API quotas`.

### Task 3: Neon connection and data retention

**Files:** `backend/app/db.py` (or wherever the engine is built), `backend/app/jobs.py` (or the existing startup), tests

- **URL handling:** `postgresql://…?sslmode=require` becomes `postgresql+asyncpg://…` with `connect_args={"ssl": "require"}`. Reject `-pooler` hosts with a readable startup error that says to use the direct connection string.
- **Retention:** `async purge_old(db, now)` deletes unshared profiles and results older than 180 days and shared ones older than 365, cascading chats. It runs daily from the lifespan; tests disable it.
- [ ] **Tests:**
  - the URL conversion
  - the pooler host error text
  - the purge boundaries (179/181 days, shared 364/366)
- [ ] Implement, run, commit `feat: Neon-ready database URL and data retention`.

### Task 4: Size and memory check

- [ ] Load O*NET into a fresh local Postgres via the bootstrap. Record:
  - `SELECT pg_database_size(current_database())` (must be < 600 MB)
  - peak backend RSS during the load (`docker stats`; must be < 450 MB)
  
  If RSS is over, batch the loader inserts (1,000 rows a batch) and re-measure. Note both numbers in `DEPLOY.md`.
- [ ] Commit any loader change as `perf: batch O*NET loading for small hosts`.

### Task 5: Waking-up screen

**Files:** `frontend/src/components/WakeGate.tsx` (wraps the app in `providers.tsx`), test

- Pings `${API}/health` first. Over 3 s with no answer → the notice (night world, no coral, one gentle pulse that's off under reduced motion). Retry every 3 s; after 90 s, show "Try again". Once healthy, render children. At most once per tab session (`sessionStorage`, wrapped in try/catch).
- [ ] **Tests (fake timers):**
  - a fast health → no notice
  - a slow health → the notice text, then children once healthy
  - 90 s timeout → "Try again"
- [ ] Implement, run, commit `feat: waking-up screen for the free backend`.

### Task 6: Deploy config, guide and smoke test

**Files:** `render.yaml`, `frontend/vercel.json` (remove the `env` block), `DEPLOY.md`, `scripts/smoke_public.py`, `README.md` (a "Try it" line at the top, using a placeholder until the URL exists), landing privacy note (the retention sentence)

- `render.yaml`:
  - `type: web`, `runtime: docker`, `dockerfilePath: backend/Dockerfile.production`, `plan: free`, `healthCheckPath: /api/health`
  - envVars `DATABASE_URL`, `GROQ_API_KEY`, `YOUTUBE_API_KEY`, `TAVILY_API_KEY` (all `sync: false`), `CORS_ORIGINS`, `PUBLIC_BASE_URL`, `DAILY_AI_REQUEST_CAP=300`
- `DEPLOY.md` follows spec point 8, numbered, with exact button names as each site shows them today. Check the current Neon, Render and Vercel docs and don't guess.
- `smoke_public.py` is stdlib only and allows up to 120 s for the first health check.
- [ ] Validate `render.yaml` against Render's Blueprint spec (docs), run the smoke script against local `docker compose` (`http://localhost:3000`, `http://localhost:8000/api`), commit `chore: free hosting config, deploy guide and smoke test`.

### Task 7: Review, PR, then the owner deploys. **Owner STOP**

- [ ] Run the full backend and frontend tests, lint and build. Do one quick self-review of the diff.
- [ ] Open the PR `feat/free-hosting` → `main`. **STOP.** The owner merges it, then follows `DEPLOY.md` (Claude Code can walk them through it live). After it's live, run `smoke_public.py` against the real URLs and put the URL into the README in a small follow-up commit.
