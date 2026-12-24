# Repository conventions

Notes for any Claude Code session (or other contributor) working in this repo.

## Authorship

- All commits are authored by **xK3yx**.
- **Do not** add `Co-Authored-By:` trailers, AI attribution lines, or generated-with footers to commit messages.
- Local git config:
  - `user.name = xK3yx`
  - `user.email = 58119332+xK3yx@users.noreply.github.com`

## Commit messages

Plain conventional commits — `feat:`, `fix:`, `docs:`, `chore:`, `refactor:`, `test:`, `style:`. Short subject, optional body explaining the *why*. No footers other than `BREAKING CHANGE:` when applicable.

## Skills to use

When these skills are installed, use them without being asked:

- Executing a plan in `docs/superpowers/plans/`: `anthropic-skills:lean-plan-execution` with `superpowers:executing-plans` (do the tasks yourself in the session; no implementer subagents).
- Any feature or bug fix: `superpowers:test-driven-development` (failing test first).
- Any unexpected failure or bug: `superpowers:systematic-debugging` before changing code.
- Before saying work is done, committing or opening a PR: `superpowers:verification-before-completion`.
- Any frontend or visual work: `impeccable` (read `PRODUCT.md`; follow its new-work and finish-review flow). For Next.js/React performance: `vercel:react-best-practices`.
- New features or design changes not yet in a spec: `superpowers:brainstorming` first.

The design and plans live in `docs/superpowers/specs/` and `docs/superpowers/plans/`; read the relevant one before starting.

## Public-facing docs

The README, repo description, and other public docs describe the project as a refined version of a Diploma in Information Technology final-year project. Keep the academic origin generic — do not name the institution, city, or country.

## Working lean

Lessons from the v2.3 rebuild and the v2.3.1 to v2.3.4 fixes:

- **No implementer subagents.** Do plan tasks yourself in the main session, one at a time. A subagent only for the final whole-branch review, on Sonnet.
- **One phase per session.** Start a fresh session for each phase and after each merged PR.
- **Start from merged ground.** The spec and plan must be on the branch you build from.
- **Check spec facts against the data** (O*NET ids, job zones, thresholds) before relying on them, and report any that are wrong.
- **Gates test outcomes.** If a gate fails, one fix or tuning round at most, then stop with a before/after table. Never widen a pass rule without the owner's approval.
- **One realistic end-to-end run before every PR:** import `backend/eval/fixtures/resume-aria-rahman.txt` through the real pipeline (real model when a key is in `.env`), with both her own interests and all-neutral interests, and report what a user would see.
- **AI steps are repeatable and sane:** temperature 0 for extraction and matching, enough token budget for reasoning models, and sanity checks on outputs.
- **After merging,** confirm `/api/health` reports the new version. If Render shows the commit as Live but the version is old, clear the build cache and redeploy (DEPLOY.md).
