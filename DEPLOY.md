# Deploying Echelon for free

Three free services, none of which needs a card:

| Part | Service | What the free plan means |
|---|---|---|
| Database | [Neon](https://neon.com) | 1 GB storage and 100 compute-hours a month. It pauses after 5 idle minutes and resumes on the next query. |
| Backend | [Render](https://render.com) | 512 MB memory. It **sleeps after 15 idle minutes** and takes about a minute to wake. 750 hours a month. |
| Website | [Vercel](https://vercel.com) | Hobby plan, for non-commercial use. It does not sleep. |

Measured on a 512 MB container with a fresh database: the backend peaks at about 250 MB (loading O\*NET, serving results and exporting PDFs), and the loaded database is 24 MB.

Do the steps in order. Keys go only into the service dashboards, never into the repository.

Button names below were checked against each service's documentation in December 2026. If a screen differs, look for the nearest matching name.

## 1. Neon (database)

1. Go to <https://console.neon.tech> and sign in with **GitHub**.
2. Click **New Project** (a brand-new account may show this form straight away).
3. **Project name:** `echelon`. **Region:** AWS Asia Pacific (Singapore), the same region as the backend.
4. Under **Services**, keep only **Postgres database**. Expand it and set **Postgres version** to `15`, the version used in development.
5. Click **Create project**.
6. Click **Connect**. In **Connect to your branch**, turn **Connection pooling** off.
7. Copy the connection string. It starts with `postgresql://`, and its host must **not** contain `-pooler`. Keep it private: it contains the password.

## 2. Render (backend)

1. Go to <https://dashboard.render.com> and sign in with **GitHub**.
2. Click **New > Blueprint**.
3. Click **Connect** next to the `Echelon` repository (if it is not listed, give Render access to it when asked).
4. Give the Blueprint a name and choose the `main` branch. Render reads `render.yaml`.
5. Fill in the values it asks for:

   | Key | Value |
   |---|---|
   | `DATABASE_URL` | the Neon string from step 1, pasted as it is |
   | `GROQ_API_KEY` | from <https://console.groq.com/keys> |
   | `YOUTUBE_API_KEY` | optional; without it there are no YouTube course suggestions |
   | `TAVILY_API_KEY` | optional, from <https://tavily.com> |
   | `PUBLIC_BASE_URL` | `https://example.com` for now; you change it in step 4 |

6. Click **Deploy Blueprint**. The first deploy builds the image, creates the tables and loads O\*NET, so allow several minutes.
7. Open the `echelon-api` service and copy its address (like `https://echelon-api.onrender.com`).
8. Check it: open `<that address>/api/health` in a browser. You should see `{"status":"ok",...}`.

## 3. Vercel (website)

1. Go to <https://vercel.com> and sign in with **GitHub**, on the **Hobby** plan.
2. Click **Create New**, then **Project**.
3. Under **Import Git Repository**, click **Import** next to `Echelon`.
4. Next to **Root Directory**, click **Edit** and choose `frontend`.
5. Under **Environment Variables**, add `NEXT_PUBLIC_API_URL` with the Render address **plus `/api`**, for example `https://echelon-api.onrender.com/api`.
6. Click **Deploy**.
7. Copy the project's production domain (like `https://echelon.vercel.app`). Use this one, not the longer address of a single deployment.

## 4. Tell the backend where the website is

1. In Render, open `echelon-api` and click **Environment**.
2. Click **Edit**, set `PUBLIC_BASE_URL` to the Vercel domain from step 3, then choose **Save and deploy**.

Without this the website loads but every request to the backend is blocked.

## 5. Smoke test

From the repository folder on your computer (needs Python, nothing else):

```powershell
python scripts/smoke_public.py https://YOUR-SITE.vercel.app https://YOUR-API.onrender.com/api
```

It waits up to two minutes for a sleeping backend, then makes a profile, gets results, opens a career's routes and checks a share page. Every line should start with `ok`.

Once, also check that visitors cannot get around the rate limits. This uses up your own recommendation allowance for an hour:

```powershell
python scripts/smoke_public.py https://YOUR-SITE.vercel.app https://YOUR-API.onrender.com/api --check-rate-limit
```

Then open the site yourself and go through it once.

## Looking after it

**Redeploying.** Merging into `main` redeploys both Render and Vercel. By hand: in Render, open the service's **Manual Deploy** menu and choose **Deploy latest commit**; in Vercel, open **Deployments**, click the **...** menu on a deployment and choose **Redeploy**. Changing `NEXT_PUBLIC_API_URL` needs a Vercel redeploy, because it is built into the site.

**Logs.** Render: the service's **Logs** page. Vercel: the deployment under **Deployments** (build logs). Neon: the project's **Monitoring** page.

**When a limit is hit.**

| What you see | Why | What to do |
|---|---|---|
| "Echelon's free AI allowance for today is used up" in the chat, plain template explanations in results | the daily cap (`DAILY_AI_REQUEST_CAP`, 300) | nothing; it resets at midnight UTC. Raise it only if your Groq and search quotas allow |
| No course suggestions | the daily cap, or the YouTube or Tavily quota | wait a day |
| "Waking up the server" | the backend was asleep | wait about a minute |
| Render says the service is suspended | the month's 750 hours or bandwidth are used up | wait for the next month |
| Database errors in Render's logs | Neon's storage or compute hours are used up | check usage in the Neon console |
| A merged change does not show up, though Render lists the new commit as Live (`/api/health` still reports the old version) | Render served a cached build | in Render, **Manual Deploy**, then **Clear build cache & deploy** |

Profiles and results are deleted after 180 days (shared ones after 365), which keeps the database small.

Preview deployments that Vercel makes for pull requests cannot reach the backend: only the address in `PUBLIC_BASE_URL` is allowed.

## Another host: Railway

The repository also has a [railway.json](railway.json), for running the backend on Railway instead of Render and Neon.

1. Create a Railway project and add a Postgres plugin (provides `DATABASE_URL` automatically).
2. Point the service at this repo and set `RAILWAY_DOCKERFILE_PATH=backend/Dockerfile.production`.
3. Set the remaining environment variables in the Railway dashboard (`GROQ_API_KEY`, optional `YOUTUBE_API_KEY` / `TAVILY_API_KEY`, plus `PUBLIC_BASE_URL` once you know your Vercel URL).
4. Deploy. Migrations run automatically on startup (`alembic upgrade head`).

Rate limits are keyed on the client IP from `X-Forwarded-For`, trusting only proxies in private address ranges (`FORWARDED_ALLOW_IPS` in `backend/Dockerfile.production`). If your platform's proxy connects from elsewhere, set `FORWARDED_ALLOW_IPS` to its address range. Never set it to `*`, which lets clients reset their own limits with a forged header.

### Website on Vercel, with a Railway backend

1. Import the repository into Vercel and set the root directory to `frontend/`.
2. Add `NEXT_PUBLIC_API_URL` pointing to your Railway backend (e.g. `https://echelon-backend.up.railway.app/api`).
3. Deploy.

After both are live, set `PUBLIC_BASE_URL` on the Railway service to your Vercel URL so CORS allows the production frontend.
