.PHONY: up dev down doctor migrate seed test lint ingest-onet

# Dev overlay: bind mounts, next dev, Postgres on 5432, ./data mounted at /data.
# test, lint and ingest-onet exec into the backend started with this overlay.
DEV_COMPOSE = docker compose -f docker-compose.yml -f docker-compose.dev.yml

up:
	docker compose up --build -d

dev:
	$(DEV_COMPOSE) up --build

down:
	docker compose down

doctor:
	sh scripts/doctor.sh

# Optional: the backend migrates and seeds itself on start.
migrate:
	$(DEV_COMPOSE) exec backend alembic upgrade head

# Optional: the backend migrates and seeds itself on start.
seed:
	$(DEV_COMPOSE) exec backend python -m app.seed.seed

test:
	$(DEV_COMPOSE) exec backend pytest tests/ -v

lint:
	$(DEV_COMPOSE) exec backend ruff check app/ && $(DEV_COMPOSE) exec backend black --check app/

# Usage: make ingest-onet ONET_DIR=/path/to/extracted/onet/db_XX_X_text
# The directory must contain: Occupation Data.txt, Skills.txt,
# Work Styles.txt, Job Zones.txt
# Data dir is also accessible inside the container at /data/onet if you
# place it at ./data/onet relative to the repo root (dev overlay required).
ONET_DIR ?= /data/onet
ingest-onet:
	$(DEV_COMPOSE) exec backend python scripts/ingest_onet.py --data-dir "$(ONET_DIR)"
