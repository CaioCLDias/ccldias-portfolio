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
| Delivery | Docker, GitHub Actions, GitHub Container Registry, k3s, Argo CD (GitOps), Traefik, Sealed Secrets |
| Edge | Cloudflare (proxy, WAF, Access), Caddy |

## Repository layout

```
backend/    FastAPI application
frontend/   Vue application (public site in pt/en and the /admin area)
deploy/     kustomize manifests (k8s/), cluster add-ons (platform/), Argo CD apps (argocd/), Caddy site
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
| POST | `/api/v1/chat` ("Ask about Caio", answers stream as Server-Sent Events, see below) |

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

### "Ask about Caio" chat

The home page has an assistant that answers questions about the portfolio, in Portuguese or English.

- **Context from the database.** The whole portfolio fits in the prompt, so there is no vector
  database: the instructions and the content of the requested language are sent as system blocks with
  prompt caching. Long texts stay behind tools: `get_project(slug)`, `get_experience(company)` and
  `get_resume_link(lang)`, whose inputs are restricted to existing slugs and companies.
- **Sources.** Answers cite facts inline (`[Project: Olla Chat]`), and the final `done` event lists the
  projects and experiences the tools read, which the widget turns into links.
- **Scope and prompt injection.** Off-topic questions, private matters and manipulation attempts make
  the model call a `decline_question` tool; the site then shows a fixed, polite message, so a
  manipulated model cannot write the refusal. Visitor text is never treated as instructions.
- **Cost limits.** 500 characters per question, at most two earlier exchanges of history (1,000
  characters per turn, strictly user/assistant), `max_tokens` 700, two tool rounds, 10 questions per
  IP per hour (IPv6 counted per /64), 300 per day for everyone, and a monthly spend limit set in the
  Anthropic console.
- **Anonymous log.** Each question is stored with its outcome, tools, token usage and latency. The IP
  is never stored: only an HMAC with a random key that lives in memory and is replaced every day.
  `uv run python -m app.cli purge-chat-questions --days 90` deletes old questions.

Stream format: `event: delta` (`{"text"}`) repeated, then `event: done`
(`{"finish": "answered" | "declined" | "truncated", "decline_reason", "sources"}`), or `event: error`
with the usual error body if something fails after the stream started.

#### Evals

`backend/tests/evals/cases.json` holds 40 questions (pt and en): projects, experience, profile,
resume and contact, questions the portfolio cannot answer, off-topic and private questions, and prompt
injection attempts. Answers are graded deterministically: expected terms, forbidden terms (leaks),
citations, decline or answer, and the answer language.

```bash
cd backend
make eval        # scripted model: checks the pipeline and the grader (free, also runs in CI)
make eval-live   # Claude API: accuracy, p95 latency and cost per answer (needs ANTHROPIC_API_KEY)
```

Latest live run (2026-12-22, `claude-haiku-5-5`, effort `low`, seed content):

| Metric | Result |
| --- | --- |
| Accuracy | 40/40 (100%); the target is 90% |
| Latency p50 / p95 (full answer) | 1.4 s / 2.5 s |
| Time to first text p95 | 2.3 s |
| Cost per answer | US$ 0.0002 |
| Prompt tokens served from cache | 89% |

Runs vary a little: the two runs before the last prompt changes scored 95% and 98%.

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

## Deployment

Releases are GitOps: pushing a `vX.Y.Z` tag runs the release pipeline, and Argo CD, running inside the
cluster, applies what the pipeline commits. GitHub Actions never connects to the server.

```
tag vX.Y.Z → tests → images (api, web) → Trivy scan → approval (production environment)
           → commit the new tags to deploy/k8s/overlays/prod → Argo CD sync
             (migration job → rolling update → smoke-test job)
           → health check until /api/health reports the new version
           → automatic rollback commit if it does not → GitHub Release with the changelog
```

- Reusable workflows: `_build-image.yml` (build, scan before push, push) and `_deploy.yml` (GitOps
  deploy with health check and rollback), used by `release.yml` and the manual `rollback.yml`.
- Single-node k3s on a VPS: `api` (2 replicas), `web` (nginx), `postgres` (StatefulSet with a daily
  `pg_dump` CronJob), shared Redis for rate limits, default-deny NetworkPolicies, non-root read-only
  containers with resource limits.
- Cloudflare in front; the host's Caddy accepts only Cloudflare (IP allowlist and Authenticated Origin
  Pulls) and forwards to Traefik on `127.0.0.1:8081`.

Operations (deploy, rollback, restore, secret rotation, first-time setup): [docs/runbook.md](docs/runbook.md).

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
- Containers run as non-root users with read-only filesystems; images contain no build tooling and
  are scanned with Trivy before they are pushed.
- Production secrets are Sealed Secrets: only the controller inside the cluster can decrypt them.
- Pre-commit hooks scan for secrets and private keys before every commit.

## License

All rights reserved.
