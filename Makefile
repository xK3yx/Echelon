.PHONY: up dev down doctor migrate test lint

# Dev overlay: bind mounts, next dev, Postgres on 5432, ./data mounted at /data.
# test and lint exec into the backend started with this overlay.
DEV_COMPOSE = docker compose -f docker-compose.yml -f docker-compose.dev.yml

up:
	docker compose up --build -d

dev:
	$(DEV_COMPOSE) up --build

down:
	docker compose down

doctor:
	sh scripts/doctor.sh

# Optional: the backend migrates and loads O*NET itself on start.
migrate:
	$(DEV_COMPOSE) exec backend alembic upgrade head

test:
	$(DEV_COMPOSE) exec backend pytest tests/ -v

lint:
	$(DEV_COMPOSE) exec backend ruff check app eval tests && $(DEV_COMPOSE) exec backend black --check app eval tests
