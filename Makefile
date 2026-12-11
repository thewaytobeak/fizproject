SHELL := /bin/bash

# Local (no docker) development: SQLite + uvicorn
dev: ## run backend + ml-service for local dev
	python3 -m venv backend/.venv 2>/dev/null || true
	backend/.venv/bin/pip install -q -e backend[dev] 2>/dev/null || \
		pip install --user -q -e backend[dev]
	cd backend && mkdir -p data && \
		DATABASE_URL=sqlite:///./data/app.db alembic upgrade head && \
		DATABASE_URL=sqlite:///./data/app.db python -m app.seed
	echo "Starting backend on :8000 and ml-service on :8001"
	( cd ml-service && pip install -q -e . 2>/dev/null; uvicorn app.main:app --port 8001 & ) ; \
	cd backend && DATABASE_URL=sqlite:///./data/app.db uvicorn app.main:app --reload --port 8000

up: ## full stack via docker compose
	docker compose up -d --build

migrate: ## alembic upgrade head
	cd backend && alembic upgrade head

seed: ## create/refresh seed data
	cd backend && python -m app.seed

test: ## run backend + ml-service tests
	cd backend && pytest -q
	cd ml-service && pytest -q

lint: ## ruff + mypy-lite checks
	pip install -q ruff || true
	ruff check backend ml-service

frontend-install:
	cd frontend && npm ci || npm install

frontend-dev:
	cd frontend && npm run dev

e2e: ## playwright tests (headers full stack expected)
	cd frontend && npx playwright test

.PHONY: dev up migrate seed test lint frontend-install frontend-dev e2e
