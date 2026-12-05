# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Two audiences, served equally:

- **Students and fresh graduates** choosing a first direction, with little or no work history to draw on.
- **Career switchers** already working, looking for somewhere they would thrive more.

Both arrive unsure of their direction and want to leave with directions worth exploring that they had not considered.

## Product Purpose

Echelon widens a person's horizon. They describe their skills, interests and personality; Echelon shows careers where they would genuinely thrive, including paths they did not know to look for. Success is the reaction "I never thought of that, but it really fits me", followed by a concrete next step toward it.

## Positioning

A career recommender that shows its evidence. Every suggestion is placed and scored by real occupational data (O*NET), not by an AI's opinion; the AI only explains, and may only state facts the data supplied. Neighbouring products either confirm what the person already knows (skill matching) or hand down unexplained AI verdicts.

## Operating Context

- Used alone, in a reflective moment: deciding what to study, what to apply for, or whether to switch.
- Anonymous: no account. A profile and its results live behind an unguessable link.
- Global audience. O*NET's skills, tasks and interest data hold anywhere; its wages, outlook and training routes are US data and must be labelled as such or left out.
- Also a portfolio project: shown to recruiters and interviewers via LinkedIn, so the reasoning must be explainable by its author.

## Capabilities and Constraints

Must survive the rebuild: resume import, the Vantage career chatbot (text and images), course suggestions to close skill gaps, PDF export, public share links.

Planned (approved direction "D"): full O*NET occupation set (~900), a short O*NET interest questionnaire, skills normalised onto O*NET's own taxonomy, results in three honest tiers (Strong fit, Stretch, Wildcard) with evidence on every card, a fit map of rings (fit tier) and sectors (O*NET career families), and "more like this / not for me" steering.

Stack: FastAPI, PostgreSQL, Next.js, Groq-hosted LLMs. Must set up reliably on a fresh Windows PC.

## Brand Commitments

Name: Echelon. Chatbot name: Vantage. Desired feel stated by the owner: sleek and quietly elegant.

## Evidence on Hand

O*NET database (CC BY 4.0, attribution required). No user testimonials, usage numbers or outcome statistics exist; none may be invented.

## Product Principles

1. Evidence before persuasion: never show a claim the data cannot back.
2. Widen, don't confirm: the obvious match is the start of the results, not the whole of them.
3. Honest about uncertainty: tiers and confidence are shown, never hidden.
4. The person steers: results respond to their reactions.
5. Explainable end to end, by a user and by the author in an interview.
