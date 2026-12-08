#!/usr/bin/env python3
"""Check a deployed Echelon from the outside. Standard library only.

    python scripts/smoke_public.py <frontend-url> <api-url>
    python scripts/smoke_public.py https://echelon.vercel.app https://echelon-api.onrender.com/api

It creates one throwaway profile and one shared result (deleted by the retention job), and
uses one unit of the daily AI budget. `--check-rate-limit` also proves that a visitor
cannot reset their rate limit with a forged header; it uses up this machine's
recommendation limit for an hour, so run it last.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
import uuid

WAKE_SECONDS = 120


def call(url: str, body: dict | None = None, headers: dict | None = None, timeout: int = 90):
    """(status, headers, body bytes). An HTTP error status is returned, not raised."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        url,
        data=data,
        method="GET" if body is None else "POST",
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def step(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}{f' ({detail})' if detail else ''}")
    if not ok:
        raise SystemExit(1)


def wake(api: str) -> None:
    started = time.monotonic()
    while True:
        try:
            status, _, body = call(f"{api}/health", timeout=15)
            # A host may answer 200 with its own "starting" page: wait for the API itself.
            if status == 200 and b'"status"' not in body:
                status = 0
        except OSError:
            status = 0
        waited = time.monotonic() - started
        if status == 200:
            return step("API health", True, f"answered after {waited:.0f}s")
        if waited > WAKE_SECONDS:
            return step("API health", False, f"no answer in {WAKE_SECONDS}s, last status {status}")
        time.sleep(3)


def json_of(name: str, response: tuple, expected: int) -> dict:
    status, _, body = response
    step(
        name,
        status == expected,
        f"HTTP {status}" + ("" if status == expected else f" {body[:200]!r}"),
    )
    return json.loads(body)


def check_rate_limit(api: str) -> None:
    """21 recommendation calls, each claiming a different address. The profile does not
    exist, so nothing is created and no AI budget is spent; the limit is 20 an hour."""
    statuses = []
    for n in range(21):
        fake = f"203.0.113.{n + 1}"
        status = call(
            f"{api}/recommendations",
            {"profile_id": str(uuid.uuid4())},
            {"X-Forwarded-For": fake, "CF-Connecting-IP": fake},
        )[0]
        statuses.append(status)
        if status in (403, 429):
            break
    step(
        "rate limit survives forged headers",
        statuses[-1] in (403, 429),
        f"statuses seen: {sorted(set(statuses))}",
    )


def main(argv: list[str]) -> None:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 2:
        raise SystemExit(__doc__)
    web, api = (a.rstrip("/") for a in args)

    wake(api)
    status, _, _ = call(web)
    step("frontend home page", status == 200, f"HTTP {status}")

    status, headers, _ = call(f"{api}/health", headers={"Origin": web})
    allowed = headers.get("access-control-allow-origin")
    step("API accepts the frontend's origin (CORS)", allowed == web, f"allows {allowed!r}")

    questionnaire = json_of("questionnaire", call(f"{api}/profiles/questionnaire"), 200)
    profile = json_of(
        "create profile",
        call(
            f"{api}/profiles",
            {
                "skills": ["Python", "SQL", "customer service"],
                "riasec_direct": {"R": 3, "I": 6, "A": 3, "S": 4, "E": 3, "C": 5},
                "work_styles": {w["id"]: 3 for w in questionnaire["work_styles"]},
                "education_level": "diploma",
            },
        ),
        201,
    )
    rec = json_of(
        "create recommendation",
        call(f"{api}/recommendations", {"profile_id": profile["id"]}),
        201,
    )
    careers = rec["result"]["careers"]
    step("results have careers", bool(careers), f"{len(careers)} careers")
    code = careers[0]["code"]
    json_of("routes for the first career", call(f"{api}/careers/{code}/routes"), 200)

    shared = json_of("share the result", call(f"{api}/recommendations/{rec['id']}/share", {}), 200)
    share_id = shared["share_id"]
    json_of("public result", call(f"{api}/recommendations/public/{share_id}"), 200)
    status, _, _ = call(f"{web}/r/{share_id}")
    step("share page", status == 200, f"{web}/r/{share_id} HTTP {status}")

    if "--check-rate-limit" in argv:
        check_rate_limit(api)
    print("All checks passed.")


if __name__ == "__main__":
    main(sys.argv[1:])
