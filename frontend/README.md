# Frontend

Vue 3 + TypeScript + Vite. The public site (pt/en) and the `/admin` area both read from the API;
nothing is bundled from static data.

```
src/
  api/          the only code that calls the network (one HTTP client, one ApiError)
  i18n/         UI text in pt and en, locale detection
  stores/       Pinia: public content per language, admin session
  composables/  shared page logic (resume loading, document meta, error messages)
  components/   public UI building blocks
  views/        public pages
  admin/        lazy-loaded admin area; screens are generated from admin/resources.ts
```

| Command | What it does |
| --- | --- |
| `npm run dev` | Dev server on :5173, `/api` proxied to :8000 (`VITE_API_PROXY` to change) |
| `npm run lint` | ESLint (no warnings allowed) and vue-tsc in strict mode |
| `npm run test` | Vitest unit and component tests |
| `npm run build` | Type check and production build |
| `npm run test:e2e` | Playwright against a real API on a disposable `*_test` database |

Content is plain text (blank lines separate paragraphs) and is never rendered as HTML.
