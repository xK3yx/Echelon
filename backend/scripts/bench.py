"""
End-to-end API latency benchmark.

Run inside the backend container (it talks to the API on localhost:8000):

    docker compose exec backend python scripts/bench.py [--rounds 5]

Each round creates a fresh profile, so POST /recommendations always does the
full rule-scoring + LLM pipeline (no cached recommendation). Needs a real
GROQ_API_KEY in the environment; YouTube/Tavily keys are optional (without
them the courses endpoint returns an empty list, which is noted in the
output). The courses endpoint caches per career slug, so round 1 is usually a
cache miss and later rounds are hits. On the Groq free tier, use --pause to
wait (untimed) between rounds so the per-minute token limit does not 429.

Prints p50/p95 per call as a markdown table, plus the raw timings.
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time

import httpx

BASE_URL = os.environ.get("BENCH_BASE_URL", "http://localhost:8000/api")

# Fixed sample profile (matches app.schemas.profile.ProfileCreate).
SAMPLE_PROFILE = {
    "skills": ["Python", "SQL", "Pandas", "Statistics", "Git", "Data Visualization"],
    "interests": ["technology", "data", "research"],
    "education_level": "bachelors",
    "personality": {
        "openness": 75,
        "conscientiousness": 70,
        "extraversion": 40,
        "agreeableness": 60,
        "neuroticism": 35,
    },
    "constraints": None,
}

# A profile that fits none of the seeded careers well, so POST /recommendations
# also runs the career-proposal LLM stage (top rule score < PROPOSE_THRESHOLD).
LOW_FIT_PROFILE = {
    "skills": ["Pottery", "Glassblowing", "Beekeeping"],
    "interests": ["crafts", "rural life"],
    "education_level": "high_school",
    "personality": {
        "openness": 50,
        "conscientiousness": 50,
        "extraversion": 50,
        "agreeableness": 50,
        "neuroticism": 50,
    },
    "constraints": None,
}

CALLS = [
    "POST /profiles",
    "POST /recommendations",
    "GET /recommendations/{id}",
    "GET /courses/recommend",
    "GET /recommendations/{id}/pdf",
]


def _check_key() -> None:
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key or key == "your_groq_api_key_here":
        sys.exit("bench: GROQ_API_KEY is missing or the example value; put a real key in .env")


def _percentile(samples: list[float], pct: float) -> float:
    """Linear-interpolated percentile (same as numpy's default)."""
    ordered = sorted(samples)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct / 100
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def _timed(client: httpx.Client, method: str, url: str, **kwargs) -> tuple[httpx.Response, float]:
    start = time.perf_counter()
    response = client.request(method, url, **kwargs)
    return response, (time.perf_counter() - start) * 1000


def run(rounds: int, pause: float, profile: dict) -> int:
    timings: dict[str, list[float]] = {c: [] for c in CALLS}
    statuses: dict[str, list[int]] = {c: [] for c in CALLS}
    notes: list[str] = []

    with httpx.Client(base_url=BASE_URL, timeout=180) as client:
        for i in range(1, rounds + 1):
            if i > 1 and pause:
                time.sleep(pause)
            r, ms = _timed(client, "POST", "/profiles", json=profile)
            timings[CALLS[0]].append(ms)
            statuses[CALLS[0]].append(r.status_code)
            if r.status_code != 201:
                print(f"bench: POST /profiles returned {r.status_code}: {r.text[:200]}")
                return 1
            profile_id = r.json()["id"]

            r, ms = _timed(client, "POST", "/recommendations", json={"profile_id": profile_id})
            timings[CALLS[1]].append(ms)
            statuses[CALLS[1]].append(r.status_code)
            if r.status_code != 201:
                print(f"bench: POST /recommendations returned {r.status_code}: {r.text[:200]}")
                return 1
            rec = r.json()
            rec_id = rec["id"]
            ranked = rec["result"].get("ranked_careers", [])
            if rec["result"].get("proposed_careers"):
                notes.append(f"round {i}: proposal stage ran")

            r, ms = _timed(client, "GET", f"/recommendations/{rec_id}")
            timings[CALLS[2]].append(ms)
            statuses[CALLS[2]].append(r.status_code)

            top = ranked[0] if ranked else {"slug": "data-scientist", "name": "Data Scientist"}
            gaps = ",".join(g["skill"] for g in top.get("skill_gaps", [])[:5])
            params = {"career_slug": top["slug"], "career_name": top["name"], "skills": gaps}
            r, ms = _timed(client, "GET", "/courses/recommend", params=params)
            timings[CALLS[3]].append(ms)
            statuses[CALLS[3]].append(r.status_code)
            if r.status_code == 200 and not r.json().get("courses"):
                notes.append(f"round {i}: courses empty for {top['slug']} (no provider keys?)")

            r, ms = _timed(client, "GET", f"/recommendations/{rec_id}/pdf")
            timings[CALLS[4]].append(ms)
            statuses[CALLS[4]].append(r.status_code)

            print(f"round {i}/{rounds} done (rec {rec_id})", file=sys.stderr)

    print(f"\n{rounds} rounds against {BASE_URL}\n")
    print("| Call | p50 (ms) | p95 (ms) | Status codes |")
    print("|---|---:|---:|---|")
    for call in CALLS:
        samples = timings[call]
        codes = ",".join(str(c) for c in sorted(set(statuses[call])))
        print(
            f"| `{call}` | {statistics.median(samples):.0f} | "
            f"{_percentile(samples, 95):.0f} | {codes} |"
        )
    print("\nRaw timings (ms, in round order):\n")
    for call in CALLS:
        print(f"- `{call}`: " + ", ".join(f"{t:.0f}" for t in timings[call]))
    if notes:
        print("\nNotes:\n")
        for note in notes:
            print(f"- {note}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument(
        "--low-fit", action="store_true", help="use the low-fit profile (runs the proposal stage)"
    )
    parser.add_argument(
        "--pause", type=float, default=0, help="untimed seconds to wait between rounds"
    )
    args = parser.parse_args()
    _check_key()
    sys.exit(run(args.rounds, args.pause, LOW_FIT_PROFILE if args.low_fit else SAMPLE_PROFILE))


if __name__ == "__main__":
    main()
