"""Persona evaluation runner (Phase 2, Task 10).

Runs every persona in `personas.yaml` through the real engine, in process, with `llm=None`
(deterministic, free, no HTTP), and writes a Markdown report: per-tier careers with fit and
components, PASS/FAIL for `expect_strong_any`, nonsense hits, and wildcard versus strong
families. It only measures; it never changes `app/engine/config.py`.

Seam: `app.engine.pipeline.run_pipeline` itself. It persists nothing and only reads the
profile row's `skills`, `riasec`, `work_styles` and `education_level`, so a `SimpleNamespace`
stands in for the `Profile` row. Nothing in scoring, tiering or normalisation is re-implemented
here: the numbers are exactly what the API would produce for the same profile with no LLM.
The riasec vector is built with `riasec_from_direct`, as the profile router does. The cost of
going through `run_pipeline` is evidence and template explanations for the few tiered
careers, which is negligible.

Skills: a normal run replays the AI skill matches frozen in `eval/normalised_skills.json`
(made by `python -m eval.freeze_skills`, also reachable as `--freeze`), through
`run_pipeline(previous=...)`, so no LLM is called and runs are repeatable. It stops with a
clear message if the file lacks a persona skill or is for another O*NET release.

Running (needs the O*NET tables loaded, i.e. the app database, not the test database):

    docker compose exec backend python -m eval.run_eval
    docker compose exec backend python -m eval.run_eval --only student-data --out /tmp/smoke.md

`backend/eval/` ships in the image (the Dockerfile does `COPY . .`) and the dev overlay
bind-mounts `./backend`, so no copy step is needed; after editing personas.yaml on the
host the default (non-dev) stack needs `docker compose up -d --build backend`.

Options: `--personas PATH` (default eval/personas.yaml), `--out PATH` (default
eval/reports/echelon-phase2-report.md, which is gitignored), `--only ID ...`.

Where the report goes: the default output is under /app in the container.
- Dev overlay (`docker compose -f docker-compose.yml -f docker-compose.dev.yml exec backend
  python -m eval.run_eval`): ./backend is bind-mounted, so the file appears on the host at
  backend/eval/reports/echelon-phase2-report.md.
- Default stack: copy it out with
  `docker compose cp backend:/app/eval/reports/echelon-phase2-report.md \
  docs/eval/echelon-phase2-report.md`.
The committed copy lives in docs/eval/.

Explanations stay templates (llm=None). Only the skill matching uses the frozen AI answers.
"""

import argparse
import asyncio
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any, TypeVar

