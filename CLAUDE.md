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

- Executing a plan in `docs/superpowers/plans/`: `superpowers:subagent-driven-development`.
- Any feature or bug fix: `superpowers:test-driven-development` (failing test first).
- Any unexpected failure or bug: `superpowers:systematic-debugging` before changing code.
- Before saying work is done, committing or opening a PR: `superpowers:verification-before-completion`.
- Any frontend or visual work: `impeccable` (read `PRODUCT.md`; follow its new-work and finish-review flow). For Next.js/React performance: `vercel:react-best-practices`.
- New features or design changes not yet in a spec: `superpowers:brainstorming` first.

The design and plans live in `docs/superpowers/specs/` and `docs/superpowers/plans/`; read the relevant one before starting.

## Public-facing docs

The README, repo description, and other public docs describe the project as a refined version of a Diploma in Information Technology final-year project. Keep the academic origin generic — do not name the institution, city, or country.
