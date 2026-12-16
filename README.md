# Travio

Travio is an AI travel planner where users chat with AI travel agents to build day-by-day itineraries alongside a live interactive map. This repository currently contains the Stage 1 starter skeleton: the Next.js design system website and the FastAPI health-check backend.

## Project Layout

```text
.
├── README.md
├── .gitignore
├── docs/
│   └── ARCHITECTURE.md
├── web/          # Next.js 16 (App Router, JS/JSX, Tailwind CSS v4)
└── backend/      # FastAPI API (Python 3.12+)
```

## Prerequisites

- **Node.js** 20.9 or newer (with npm)
- **Python** 3.12 or newer

## Running the Website (`web/`)

```bash
cd web
npm install
npm run dev
```

Open http://localhost:3000 (and http://localhost:3000/styleguide for the design system).

## Running the Backend (`backend/`)

On Windows PowerShell:

```powershell
cd backend
py -3.13 -m venv .venv   # or python -m venv .venv if Python 3.12+ is default
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
fastapi dev app/main.py
```

On macOS / Linux:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
fastapi dev app/main.py
```

The API will be available at http://localhost:8000/api/v1/health and interactive docs at http://localhost:8000/docs.

## Running Checks & Tests

Website lint & production build:

```bash
cd web
npm run test
npm run lint
npm run build
```

Backend tests (from `backend/` with `.venv` activated):

```bash
pytest -q
```

## Database

Travio uses PostgreSQL hosted on Supabase with async SQLAlchemy 2 (`asyncpg`) and Alembic migrations. Without a `.env` file, the backend falls back to a local SQLite URL (`sqlite+aiosqlite:///./travio_dev.db`) so the app can still start, and tests run against an in-memory SQLite database.

### Connecting Supabase

1. Open your Supabase project and go to **Project → Connect**.
2. Copy the **Session pooler** connection string (**port 5432**). Do **not** use the Transaction pooler (port 6543), because it does not support `asyncpg` prepared statements.
3. Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` (you may replace `postgresql://` with `postgresql+asyncpg://`, though `Settings` normalizes `postgres://` and `postgresql://` automatically).
4. Apply migrations and verify connectivity from `backend/` (with `.venv` activated):

```bash
alembic upgrade head
alembic current
```

Then start the API (`fastapi dev app/main.py`) and check http://localhost:8000/api/v1/health/db.

### Creating a New Migration

1. Add or update the SQLAlchemy model in `backend/app/models/` using portable column types (`Uuid`, `String`, `Text`, `DateTime(timezone=True)`, `JSON`).
2. Import the model in `backend/app/models/__init__.py` so Alembic detects it on `Base.metadata`.
3. Generate the migration: `alembic revision --autogenerate -m "<short description>"`.
4. Open and read the generated file in `backend/alembic/versions/` to verify every operation (and add PostgreSQL RLS if creating a new table).
5. Apply it: `alembic upgrade head`.

## Authentication (Supabase Auth + FastAPI JWT)

Travio uses Supabase Auth (`@supabase/ssr`) on the website and verifies Supabase JWT access tokens on the FastAPI backend:

```text
Browser → Supabase Auth → Session Cookie → Next.js proxy.js (getClaims)
                                                │
                                                ▼ (when API calls are made)
                               FastAPI /api/v1 (Bearer token) → JWKS Check → profiles row
```

1. **Website (`web/`)**: Users sign up, log in, or reset their password against Supabase Auth using `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` in `web/.env.local`. `@supabase/ssr` stores the session in cookies, `web/proxy.js` protects app routes (`/dashboard`, `/plan`, `/trips`, `/explore`, `/saved`, `/profile`, `/onboarding`) via `supabase.auth.getClaims()`, and `auth/callback/route.js` exchanges PKCE codes for sessions.
2. **Backend (`backend/`)**: Protected endpoints (starting with `GET /api/v1/me` and `PATCH /api/v1/me`) verify the `Authorization: Bearer <token>` JWT in `app/core/security.py` against Supabase's JWKS endpoint (`SUPABASE_URL/auth/v1/.well-known/jwks.json`) with fixed algorithms (`ES256`, `RS256`), audience (`authenticated`), and issuer (`SUPABASE_URL/auth/v1`), then auto-create or load the user's `profiles` row on first request.

## Website-to-Backend API Flow

```text
Page / Component → web/lib/api/* (client.js / server.js → core.js)
                     │  Authorization: Bearer <Supabase access token>
                     ▼
           FastAPI (/api/v1/*) + RequestIdMiddleware + CORSMiddleware
                     │
                     ▼
           app/api/deps.py (JWKS JWT check + get_current_profile) → PostgreSQL
```

- All website API calls go through `web/lib/api/` (`core.js` handles base URL, timeouts via `AbortController`, `X-Request-ID` extraction, and `ApiError` mapping).
- Browser calls (`apiFetch`) read the token from Supabase, retry once on `401` after `refreshSession()`, and redirect to `/login?next=...` if still unauthorized. Server Component calls (`apiFetchServer`, marked `server-only`) verify claims with `getClaims()` before forwarding the token.
- The backend assigns an `X-Request-ID` to every response, formats `422` validation errors without echoing values, and returns safe `500` responses with `request_id` only.

## Explore & Place Search (Geoapify)

```text
/explore page → lib/api/places.js (apiFetch)
                     │  Authorization: Bearer <token>
                     ▼
        FastAPI /api/v1/places/* (SlidingWindowLimiter)
                     │
                     ▼
        GeoapifyClient (TTLCache) → Geoapify API (server GEOAPIFY_API_KEY)
```

