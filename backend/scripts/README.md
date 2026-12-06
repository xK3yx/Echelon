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
