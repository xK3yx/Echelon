"""
End-to-end API latency benchmark.

Run inside the backend container (it talks to the API on localhost:8000):

    docker compose exec backend python scripts/bench.py [--rounds 5]

Each round creates a fresh profile, so POST /recommendations always runs the
full engine (no cached recommendation). Needs a real
GROQ_API_KEY in the environment; YouTube/Tavily keys are optional (without
them the courses endpoint returns an empty list, which is noted in the
output). The path endpoint reads cached courses, so round 1 is usually a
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

_STYLE_IDS = [
    "1.D.1.a",
    "1.D.1.c",
    "1.D.1.d",
    "1.D.1.i",
    "1.D.2.c",
    "1.D.2.d",
    "1.D.2.e",
    "1.D.2.f",
]

# Fixed sample profile (matches app.schemas.engine.ProfileV2).
SAMPLE_PROFILE = {
    "skills": ["Python", "SQL", "Pandas", "Statistics", "Git", "Data Visualization"],
    "riasec_direct": {"R": 2, "I": 7, "A": 3, "S": 3, "E": 3, "C": 5},
    "work_styles": dict.fromkeys(_STYLE_IDS, 4),
    "education_level": "bachelors",
}

# A profile whose skills barely map onto O*NET, so skill normalisation leans on the LLM.
LOW_FIT_PROFILE = {
    "skills": ["Pottery", "Glassblowing", "Beekeeping"],
    "riasec_direct": {"R": 6, "I": 2, "A": 6, "S": 3, "E": 2, "C": 2},
    "work_styles": dict.fromkeys(_STYLE_IDS, 3),
    "education_level": "high_school",
}

CALLS = [
    "POST /profiles",
    "POST /recommendations",
    "GET /recommendations/{id}",
    "GET /recommendations/{id}/careers/{code}/path",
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
            strong = [c for c in rec["result"]["careers"] if c["tier"] == "strong"]
            top = strong[0] if strong else rec["result"]["careers"][0]

            r, ms = _timed(client, "GET", f"/recommendations/{rec_id}")
            timings[CALLS[2]].append(ms)
            statuses[CALLS[2]].append(r.status_code)

            r, ms = _timed(client, "GET", f"/recommendations/{rec_id}/careers/{top['code']}/path")
            timings[CALLS[3]].append(ms)
            statuses[CALLS[3]].append(r.status_code)
            if r.status_code == 200 and not any(step["courses"] for step in r.json()):
                notes.append(f"round {i}: no courses for {top['code']} (no provider keys?)")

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
        "--low-fit", action="store_true", help="use the profile whose skills barely map to O*NET"
    )
    parser.add_argument(
        "--pause", type=float, default=0, help="untimed seconds to wait between rounds"
    )
    args = parser.parse_args()
    _check_key()
    sys.exit(run(args.rounds, args.pause, LOW_FIT_PROFILE if args.low_fit else SAMPLE_PROFILE))


if __name__ == "__main__":
    main()
