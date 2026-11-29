# ScholarOS Frontend

React + TypeScript + Vite frontend for the ScholarOS backend (`../backend`). See
`../docs/Frontend_Implementation_Plan.md` for the full architecture, API contract, and staged
build plan.

## Setup

```bash
npm install
cp .env.example .env   # point VITE_API_BASE_URL at your running backend
```

## Run

```bash
npm run dev             # dev server at http://localhost:5173
```

The backend must be running separately (`../backend`) and must allow this origin via
`CORS_ALLOWED_ORIGINS` (defaults already cover `http://localhost:5173` - see
`../backend/README.md` "Frontend / CORS Setup").

For an invited beta, set `REGISTRATION_INVITE_CODE` as a backend secret and
`VITE_REQUIRE_INVITE_CODE=true` in the frontend build environment. The invite code is submitted
to the backend during email registration and first-time Google sign-in; never put the code in a
`VITE_*` variable or the frontend bundle.

## Test

```bash
npm run typecheck       # tsc, no emit
npm run test            # Vitest + Testing Library (unit/component)
npm run e2e              # hermetic Playwright suite; starts isolated backend/frontend services
npm run e2e:manual       # full Playwright suite against a separately running, seeded backend
npm run build            # production build
```

The hermetic E2E command uses disposable databases and a fake AI provider; it needs no external
credentials and makes no billable model calls. For the manual suite, start the backend separately
and configure its AI provider; some tests make real model calls and may incur charges. The memory
test also requires real AI-generated memory to be seeded before running. Set
`PLAYWRIGHT_API_BASE_URL` if the backend is not at `http://127.0.0.1:8123`.

## Layout

```sh
src/
├── api/        # typed API client per backend module + Zod response schemas
├── components/ # shared UI (shadcn/ui-generated primitives in components/ui/, plus app shell,
│                 route guards)
├── hooks/      # cross-cutting React hooks (workspace resolution)
├── lib/        # apiClient (axios), auth token/context, TanStack Query client
├── pages/      # one component per route
└── test/       # Vitest setup
e2e/            # Playwright specs (real backend, no mocked network)
```
