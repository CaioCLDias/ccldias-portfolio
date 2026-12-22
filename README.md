# ccldias-portfolio

Source code for [ccldias.com](https://ccldias.com), the personal portfolio of Caio Dias.

Work in progress: the site is being rebuilt from a static Vue page into a small full-stack system with
bilingual (EN/PT) content managed from an admin area, LLM-assisted translation, and an "Ask about Caio" chat.

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | Vue 3, TypeScript, Vite, Tailwind CSS, vue-i18n, Pinia |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 17 |
| Tooling | uv, Ruff, mypy, pytest, ESLint, vue-tsc, Vitest, Playwright |
| Delivery | Docker, GitHub Actions, GitHub Container Registry, k3s |

## Repository layout

```
backend/    FastAPI application
frontend/   Vue application (public site in pt/en and the /admin area)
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
- Frontend: http://localhost:5173 (admin at `/admin`)

Backend only, without Docker for the API:

```bash
docker compose up -d db
cd backend
cp .env.example .env
make install
make dev
```

Frontend only (`/api` is proxied to the API on port 8000):

```bash
cd frontend
npm ci
npm run dev
```

## API

Public, read-only, cacheable (`?lang=pt|en`, falls back to Portuguese per field):

| Method | Path |
| --- | --- |
| GET | `/api/v1/profile`, `/api/v1/experiences`, `/api/v1/projects`, `/api/v1/projects/{slug}` |
| GET | `/api/v1/education`, `/api/v1/certifications`, `/api/v1/skills` |
| GET | `/api/v1/resume` (everything in one response) |
| GET | `/api/health` (liveness), `/api/health/ready` (readiness, checks the database) |

Admin (`/api/v1/admin/*`, session cookie + `X-CSRF-Token` header on every mutation):

| Method | Path |
| --- | --- |
| POST | `/auth/login` (e-mail, password, TOTP code), `/auth/logout` |
| GET | `/auth/me` |
| GET, POST | `/{resource}` for `profile`, `experiences`, `projects`, `education`, `certifications`, `skills` |
| GET, PUT, DELETE | `/{resource}/{id}` |
| POST | `/translations/{id}/review` |

Text is saved in the language it was written in; the other language is filled by an LLM in the
background (`source=machine`, `reviewed=false`) and never overwrites text a human wrote.

### First admin and content

```bash
cd backend
make migrate
uv run python -m app.cli create-admin --email you@example.com   # prints a TOTP QR code
make seed EMAIL=contact@example.com                              # imports the old site content
```

## Quality checks

```bash
cd backend
make check     # ruff lint + format check, mypy (strict), pytest
make cov       # tests with coverage
make test-db   # also the PostgreSQL integration tests (needs `docker compose up -d db`)
```

```bash
cd frontend
npm run lint       # ESLint + vue-tsc (strict)
npm run test       # Vitest unit and component tests
npm run build
npm run test:e2e   # Playwright against a real API on a disposable *_test database
```

CI runs the same commands on every pull request, plus Docker image builds and a secret scan with gitleaks.

## Security

- No secrets in the repository: configuration comes from environment variables only.
- Admin sign-in: argon2 password hashing, mandatory TOTP (replay-protected, secret encrypted at rest),
  server-side sessions in `__Host-` cookies (`HttpOnly`, `Secure`, `SameSite=Strict`), CSRF token on
  every mutation, login rate limiting and an audit log.
- One error envelope for every failure; unexpected errors never leak internal details.
- The frontend holds no secrets and never renders content as HTML; the admin area is a separate,
  lazy-loaded bundle.
- Production refuses to start with the placeholder encryption key or with non-HTTPS CORS origins.
- API docs (`/api/docs`, `/api/openapi.json`) are disabled in production.
- Containers run as non-root users; images contain no build tooling.
- Pre-commit hooks scan for secrets and private keys before every commit.

## License

All rights reserved.
