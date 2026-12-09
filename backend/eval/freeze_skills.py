"""Freeze the AI skill matches the persona evaluation uses (Phase 2, Task 10b).

The app normalises a person's free-text skills once, with the AI matcher as the last
resort. To tune against what the real app sees, without paying for or varying the model on
every run, this module normalises every distinct persona skill ONCE with the real matcher
(`llm_or_none()`, with the curated aliases in place) and saves the answers to
`eval/normalised_skills.json`. `python -m eval.run_eval` then replays that file through
`run_pipeline(previous=...)`, so evaluation runs are free and repeatable.

    docker compose -f docker-compose.yml -f docker-compose.dev.yml exec backend \\
        python -m eval.freeze_skills

Re-run it when personas.yaml gains a skill, or the O*NET release or the matcher changes. It
fails loudly, and writes nothing, if no LLM key is configured or if any model call fails.

Groq's free tier allows 8000 tokens a minute and answers 429. `normalise._ask_llm` swallows
every error (after one retry of its own) and marks the skill degraded, which must never be
frozen. So each skill goes through a `RecordingLlm` that records failures (including a
reply that is not the expected JSON), with the matcher's own retry turned off; on a 429 the
same skill is retried after a pause, and on anything else the freeze fails.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from app.engine.llm import LlmClient
from app.engine.normalise import normalise_skills
from app.llm.client import GroqError
from app.schemas.engine import NormalisedSkillRead, ResultsV2

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_PERSONAS = BACKEND_DIR / "eval" / "personas.yaml"
DEFAULT_FROZEN = BACKEND_DIR / "eval" / "normalised_skills.json"
RETRY_PAUSE_S = 20.0
RETRIES = 4
BAD_REPLY_PAUSE_S = 2.0


class FrozenError(ValueError):
    """The frozen skills file is missing, stale or incomplete."""


class FreezeError(RuntimeError):
    """A skill could not be normalised; nothing is written."""


@dataclass(frozen=True)
class Frozen:
    release: str
    frozen_at: str
    model: str
    skills: dict[str, dict]


# ---------------------------------------------------------------- freezing


class UnusableReply(ValueError):
    """The model answered, but not with {"skills": {"<n>": [...]}}."""


class RecordingLlm:
    """Wraps an LlmClient and records every failure `_ask_llm` would swallow."""

    def __init__(self, inner: LlmClient) -> None:
        self.inner = inner
        self.errors: list[Exception] = []

    async def complete(self, messages, *, max_tokens, temperature, json_mode=False) -> str:
        try:
            text = await self.inner.complete(
                messages, max_tokens=max_tokens, temperature=temperature, json_mode=json_mode
            )
        except Exception as exc:
            self.errors.append(exc)
            raise
        try:
            skills = json.loads(text)["skills"]
            if not isinstance(skills, dict):
                raise ValueError("skills is not an object")
            if not all(isinstance(ids, list) for ids in skills.values()):
                raise ValueError("a skill's ids are not a list")
        except Exception as exc:
            self.errors.append(UnusableReply(f"unusable reply {text[:80]!r}: {exc}"))
        return text


def collect_skills(personas) -> list[str]:
    """Every distinct skill string across the personas, sorted."""
    return sorted({s for p in personas for s in p.profile.skills})


async def freeze(
    skills: list[str],
    db,
    llm: LlmClient,
    *,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    pause: float = RETRY_PAUSE_S,
    retries: int = RETRIES,
    bad_reply_pause: float = BAD_REPLY_PAUSE_S,
    log: Callable[[str], None] = lambda _msg: None,
) -> dict[str, dict]:
    """Normalise each skill with the real matcher; fail rather than freeze an LLM error."""
    out: dict[str, dict] = {}
    for raw in skills:
        bad_retried = False
        for attempt in range(retries + 1):
            rec = RecordingLlm(llm)
            [norm] = await normalise_skills([raw], db, rec, retries=0)
            if not rec.errors:
                break
            err = rec.errors[-1]
            limited = isinstance(err, GroqError) and err.status_code == 429
            unusable = isinstance(err, UnusableReply)
            if unusable and not bad_retried:
                bad_retried = True  # an empty or malformed reply gets one more try
                log(f"unusable reply for {raw!r}; retrying once")
                await sleep(bad_reply_pause)
                continue
            if not limited or attempt == retries:
                raise FreezeError(f"skill {raw!r}: LLM call failed ({type(err).__name__}: {err})")
            log(f"rate limited on {raw!r}; retry {attempt + 1}/{retries} in {pause:.0f}s")
            await sleep(pause)
        if norm.degraded:  # a failure the recorder did not see; never freeze it
            raise FreezeError(f"skill {raw!r}: the AI matcher could not be asked")
        # A frozen skill is never degraded (that raises above), so the flag is left out and
        # the file keeps its format.
        out[raw] = {k: v for k, v in asdict(norm).items() if k not in ("degraded", "unsure")}
    return out


# ---------------------------------------------------------------- the file


def write_frozen(path: Path, *, release: str, model: str, frozen_at: str, skills: dict) -> Path:
    data = {"release": release, "frozen_at": frozen_at, "model": model, "skills": skills}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path


def load_frozen(path: Path | str) -> Frozen:
    p = Path(path)
    if not p.exists():
        raise FrozenError(f"{p} not found; run `python -m eval.freeze_skills` first (--freeze)")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return Frozen(
            str(data["release"]), str(data["frozen_at"]), str(data["model"]), dict(data["skills"])
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise FrozenError(
            f"{p} is not a valid frozen skills file ({exc}); re-run --freeze"
        ) from exc


def check_frozen(frozen: Frozen, release: str | None, personas) -> None:
    """Fail clearly when the file lacks a persona skill or is for another release.

    `release=None` checks the skills only (before the database is reachable)."""
    if release is not None and frozen.release != release:
        raise FrozenError(
            f"frozen skills are for O*NET release {frozen.release} but the database has "
            f"{release}; re-run with --freeze (python -m eval.freeze_skills)"
        )
    missing = [s for s in collect_skills(personas) if s not in frozen.skills]
    if missing:
        raise FrozenError(
            f"frozen skills lack: {', '.join(missing)}; re-run with --freeze "
            "(python -m eval.freeze_skills)"
        )


def previous_for(persona, frozen: Frozen) -> ResultsV2:
    """A minimal ResultsV2 carrying only the persona's frozen normalisation."""
    return ResultsV2(
        release=frozen.release,
        careers=[],
        constellations=[],
        unmatched_skills=[],
        normalised_skills=[
            NormalisedSkillRead(**frozen.skills[raw]) for raw in persona.profile.skills
        ],
    )


