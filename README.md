# ccldias-portfolio

Source code for [ccldias.com](https://ccldias.com), the personal portfolio of Caio Dias.

Work in progress: the site is being rebuilt from a static Vue page into a small full-stack system with
bilingual (EN/PT) content managed from an admin area, LLM-assisted translation, and an "Ask about Caio" chat.

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | Vue 3, Tailwind CSS |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 17 |
| Tooling | uv, Ruff, mypy, pytest |
| Delivery | Docker, GitHub Actions, GitHub Container Registry, k3s |

## Repository layout

```
backend/    FastAPI application
frontend/   Vue application
deploy/     Kubernetes manifests and reverse-proxy config
docs/       Architecture and planning notes
```

## Running locally

Requirements: Docker, [uv](https://docs.astral.sh/uv/) and Node.js 22.

```bash
# Everything in containers: PostgreSQL, API (auto-reload) and frontend
docker compose up --build
```

- API: http://localhost:8000/api/health (interactive docs at `/api/docs`)
- Frontend: http://localhost:8080

Backend only, without Docker for the API:

```bash
docker compose up -d db
cd backend
cp .env.example .env
make install
make dev
```

## Quality checks

```bash
cd backend
make check   # ruff lint + format check, mypy (strict), pytest
make cov     # tests with coverage
```

CI runs the same `make` targets on every pull request, plus a frontend build, Docker image builds and a
secret scan with gitleaks.

## Security

- No secrets in the repository: configuration comes from environment variables only.
- Production refuses to start with a default or short session secret, or with non-HTTPS CORS origins.
- API docs (`/api/docs`, `/api/openapi.json`) are disabled in production.
- Containers run as non-root users; images contain no build tooling.
- Pre-commit hooks scan for secrets and private keys before every commit.

## License

All rights reserved.
