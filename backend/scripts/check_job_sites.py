"""Link checker for backend/data/job_sites.yaml. Run by the weekly CI job; no database needed.

    python backend/scripts/check_job_sites.py [path/to/job_sites.yaml]

Needs only httpx and pyyaml. Exit 1 if any site is dead, 0 otherwise.

A site fails on a DNS or connection error, a timeout, a 404/410 or a 5xx. A 401/403/429/999
means the site is reachable but blocks bots: that prints a warning and does not fail. HEAD is
tried first; if it does not give a good answer, GET decides.
"""

import sys
from pathlib import Path

import httpx
import yaml

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "data" / "job_sites.yaml"
TIMEOUT_SECONDS = 10
# A plain, generic browser string. Nothing about the project or its maintainers.
USER_AGENT = "Mozilla/5.0 (compatible; LinkChecker/1.0)"
HEADERS = {"User-Agent": USER_AGENT}
BOT_BLOCKED = {401, 403, 429, 999}
DEAD = {404, 410}


def classify(status: int) -> str:
    """'ok', 'warn' (reachable but blocks bots) or 'fail'."""
    if status in BOT_BLOCKED:
        return "warn"
    if status in DEAD or status >= 500:
        return "fail"
    return "ok"


def check_url(client: httpx.Client, url: str) -> tuple[str, str]:
    try:
        try:
            response = client.head(url, headers=HEADERS)
        except httpx.HTTPError:
            response = None  # some servers reset or hang on HEAD; GET decides
        if response is None or response.status_code >= 400:
            # Many sites refuse or mishandle HEAD; GET gives the real answer.
            response = client.get(url, headers=HEADERS)
    except httpx.HTTPError as exc:
        return "fail", f"{type(exc).__name__}: {exc}"
    return classify(response.status_code), f"HTTP {response.status_code}"


def main(argv: list[str] | None = None, client: httpx.Client | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    path = Path(args[0]) if args else DEFAULT_PATH
    sites = yaml.safe_load(path.read_text(encoding="utf-8"))["sites"]
    owns_client = client is None
    if client is None:
        client = httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=True)
    failures = 0
    try:
        for site in sites:
            verdict, detail = check_url(client, site["url"])
            label = {"ok": "OK  ", "warn": "WARN", "fail": "FAIL"}[verdict]
            note = " (reachable, blocks automated checks)" if verdict == "warn" else ""
            print(f"{label} {site['name']}: {site['url']} {detail}{note}")
            failures += verdict == "fail"
    finally:
        if owns_client:
            client.close()
    if failures:
        print(f"{failures} dead link(s). Fix or remove them in job_sites.yaml.")
        return 1
    print(f"All {len(sites)} sites reachable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
