.DEFAULT_GOAL := help
.PHONY: help install dev test test-db cov lint format typecheck check migrate seed eval eval-live eval-judge

help: ## List available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

install: ## Install dependencies from the lockfile
	uv sync --locked

dev: ## Run the API with auto-reload on http://localhost:8000
	uv run fastapi dev app/main.py --host 0.0.0.0 --port 8000

test: ## Run the test suite
	uv run pytest

test-db: ## Run all tests, including PostgreSQL integration tests (needs docker compose db)
	RUN_DB_TESTS=1 DATABASE_URL=postgresql+psycopg://portfolio:portfolio_dev@localhost:5432/portfolio_test uv run pytest --cov=app --cov-report=term-missing

cov: ## Run tests with coverage report
	uv run pytest --cov=app --cov-report=term-missing

lint: ## Lint and check formatting
	uv run ruff check .
	uv run ruff format --check .

format: ## Auto-fix lint issues and format code
	uv run ruff check --fix .
	uv run ruff format .

typecheck: ## Static type checking
	uv run mypy app tests

check: lint typecheck test ## Everything CI runs

migrate: ## Apply database migrations
	uv run alembic upgrade head

seed: ## Import the old static-site content as Portuguese (EMAIL=public contact e-mail)
	uv run python -m app.cli seed --email $(EMAIL)

eval: ## Chat evals with a scripted model (free)
	uv run python -m tests.evals.run

eval-live: ## Chat evals against the Claude API (costs money; needs ANTHROPIC_API_KEY)
	uv run python -m tests.evals.run --live --json eval-results.json

eval-judge: ## Live evals plus a second model grading each answer (costs money)
	uv run python -m tests.evals.run --live --judge --json eval-results.json
