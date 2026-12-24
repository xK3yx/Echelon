# Setting up Echelon on your own computer

You don't need this page to try Echelon: it is online at <https://echelon-sooty.vercel.app>. This is for running your own copy. To put a copy online for free, see [DEPLOY.md](../DEPLOY.md).

## Run it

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

## Settings in .env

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
| `COURSE_CACHE_TTL_DAYS` | Optional | Days to cache course results (default `30`) |
| `GROQ_FALLBACK_MODELS` | Optional | Text models that back each other up when Groq rate-limits one (default `openai/gpt-oss-20b,openai/gpt-oss-120b`; list one model to turn this off) |

Run the doctor (see [Quick start](#quick-start)) to create `.env` from `.env.example`, then fill in the required values. `DATABASE_URL` is set for you by Docker Compose.
