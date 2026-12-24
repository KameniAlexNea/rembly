.PHONY: help api-test api-lint web-lint web-build test lint build up down logs

help:
	@echo "make up          Start the complete stack"
	@echo "make test        Run API and web checks"
	@echo "make lint        Run Python and TypeScript lint/type checks"

api-test:
	cd apps/api && uv run --locked pytest

api-lint:
	cd apps/api && uv run --locked ruff check src tests
	cd apps/api && uv run --locked mypy src tests

web-lint:
	cd apps/web && npm run lint
	cd apps/web && npx tsc --noEmit

web-build:
	cd apps/web && npm run build

test: api-test
lint: api-lint web-lint
build: web-build

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f api worker web mongo
