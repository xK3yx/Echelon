"""How the test fakes stand in for the batched course search and ranking."""

import json
import re


def sections(content: str) -> dict[str, list[str]]:
    """Skill number -> the candidate numbers listed under it."""
    out: dict[str, list[str]] = {}
    for block in re.split(r"^Skill ", content, flags=re.MULTILINE)[1:]:
        number = block.split(":", 1)[0]
        out[number] = re.findall(r"^(\d+)\. ", block, flags=re.MULTILINE)
    return out


def ranking_reply(picks: dict) -> dict:
    return {"choices": [{"message": {"content": json.dumps(picks)}}]}


def rank_all(messages, score: float = 0.9) -> dict:
    """Every candidate of every skill, in the order listed."""
    return ranking_reply(
        {
            skill: [{"n": int(n), "score": score, "why": "r"} for n in numbers[:5]]
            for skill, numbers in sections(messages[-1]["content"]).items()
        }
    )


def each(fake):
    """A fake `fetch_many` that answers every request through `fake`, one at a time."""

    async def fetch_many(requests, db):
        return [await fake(**r._asdict(), db=db) for r in requests]

    return fetch_many
