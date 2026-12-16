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