# ---------------------------------------------------------------- CLI


async def _run(personas_path: Path, out: Path, pause: float) -> int:
    from sqlalchemy import select

    from app.config import settings
    from app.database import AsyncSessionLocal, engine
    from app.engine.llm import llm_or_none
    from app.models.onet import OnetMeta
    from eval.run_eval import load_personas

    llm = llm_or_none()
    if llm is None:
        print(
            f"error: no usable LLM key ({settings.groq_key_problem()}); not freezing",
            file=sys.stderr,
        )
        return 2
    personas = load_personas(personas_path)
    skills = collect_skills(personas)
    try:
        async with AsyncSessionLocal() as db:
            release = await db.scalar(
                select(OnetMeta.release).order_by(OnetMeta.loaded_at.desc()).limit(1)
            )
            if not release:
                print("error: no O*NET data loaded", file=sys.stderr)
                return 1
            result = await freeze(
                skills, db, llm, pause=pause, log=lambda m: print(m, file=sys.stderr)
            )
    finally:
        await engine.dispose()
    write_frozen(
        out,
        release=str(release),
        model=settings.groq_model_extraction,
        frozen_at=date.today().isoformat(),
        skills=result,
    )
    matched = sum(v["matched"] for v in result.values())
    print(f"froze {len(result)} skills ({matched} matched) for release {release} -> {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m eval.freeze_skills", description=__doc__.split("\n")[0]
    )
    ap.add_argument("--personas", type=Path, default=DEFAULT_PERSONAS)
    ap.add_argument("--out", type=Path, default=DEFAULT_FROZEN)
    ap.add_argument(
        "--pause", type=float, default=RETRY_PAUSE_S, help="seconds between 429 retries"
    )
    args = ap.parse_args(argv)
    try:
        return asyncio.run(_run(args.personas, args.out, args.pause))
    except (FreezeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
