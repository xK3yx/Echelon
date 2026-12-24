<div align="center">

# Echelon

**See where you could thrive, and why.**

[![CI](https://github.com/xK3yx/Echelon/actions/workflows/ci.yml/badge.svg)](https://github.com/xK3yx/Echelon/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-0e1f3a)](LICENSE)
![Next.js 16](https://img.shields.io/badge/Next.js-16-0e1f3a?logo=nextdotjs&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.11-0e1f3a?logo=fastapi&logoColor=white)
![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-0e1f3a?logo=postgresql&logoColor=white)

### [Try it live](https://echelon-sooty.vercel.app)

Free, and no account needed.<br>The first visit can take about a minute, while the free server wakes up.

<img src="docs/demo.gif" width="860" alt="A visit to Echelon. Someone imports a resume, rates what kinds of work appeal to them, and gets seven careers drawn as stars around them. They open the closest one to see why it fits, the courses for each gap and the usual ways into the job, then ask the Vantage chatbot what to do first.">

<sub>A real session on the live site, with a made-up resume and the waits shortened.</sub>

</div>

Tell Echelon your skills, what kind of work appeals to you and how you like to work. It compares you with 910 occupations from [O\*NET](https://www.onetcenter.org/), the US government's occupation database, and shows the ones that fit, including some you may not have thought of.

**The AI doesn't pick your careers.** Ordinary code scores them, using public data. The AI reads your resume, matches skills it doesn't know, writes the short explanations and answers your questions.

## What it does

**It draws your results as a night sky.** You are at the centre. Closer, brighter stars fit you better, and the three rings are *Strong fit*, *Stretch* and *Wildcard*. The same results are there as a plain list.

<img src="docs/screenshots/results-chart.png" alt="Seven careers as stars on a round chart with you at the centre. A panel on the right shows why the closest one fits: the skills that transfer, the matching interests and the gap.">

<table>
<tr>
<td width="50%" valign="top">

**It shows the evidence.** Each career lists which of your skills carry over, what is missing, and courses for each gap. You can also see the usual degrees, apprenticeships and training for it, and search links for job sites.

<img src="docs/screenshots/career.png" alt="A career's own page, listing which of the person's skills transfer and the O*NET knowledge each one covers.">

</td>
<td width="50%" valign="top">

**You can take it with you.** Export the whole result as a PDF, or share it with a hard-to-guess link. Your name and email are never part of it.

<img src="docs/screenshots/pdf.png" alt="The first page of the PDF report: the star chart printed on white paper.">

</td>
</tr>
</table>

- **Import a resume** (PDF, Word or text) instead of typing your skills.
- **Steer the results** with *More like this* and *Not for me*.
- **Ask Vantage**, the chatbot, why a career is there or what to do first.
- **Use it on a phone:**

<p align="center">
  <img src="docs/screenshots/phone-home.png" width="31%" alt="The start page on a phone.">
  <img src="docs/screenshots/phone-results.png" width="31%" alt="The star chart on a phone.">
  <img src="docs/screenshots/phone-career.png" width="31%" alt="A career's page on a phone.">
</p>

## How it works

```mermaid
flowchart TD
    A[Your skills, interests and work style] --> B[Match your skills to O*NET's own list]
    B --> C[Score all 910 occupations in code]
    C --> D[Strong fit, Stretch and Wildcard]
    D --> E[Collect the evidence for each career]
    E --> F[AI words it, code checks it against the evidence]
    F <--> G[You steer: more like this, or not for me]
```

If that check finds something the evidence doesn't back up, the AI gets one more try, and then a plain template is used instead. When one AI model reaches its limit, Echelon moves to a second one.

| Part | Built with |
|---|---|
| Website | Next.js 16, React 19, TypeScript, Tailwind CSS, TanStack Query |
| API | Python 3.11, FastAPI, SQLAlchemy, Alembic, WeasyPrint for the PDF |
| Database | PostgreSQL 15 |
| AI | Groq |
| Courses | YouTube and Tavily search |
| Running | Docker Compose at home; Vercel, Render and Neon online |

[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) has the details: every feature, the architecture, the data sources, the API and the limits.

## Run your own copy

You need [Docker Desktop](https://www.docker.com/products/docker-desktop), open and running, and a free [Groq API key](https://console.groq.com/keys). In PowerShell:

```powershell
git clone https://github.com/xK3yx/Echelon.git
cd Echelon
copy .env.example .env
```

Open `.env`, paste your key after `GROQ_API_KEY=`, save it, then run:

```powershell
docker compose up --build -d
```

Open <http://localhost:3000>. The first start takes a few minutes. On macOS or Linux, use `cp` instead of `copy`.

- **Something not working?** [docs/SETUP.md](docs/SETUP.md) has a checker script, a list of common problems, the optional course keys and the developer commands.
- **Want it online?** [DEPLOY.md](DEPLOY.md) puts a copy on the web for free.

## Good to know

- **It is a starting point, not career advice.** Fit scores are estimates, and no career counsellor has checked them.
- **The data is from the US.** Job titles, degrees and training differ by country. There is no salary or demand data.
- **Your data.** Profiles are anonymous and deleted after 180 days, or 365 if you share your results. Anyone with the link to your results can open them, so don't put anything private in your profile. Your resume's text, skills and chat messages go to Groq for the AI steps.

## About

Echelon began as my final-year project for a Diploma in Information Technology. This version has been rebuilt and expanded well beyond it.

Released under the [MIT License](LICENSE). Includes information from O\*NET (onetcenter.org) by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license.