import yaml
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.engine import config
from app.engine.families import FAMILIES
from app.engine.interests import riasec_from_direct
from app.engine.pipeline import load_element_lookup, run_pipeline
from app.schemas.engine import ProfileV2
from eval.freeze_skills import (
    DEFAULT_FROZEN,
    Frozen,
    FrozenError,
    check_frozen,
    load_frozen,
    previous_for,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_PERSONAS = BACKEND_DIR / "eval" / "personas.yaml"
HOLDOUT_PERSONAS = BACKEND_DIR / "eval" / "personas_holdout.yaml"
HOLDOUT_FROZEN = BACKEND_DIR / "eval" / "normalised_skills_holdout.json"
MIXED_PERSONAS = BACKEND_DIR / "eval" / "personas_mixed.yaml"
MIXED_FROZEN = BACKEND_DIR / "eval" / "normalised_skills_mixed.json"
DEFAULT_OUT = BACKEND_DIR / "eval" / "reports" / "echelon-phase2-report.md"

_CODE_RE = re.compile(r"^\d{2}-\d{4}\.\d{2}$")
_TIERS = ("strong", "stretch", "wildcard")
_EXPECT_MODES = ("strong", "sparse", "shown")


_Row = TypeVar("_Row", "CareerRow", "ReserveRow")


class PersonaError(ValueError):
    """A persona file problem, worded for the person editing the YAML."""


@dataclass
class Persona:
    id: str
    summary: str
    profile: ProfileV2
    expect_strong_any: list[str]
    nonsense: list[str]
    expect: str = "strong"  # "strong", "sparse" or "shown" (see expect_pass)
    expect_shown_any: list[str] = field(default_factory=list)
    expect_reachable_any: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CareerRow:
    code: str
    title: str
    family: str
    tier: str
    fit: float
    interest: float
    skills: float
    work_style: float


@dataclass(frozen=True)
class ReserveRow:
    """A career that passed a tier's rules but is past a cap: a "more" card or index-only."""

    code: str
    title: str
    family: str
    reserve: str  # "stretch" or "wildcard"


@dataclass(frozen=True)
class SkillRow:
    raw: str
    matched: bool
    element_names: list[str]
    tech_examples: list[str]


@dataclass(frozen=True)
class WildcardCheck:
    basis: str  # "strong"; "stretch" when no Strong; "none" when neither (never cross-family)
    strong_families: list[str]  # the families of the basis tier
    wildcard_families: list[str]
    cross_family: bool


@dataclass
class Evaluation:
    persona: Persona
    skills: list[SkillRow]
    careers: list[CareerRow]
    passed: bool
    hits: list[CareerRow]
    wildcard: WildcardCheck
    hints: list[str] = field(default_factory=list)  # the profile's sparse-profile hints
    # Reserve careers (cards and index) that match the persona's nonsense list. Reported only;
    # no verdict reads it.
    reserve_hits: list[ReserveRow] = field(default_factory=list)
    # None when the persona names no expect_reachable_any.
    reachable: bool | None = None


@dataclass(frozen=True)
class Summary:
    total: int
    passes: int
    nonsense_hits: int
    cross_family: int
    reserve_nonsense: int = 0


@dataclass(frozen=True)
class Verdict:
    name: str
    met: bool
    detail: str


@dataclass(frozen=True)
class Verdicts:
    items: list[Verdict]

    @property
    def met(self) -> bool:
        return all(v.met for v in self.items)

    @property
    def line(self) -> str:
        parts = ", ".join(f"{v.detail} {'MET' if v.met else 'NOT MET'}" for v in self.items)
        return (
            "Targets: all expectations met, nonsense 0, cross-family wildcard >= 10/12 -> "
            f"{parts}; overall {'MET' if self.met else 'NOT MET'}"
        )


@dataclass
class ReportMeta:
    date: str
    release: str
    git_sha: str
    config: dict[str, Any] = field(default_factory=dict)
    skills_provenance: str = (
        "Skills normalised without the AI matcher (llm=None), so unmatched skills do not count."
    )


# ---------------------------------------------------------------- loading


def _is_code(value: str) -> bool:
    return bool(_CODE_RE.match(value))


def _persona(raw: Any, index: int, known_codes: set[str] | None) -> Persona:
    if not isinstance(raw, dict):
        raise PersonaError(f"persona #{index + 1}: expected a mapping")
    pid = str(raw.get("id") or f"#{index + 1}")
    mode = str(raw.get("expect", "strong"))
    if mode not in _EXPECT_MODES:
        raise PersonaError(
            f"persona {pid}: expect {mode!r} is not one of {', '.join(_EXPECT_MODES)}"
        )
    required = ["id", "summary", "profile", "nonsense"]
    if mode == "strong":
        required.append("expect_strong_any")
    if mode == "shown":
        required.append("expect_shown_any")
    for key in required:
        if key not in raw:
            raise PersonaError(f"persona {pid}: missing key '{key}'")
    try:
        profile = ProfileV2.model_validate(raw["profile"])
    except ValidationError as exc:
        raise PersonaError(f"persona {pid}: invalid profile: {exc}") from exc

    expect = [str(c) for c in raw.get("expect_strong_any") or []]
    nonsense = [str(c) for c in raw["nonsense"] or []]
    shown = [str(c) for c in raw.get("expect_shown_any") or []]
    reachable = [str(c) for c in raw.get("expect_reachable_any") or []]
    if mode == "strong" and not expect:
        raise PersonaError(f"persona {pid}: expect_strong_any is empty")
    if mode == "shown" and not shown:
        raise PersonaError(f"persona {pid}: expect_shown_any is empty")
    for key, codes in (
        ("expect_strong_any", expect),
        ("expect_shown_any", shown),
        ("expect_reachable_any", reachable),
    ):
        for code in codes:
            if not _is_code(code):
                raise PersonaError(f"persona {pid}: {key} {code!r} is not an O*NET code")
    for item in nonsense:
        if not _is_code(item) and item not in FAMILIES:
            raise PersonaError(
                f"persona {pid}: nonsense {item!r} is neither an O*NET code nor a family "
                f"(families: {', '.join(FAMILIES)})"
            )
    if known_codes is not None:
        for code in [*expect, *shown, *reachable, *(n for n in nonsense if _is_code(n))]:
            if code not in known_codes:
                raise PersonaError(f"persona {pid}: unknown O*NET code {code}")
    return Persona(
        pid, str(raw["summary"]).strip(), profile, expect, nonsense, mode, shown, reachable
    )


def load_personas(path: Path | str, known_codes: set[str] | None = None) -> list[Persona]:
    """Parse and validate the persona file; `known_codes` (if given) checks every code exists."""
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise PersonaError(f"{path}: not valid YAML: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("personas"), list):
        raise PersonaError(f"{path}: expected a top-level 'personas' list")
    personas = [_persona(raw, i, known_codes) for i, raw in enumerate(data["personas"])]
    seen: set[str] = set()
    for p in personas:
        if p.id in seen:
            raise PersonaError(f"duplicate persona id {p.id}")
        seen.add(p.id)
    return personas


# ---------------------------------------------------------------- judging (pure)


def sparse_conditions(
    persona: Persona, careers: list[CareerRow], hints: list[str]
) -> list[tuple[str, bool]]:
    """The three things a sparse persona needs, each with whether it held."""
    return [
        ("no nonsense", not nonsense_hits(persona, careers)),
        ("a Stretch or Wildcard career", any(c.tier in ("stretch", "wildcard") for c in careers)),
        ("a profile hint", bool(hints)),
    ]


def expect_pass(persona: Persona, careers: list[CareerRow], hints: Sequence[str] = ()) -> bool:
    """The persona's rule. `strong`: one of `expect_strong_any` is in the Strong tier.
    `sparse`: no nonsense, a Stretch or Wildcard career, and at least one profile hint."""
    if persona.expect == "sparse":
        return all(ok for _, ok in sparse_conditions(persona, careers, list(hints)))
    if persona.expect == "shown":
        wanted, tiers = set(persona.expect_shown_any), ("strong", "stretch")
    else:
        wanted, tiers = set(persona.expect_strong_any), ("strong",)
    return any(c.tier in tiers and c.code in wanted for c in careers)


def nonsense_hits(persona: Persona, careers: Sequence[_Row]) -> list[_Row]:
    """Careers in any tier that match a nonsense code or sit in a nonsense family."""
    bad = set(persona.nonsense)
    return [c for c in careers if c.code in bad or c.family in bad]


def _families(careers: list[CareerRow], tier: str) -> list[str]:
    return [f for f in FAMILIES if any(c.tier == tier and c.family == f for c in careers)]


def wildcard_check(careers: list[CareerRow]) -> WildcardCheck:
    """Is there a wildcard outside the Strong families (Stretch families if Strong is empty)?"""
    basis = next((t for t in ("strong", "stretch") if any(c.tier == t for c in careers)), "none")
    base = _families(careers, basis)
    wild = _families(careers, "wildcard")
    # With nothing to compare against, a wildcard is not "from another family".
    return WildcardCheck(basis, base, wild, bool(base) and any(f not in base for f in wild))


def evaluate(
    persona: Persona,
    skills: list[SkillRow],
    careers: list[CareerRow],
    hints: list[str] | None = None,
    reserve: list[ReserveRow] | None = None,
) -> Evaluation:
    hints = list(hints or [])
    reachable = None
    if persona.expect_reachable_any:
        wanted = set(persona.expect_reachable_any)
        reachable = any(c.code in wanted for c in [*careers, *(reserve or [])])
    return Evaluation(
        persona,
        skills,
        careers,
        expect_pass(persona, careers, hints),
        nonsense_hits(persona, careers),
        wildcard_check(careers),
        hints,
        nonsense_hits(persona, list(reserve or [])),
        reachable,
    )


def summarise(evals: list[Evaluation]) -> Summary:
    return Summary(
        total=len(evals),
        passes=sum(e.passed for e in evals),
        nonsense_hits=sum(len(e.hits) for e in evals),
        cross_family=sum(e.wildcard.cross_family for e in evals),
        reserve_nonsense=sum(len(e.reserve_hits) for e in evals),
    )


def verdicts(s: Summary) -> Verdicts:
    """The Task 10 targets, scaled to the number of personas run for the cross-family one."""
    need_cross = 10 * s.total / 12
    return Verdicts(
        [
            Verdict("expectation", s.passes == s.total, f"expectations met {s.passes}/{s.total}"),
            Verdict("nonsense", s.nonsense_hits == 0, f"nonsense {s.nonsense_hits}"),
            Verdict(
                "cross_family",
                s.cross_family >= need_cross,
                f"cross-family {s.cross_family}/{s.total}",
            ),
        ]
    )


# ---------------------------------------------------------------- report


def _counts(careers: list[CareerRow]) -> str:
    return " / ".join(str(sum(c.tier == t for c in careers)) for t in _TIERS)


def _career_table(careers: list[CareerRow], tier: str) -> list[str]:
    rows = sorted((c for c in careers if c.tier == tier), key=lambda c: (-c.fit, c.code))
    if not rows:
        return ["_none_", ""]
    out = [
        "| Code | Title | Family | Fit | Interest | Skills | Work style |",
        "|---|---|---|---|---|---|---|",
    ]
    out += [
        f"| {c.code} | {c.title} | {c.family} | {c.fit:.2f} | {c.interest:.2f} | "
        f"{c.skills:.2f} | {c.work_style:.2f} |"
        for c in rows
    ]
    return [*out, ""]


def _skill_lines(skills: list[SkillRow]) -> list[str]:
    if not skills:
        return ["_No skills given._", ""]
    out = []
    for s in skills:
        if s.matched:
            names = ", ".join(s.element_names) or "none"
            extra = f"; tech: {', '.join(s.tech_examples)}" if s.tech_examples else ""
            out.append(f"- {s.raw} -> {names}{extra}")
        else:
            out.append(f"- {s.raw} -> **unmatched**")
    return [*out, ""]


def _rule_line(e: Evaluation) -> str:
    verdict = f"**{'PASS' if e.passed else 'FAIL'}**"
    if e.persona.expect == "sparse":
        held = ", ".join(
            f"{name} {'MET' if ok else 'NOT MET'}"
            for name, ok in sparse_conditions(e.persona, e.careers, e.hints)
        )
        return f"Sparse rule: {held} -> {verdict}"
    if e.persona.expect == "shown":
        line = f"Expect shown (any of): {', '.join(e.persona.expect_shown_any)} -> {verdict}"
        if e.reachable is not None:
            line += (
                f". Reachable (any of): {', '.join(e.persona.expect_reachable_any)} -> "
                f"**{'PASS' if e.reachable else 'FAIL'}**"
            )
        return line
    return f"Expect Strong (any of): {', '.join(e.persona.expect_strong_any)} -> {verdict}"


def render_report(evals: list[Evaluation], meta: ReportMeta) -> str:
    s = summarise(evals)
    lines = [
        "# Echelon Phase 2 persona evaluation",
        "",
        f"- Date: {meta.date}",
        f"- O*NET release: {meta.release}",
        f"- Git: {meta.git_sha}",
        f"- {meta.skills_provenance}",
        "- Config (`app/engine/config.py`):",
        *[f"  - `{k}` = `{v}`" for k, v in meta.config.items()],
        "",
        "## Summary",
        "",
        "| Persona | Expect Strong | Nonsense hits | Unmatched skills | "
        "Strong / Stretch / Wildcard | Cross-family wildcard | Nonsense in reserves |",
        "|---|---|---|---|---|---|---|",
    ]
    for e in evals:
        w = e.wildcard
        cross = "yes" if w.cross_family else "no"
        if w.basis == "stretch":
            cross += " (vs Stretch, no Strong)"
        elif w.basis == "none":
            cross += " (no Strong or Stretch)"
        lines.append(
            f"| {e.persona.id} | {'PASS' if e.passed else 'FAIL'} | {len(e.hits)} | "
            f"{sum(not k.matched for k in e.skills)} | {_counts(e.careers)} | {cross} | "
            f"{len(e.reserve_hits)} |"
        )
    lines += [
        "",
        f"**Expect Strong passes {s.passes}/{s.total}. Nonsense hits: {s.nonsense_hits}. "
        f"Personas with a cross-family wildcard: {s.cross_family}/{s.total}.**",
        "",
        f"Nonsense in reserves: {s.reserve_nonsense}. These are careers past a tier's cap, kept "
        "reachable by Show more and search; they are reported, not judged.",
        "",
        verdicts(s).line,
        "",
        "Note: when the Strong tier is non-empty, `assign_tiers` already excludes wildcards from "
        "Strong families, so the cross-family metric is then a presence check for a wildcard. "
        'The empty-basis case (no Strong and no Stretch) counts as "no"; please confirm that '
        "choice.",
        "",
    ]

    for e in evals:
        p, w = e.persona, e.wildcard
        lines += [
            f"## {p.id}",
            "",
            p.summary,
            "",
            f"Rule: {p.expect}. Hints: {', '.join(e.hints) or 'none'}.",
            "",
            _rule_line(e),
            "",
            "### Normalised skills",
            "",
            *_skill_lines(e.skills),
        ]
        for tier in _TIERS:
            lines += [f"### {tier.capitalize()}", "", *_career_table(e.careers, tier)]
        lines.append("### Nonsense hits")
        lines.append("")
        if e.hits:
            lines += [f"- {c.code} {c.title} ({c.family}, {c.tier})" for c in e.hits]
        else:
            lines.append("_none_")
        lines += ["", "### Nonsense in reserves", ""]
        if e.reserve_hits:
            lines += [
                f"- {c.code} {c.title} ({c.family}, more in {c.reserve})" for c in e.reserve_hits
            ]
        else:
            lines.append("_none_")
        label = "Strong" if w.basis == "strong" else "Stretch"
        lines += [
            "",
            f"Wildcard families: {', '.join(w.wildcard_families) or 'none'}. "
            f"{label} families{' (no Strong)' if w.basis != 'strong' else ''}: "
            f"{', '.join(w.strong_families) or 'none'}. "
            f"Cross-family wildcard: {'yes' if w.cross_family else 'no'}.",
            "",
        ]

    lines += [
        "## Config changes",
        "",
        "_None yet. Record each change to `config.py` and its effect here (Task 10, step 4)._",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- running


async def run_persona(
    persona: Persona,
    db: AsyncSession,
    element_lookup: dict[str, tuple[str, str]] | None = None,
    frozen: Frozen | None = None,
) -> Evaluation:
    """Run one persona through `run_pipeline` (llm=None) and judge the result.

    With `frozen`, the stored AI skill matches are replayed via `previous` instead of
    normalising live."""
    lookup = element_lookup if element_lookup is not None else await load_element_lookup(db)
    p = persona.profile
    row = SimpleNamespace(  # the fields run_pipeline reads from a Profile row
        skills=list(p.skills),
        riasec=riasec_from_direct(p.riasec_direct or {}),
        work_styles=dict(p.work_styles),
        education_level=p.education_level,
    )
    previous = previous_for(persona, frozen) if frozen is not None else None
    results = await run_pipeline(row, db, None, [], previous=previous)  # type: ignore[arg-type]
    skills = [
        SkillRow(
            n.raw,
            n.matched,
            [lookup[i][0] if i in lookup else i for i in n.element_ids],
            list(n.tech_examples),
        )
        for n in results.normalised_skills
    ]
    careers = [
        CareerRow(
            c.code,
            c.title,
            c.family,
            c.tier,
            c.fit,
            c.components.interest,
            c.components.skills,
            c.components.work_style,
        )
        for c in results.careers
        if c.tier is not None and not c.dismissed
    ]
    # Cards and the index together: every career a cap cut but that stays reachable.
    reserve = [
        ReserveRow(c.code, c.title, c.family, c.reserve)
        for c in results.careers
        if c.reserve and not c.dismissed
    ] + [ReserveRow(e.code, e.title, e.family, e.reserve) for e in results.reserve_index]
    return evaluate(persona, skills, careers, list(results.profile_hints), reserve)


def _git_sha() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            cwd=BACKEND_DIR,
            timeout=5,
        )
        return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else "unavailable"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def _config_values() -> dict[str, Any]:
    return {
        name: getattr(config, name)
        for name in (
            "WEIGHTS",
            "STRONG",
            "STRETCH",
            "WILDCARD",
            "SKILLS_LED",
            "CAPS",
        )
    }


async def run_all(
    personas_path: Path, only: list[str] | None, frozen_path: Path = DEFAULT_FROZEN
) -> tuple[list[Evaluation], ReportMeta]:
    from sqlalchemy import select

    from app.database import AsyncSessionLocal, engine
    from app.engine.pipeline import NoOnetData, load_occupations
    from app.models.onet import OnetMeta

    # Fail fast, before any database query, on a missing or stale frozen file.
    frozen = load_frozen(frozen_path)
    check_frozen(frozen, None, load_personas(personas_path))
    try:
        async with AsyncSessionLocal() as db:
            occupations = await load_occupations(db)
            if not occupations:
                raise NoOnetData
            known = {o.code for o in occupations}
            personas = load_personas(personas_path, known_codes=known)
            if only:
                missing = set(only) - {p.id for p in personas}
                if missing:
                    raise PersonaError(
                        f"--only: unknown persona id(s): {', '.join(sorted(missing))}"
                    )
                personas = [p for p in personas if p.id in set(only)]
            lookup = await load_element_lookup(db)
            release = await db.scalar(
                select(OnetMeta.release).order_by(OnetMeta.loaded_at.desc()).limit(1)
            )
            check_frozen(frozen, str(release or "unknown"), personas)
            evals = [await run_persona(p, db, lookup, frozen) for p in personas]
    finally:
        await engine.dispose()
    meta = ReportMeta(
        date=date.today().isoformat(),
        release=str(release or "unknown"),
        git_sha=_git_sha(),
        config=_config_values(),
        skills_provenance=(
            f"Skills normalised once with the AI matcher ({frozen.model}, frozen "
            f"{frozen.frozen_at}, release {frozen.release}) from eval/{frozen_path.name}"
        ),
    )
    return evals, meta


def default_frozen(personas_path: Path) -> Path:
    """The frozen skills file that goes with a persona file."""
    frozen = {HOLDOUT_PERSONAS.name: HOLDOUT_FROZEN, MIXED_PERSONAS.name: MIXED_FROZEN}
    return frozen.get(Path(personas_path).name, DEFAULT_FROZEN)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m eval.run_eval", description=__doc__.split("\n")[0])
    ap.add_argument("--personas", type=Path, default=DEFAULT_PERSONAS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument(
        "--frozen",
        type=Path,
        default=None,
        help="frozen skills JSON (default: the held-out file for the held-out personas, "
        "else eval/normalised_skills.json)",
    )
    ap.add_argument(
        "--freeze", action="store_true", help="(re)freeze the AI skill matches, then exit"
    )
    ap.add_argument("--only", nargs="+", metavar="ID", help="run just these persona ids")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.frozen is None:
        args.frozen = default_frozen(args.personas)
    if args.freeze:
        from eval.freeze_skills import main as freeze_main

        return freeze_main(["--personas", str(args.personas), "--out", str(args.frozen)])
    try:
        if args.only:  # fail fast, before touching the database
            ids = {p.id for p in load_personas(args.personas)}
            missing = set(args.only) - ids
            if missing:
                raise PersonaError(f"--only: unknown persona id(s): {', '.join(sorted(missing))}")
        evals, meta = asyncio.run(run_all(args.personas, args.only, args.frozen))
    except (PersonaError, FrozenError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # NoOnetData and connection errors alike
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_report(evals, meta), encoding="utf-8")
    s = summarise(evals)
    print(
        f"{s.passes}/{s.total} pass, {s.nonsense_hits} nonsense hits, "
        f"{s.cross_family}/{s.total} cross-family wildcards, "
        f"{s.reserve_nonsense} nonsense in reserves -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