- Set `GEOAPIFY_API_KEY` in `backend/.env` (server key for geocoding, place search, and place details — never exposed to `web/`).
- The browser only receives normalized Travio schemas (`CityOut`, `PlaceOut`, `PlaceSearchOut`, `PlaceDetailOut`) and loads map tiles directly with its separate origin-restricted `NEXT_PUBLIC_GEOAPIFY_MAP_KEY`.

## AI Trip Planning Sessions (`backend/`)

```text
POST /api/v1/plan/generate → 202 (session_id, PENDING)
                                 │
                                 ▼ (background asyncio task)
                          PlanRunner → Planner (FakePlanner / AiPlanner later)
                                 │
                                 ├── NEEDS_INPUT → assistant question → POST /messages → PENDING
                                 └── READY       → Itinerary snapshot (schema_version=1)
                                 ▲
GET /api/v1/plan/sessions/{id} ──┘ (polled by website, Cache-Control: no-store)
```

- **Statuses**: `PENDING`, `RUNNING`, `NEEDS_INPUT`, `READY`, `FAILED`.
- **Planner Backends (`PLANNER_BACKEND`)**:
  - `fake` (default): `FakePlanner` with deterministic offline data for Mysuru, Goa, Jaipur, Munnar, Varanasi, and Hampi (`FAKE_PLANNER_STEP_DELAY_SECONDS=0` in tests).
  - `ai`: `AiPlanner` (`LangGraph` + OpenAI `OPENAI_MODEL`, default `gpt-6-luna`), Geoapify real places, Open-Meteo forecasts, OSRM road leg durations, and deterministic INR budgeting. Requires both `OPENAI_API_KEY` and `GEOAPIFY_API_KEY` in `backend/.env`; otherwise `POST /api/v1/plan/generate` returns `503`.
- **No Hallucinated Places**: The LLM only selects stops by `candidate_key` (`c1`...) from Geoapify search results, and `validate_and_route` resolves exact coordinates and `place_id` values in Python.
- **Road Routes (OSRM)**: `OsrmClient.route()` fetches per-day simplified GeoJSON geometry, road distance (`distance_km`), and drive duration (`duration_min`) once on the backend (throttled 1 req/s, cached 24h, simplified via `app/services/geometry.py`, capped at 500 points) and stores them in `Day.route` inside the plan snapshot so browsers never call OSRM directly (`Routes © OSRM` attribution shown when road routes are present). Older snapshots without `Day.route` render dashed straight-line estimates cleanly.
- **Estimated Cost per AI Plan**: A typical 2-call plan (`understand` + `build_days`) uses roughly ~1,500–3,000 input tokens and ~800–1,500 output tokens (~USD \$0.0006–\$0.0011, well under ₹0.15 per plan on `gpt-6-luna`).
- **Note**: `PlanRunner` runs in-process on a single FastAPI server (`--workers 1`), enforcing concurrency limits, timeouts, and stale recovery on startup.
- **Dev Token Helper**: Run `python scripts/get_dev_token.py` from `backend/` to print a Supabase access token for Swagger UI or curl testing.

## Trips & Applying a Plan (`backend/` + `web/`)

```text
planning_sessions ──(applied_trip_id)──► trips ◄──── trip_members (OWNER / EDITOR / VIEWER)
                                           │
                                           ▼
                                       trip_days ──► trip_items
```

- **Apply Flow**: `POST /api/v1/plan/sessions/{id}/apply` copies a `READY` snapshot (and all days, routes, weather, budget, and per-person items) into a new or existing trip in one database transaction. Duplicate applies of the same snapshot version return `409 already_applied`, and overlapping existing days return `409 day_conflict` with `conflicting_days` until confirmed with `replace_days`.
- **Trips API & Pages**: `/api/v1/trips/*` enforces membership/role checks via `app/services/trips/access.py` (`get_trip_for`), filters `GET /trips` by `when=upcoming|past|undated|all` (using today's calendar date in `APP_TIMEZONE`, default `Asia/Kolkata`, and inclusive `end_date = start_date + max(num_days - 1, 0)`), supports escaped case-insensitive `q` search on title/destination, returns tab `counts`, `member_count`, `status` (`upcoming`/`ongoing`/`past`/`undated`), and `days_until`, and serializes all API timestamps as UTC (`Z`) via `UtcDatetime`. Trip editing endpoints (`POST/PATCH/DELETE` days & stops, `PUT /days/{id}/order`) validate `base_updated_at` for optimistic concurrency (`409 code="stale"`), keep day numbers and stop positions gapless, and recompute per-day travel times and OSRM road routes on the server with haversine fallback (`trip.budget` is left as-is until W18). These back the `/trips` hub (tabs, search, SVG destination covers, planning chats with rename/delete), `/trips/[tripId]`, and `/dashboard` ("Up next" & "Continue planning").
- **Plan Versions & Chat Edits**: In `READY` state, `POST /api/v1/plan/sessions/{id}/messages` starts a background edit run (`mode="edit"`) that preserves the current snapshot on failure and appends an immutable `planning_versions` row on success (`edit message → runner (edit mode) → new version → website diff → undo`). `GET /versions`, `GET /versions/{n}`, and `POST /undo` power the website's "What changed" banner, stop change badges, undo stack, and **Update trip** re-apply flow.
