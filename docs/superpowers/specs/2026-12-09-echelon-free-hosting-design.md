# Echelon: free public hosting

Date: 2026-12-09 · Status: approved in conversation by the owner ("as long as it's free … I just want them to be able to use it").

## Why

The owner's friends want to try his projects but can't clone repos or run Docker. Echelon needs a public link that just works, at **$0**, with no card if possible.

## Decisions

| Part | Host | Free-tier facts (checked 2026-12-09) |
|---|---|---|
| Frontend (Next.js) | **Vercel Hobby** | 100 GB transfer/month; non-commercial use only (a portfolio is fine); doesn't sleep |
| Backend (FastAPI, `backend/Dockerfile.production`) | **Render free web service** | 512 MB RAM, 0.1 CPU, 750 instance-hours/month, 5 GB bandwidth/month; **sleeps after 15 min idle, about 1 min to wake**; no card |
| Database | **Neon Free** | 1 GB storage per project, 100 CU-hours/month, scale-to-zero after 5 min; permanent; no card. Render's own free Postgres is not used (it expires after 30 days). |

## What changes in the app

1. **Real visitor IPs.**
   - Uvicorn runs with `--proxy-headers --forwarded-allow-ips="*"` in the production image, so slowapi keys limits on each visitor, not on Render's proxy.
   - A test asserts two different `X-Forwarded-For` values get separate buckets.
2. **A daily AI budget.** Protects the Groq, YouTube and Tavily free quotas from strangers.
   - A global daily cap on LLM-calling requests (new setting `DAILY_AI_REQUEST_CAP`, default 300; counted in Postgres, reset at UTC midnight).
   - Over the cap, recommendations still work with template explanations (the existing fallback), and chat returns a friendly 503: "Echelon's free AI allowance for today is used up. Try again tomorrow."
   - Existing per-IP limits stay.
3. **Waking-up screen.** Before its first API call, the frontend pings `/api/health`. If there's no answer within 3 s, it shows a calm full-screen notice in the night world: "Waking up the server. The free plan sleeps when nobody's using it; this takes up to a minute." It retries every 3 s for 90 s, then offers "Try again". It's shown at most once per visit.
4. **Database over the internet.** `DATABASE_URL` accepts Neon's direct (non-pooled) URL with `sslmode=require`, converted for asyncpg (`ssl=require`). Use the direct endpoint, not the `-pooler` one, because asyncpg's prepared statements break behind PgBouncer.
5. **Data retention.** A daily in-process job deletes profiles and results older than 180 days, unless shared, in which case they're kept 365 days. That keeps Neon under 1 GB. The privacy note on the landing page states this.
6. **Config cleanup.**
   - `frontend/vercel.json` drops the legacy `@secret` env syntax; `NEXT_PUBLIC_API_URL` is set in the Vercel dashboard.
   - A `render.yaml` Blueprint describes the backend service (Docker, free plan, health check `/api/health`, env vars listed with `sync: false` for secrets).
   - `CORS_ORIGINS` and `PUBLIC_BASE_URL` are set to the Vercel URL.
7. **Startup on the small box.** On first start the backend migrates and loads O*NET into Neon (existing bootstrap). Before deploying, measure the loaded database size locally (must be under 600 MB), and check that peak RAM during the load stays under 450 MB, else load in batches.
8. **`DEPLOY.md`.** Owner-facing, plain steps with exact clicks:
   - sign in to Neon, Render and Vercel with GitHub;
   - create the Neon project and copy the direct URL;
   - create the Render service from `render.yaml` and paste secrets;
   - import the repo in Vercel with root `frontend` and set `NEXT_PUBLIC_API_URL`;
   - put the Vercel URL back into Render's `CORS_ORIGINS`/`PUBLIC_BASE_URL`;
   - run the smoke test.
   
   It also covers how to redeploy, where logs are, and what to do when a quota is hit.
9. **Smoke test.** `scripts/smoke_public.py <frontend-url> <api-url>`: health (allowing the wake-up), create a profile, get a recommendation, open a career's routes, fetch the share page.
10. **README.** A "Try it" link at the top, with "first load may take up to a minute (free hosting)".

## Not doing

- Paid plans, custom domains, keep-alive pinging to stop the sleep (that works against the free plan's intent), and multi-region.
- Hosting Itera or Validata. Validata's file-based SQLite would be wiped by Render's free disk, so it needs its own plan later. Loadsmith is already on GitHub Pages.

## Owner's part

Creating the three free accounts (sign in with GitHub) and pasting the keys into the dashboards. Claude can't create accounts or see the keys.
