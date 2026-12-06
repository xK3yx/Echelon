"""Steering: the user nudges the results, the data replays. Pure; no DB, no LLM."""

from dataclasses import replace

from app.engine.score import Scored
from app.schemas.engine import SteerAction

MORE = 1.10
LESS = 0.92


def _scaled(fit: float, factor: float) -> float:
    return round(min(1.0, max(0.0, fit * factor)), 4)


def apply_steering(scored: list[Scored], actions: list[SteerAction]) -> list[Scored]:
    """Replay `actions` in order over copies of `scored`; the input is never changed.

    more: fit x 1.10 for the target's whole family.
    less: the target is dismissed and its family's fit x 0.92 (the target included).
    restore: clears the target's dismissal only. The multipliers stay, so the result is a
    pure function of the action list.
    An action for a code that is not in `scored` is ignored.
    """
    rows = [replace(s) for s in scored]
    family_of = {r.code: r.family for r in rows}
    for a in actions:
        family = family_of.get(a.code)
        if family is None:
            continue
        if a.action == "restore":
            for r in rows:
                if r.code == a.code:
                    r.dismissed = False
            continue
        factor = MORE if a.action == "more" else LESS
        for r in rows:
            if r.family == family:
                r.fit = _scaled(r.fit, factor)
            if a.action == "less" and r.code == a.code:
                r.dismissed = True
    return rows
