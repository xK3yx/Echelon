# Backend scripts

## build_onet_snapshot.py

Build-time only. Turns an extracted O\*NET text database into the processed snapshot
(`backend/data/onet/onet_snapshot.json.gz`) that the backend loads into Postgres on first
start. See the module docstring for the arguments and the inclusion rules.

## bench.py

End-to-end API latency benchmark, run inside the backend container:

```bash
docker compose exec backend python scripts/bench.py --rounds 5
```

Needs a real `GROQ_API_KEY`.

## check_job_sites.py

Link checker for `backend/data/job_sites.yaml` (Find openings). Needs only `httpx` and `pyyaml`:
`python backend/scripts/check_job_sites.py`. Exits 1 on a dead site (DNS or connection error, timeout,
404/410, 5xx); a 401/403/429/999 only warns. The weekly CI job runs it.
