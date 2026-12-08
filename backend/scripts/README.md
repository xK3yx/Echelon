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

## make_sample_result.py

Makes the landing page's sample sky, `frontend/src/data/sample-result.json` (committed). It runs
one labelled persona from `eval/personas.yaml` (default `switcher-accountant`) through the real
engine exactly as `eval/run_eval.py` does: `run_pipeline` with `llm=None` and the persona's AI
skill matches replayed from `eval/normalised_skills.json`, so nothing calls an LLM and the output
is repeatable. It keeps only what the star chart draws (code, title, family, tier, fit, ring,
angle, dismissed and reserve per career, plus the constellations) and the label
"Sample profile: <one-liner>". Needs the O\*NET tables loaded, so run it in the dev overlay
backend container and redirect stdout from the host:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml exec -T backend \
  python scripts/make_sample_result.py > frontend/src/data/sample-result.json
```

`--persona ID` picks another persona; it needs a plain one-liner in the script's `LABEL` map
(a made-up profile, never a real person). Rerun it after an O\*NET release or engine change.
