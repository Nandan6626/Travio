# Travio Architecture

Travio is an AI travel planner composed of two separate applications that communicate over HTTP/JSON:

```text
+-----------+       HTTP / JSON       +-------------------+
|  Browser  | <---------------------> |  Next.js Website  |
|  (User)   |                         |      (web/)       |
+-----------+                         +-------------------+
      |                                         |
      | Supabase Auth (login / signup)          | REST API (/api/v1/*)
      v                                         | Authorization: Bearer <JWT>
+---------------+   session cookie   +----------+--------+       Async SQLAlchemy 2       +--------------------+
| Supabase Auth | -----------------> |  Next.js proxy.js | <---> |   FastAPI API     | <--> | PostgreSQL         |
+---------------+                    |   & Server Comps  |       |    (backend/)     |      | (Supabase / SQLite)|
      ^                              +-------------------+       +-------------------+      +--------------------+
      |                                                                    |
      +-------------------- JWKS public key check -------------------------+
                        (Planned in later stages: LangGraph AI agents,
                         Geoapify / OSRM / Open-Meteo / Duffel)
```

## Web Application (`web/`)

The frontend is a Next.js App Router application written in JavaScript and JSX with Tailwind CSS v4 and Cache Components enabled. It renders the user interface, manages client-side theme and interactive state, and handles Supabase authentication (`@supabase/ssr`) via `web/lib/supabase/` (`client.js`, `server.js`, `proxy.js`). `web/proxy.js` refreshes session cookies and protects app routes using `supabase.auth.getClaims()`, redirecting unauthenticated visitors to `/login?next=<safe path>`. Protected server components render cookie-reading and API-calling logic inside `<Suspense>` boundaries.

Authenticated routes under `web/app/(app)/` share `AppShell` (`components/shell/AppShell.jsx`), which provides a `240px` desktop sidebar (`lg+`), a `72px` tablet icon rail (`md`), a 5-item mobile bottom navigation bar (`< md`), a sticky `TopBar`, and `UserMenu`. To keep Cache Components and instant navigation green without disabling config flags, `ActiveMarker` (`usePathname()`) sits inside a `<Suspense fallback={null}>` inside each `NavLink` (so links always render immediately), and `UserMenu` (reading `getClaims()` and `getMeServer()` after `await connection()`) sits inside `<Suspense fallback={<AvatarSkeleton />}>`.

All API communication goes through `web/lib/api/`:
- `core.js` + `errors.js`: shared `fetch` wrapper with `NEXT_PUBLIC_API_URL`, `AbortController` timeouts, `ApiError`, and `toFriendlyMessage()`.
- `client.js` (`apiFetch`): attaches the Supabase access token in the browser, refreshes and retries once on `401`, and redirects to `/login?next=...` on persistent `401`.
- `server.js` (`apiFetchServer`, `server-only`): verifies `getClaims()` before forwarding the access token from Server Components (such as `/dashboard` and `/profile`).

## Backend Application (`backend/`)

The backend is a Python FastAPI service structured around versioned API routes under `/api/v1`. Configuration is loaded via `pydantic-settings` from `backend/.env` with safe development defaults (`LOG_LEVEL`, `CORS_ORIGINS`), and CORS explicitly allows `Authorization`, `Content-Type`, and `X-Request-ID` from configured website origins (`allow_credentials=False`). `RequestIdMiddleware` attaches a validated or generated `X-Request-ID` to every request/response and logging context (`app/core/logging.py`), while `app/core/errors.py` formats structured `422` validation errors and safe `500` responses with `request_id` and no stack trace leakage. The FastAPI `lifespan` handler disposes the async SQLAlchemy connection pool cleanly on shutdown.

## Authentication & Authorization (`backend/app/core/security.py` & `app/api/deps.py`)

- **Login Flow**: Browser → Supabase Auth → session cookie → `web/proxy.js` (`getClaims()`) → backend API calls with `Authorization: Bearer <token>` → JWKS check.
- **JWT Verification (`app/core/security.py`)**: Inspects the JWT header algorithm without trusting `"none"`, fetches the matching public key by `kid` from Supabase's cached JWKS (`SUPABASE_URL/auth/v1/.well-known/jwks.json`) for `ES256`/`RS256` (or `SUPABASE_JWT_SECRET` for legacy `HS256` only when configured), and validates `exp`, `sub`, `aud`, and `iss`.
- **Dependencies (`app/api/deps.py`)**: `get_current_claims` enforces Bearer authentication (returning `401 {"detail": "Not authenticated"}` without leaking failure reasons). `get_current_profile` loads the matching `profiles` row by `sub` UUID and creates it on first request (handling concurrent first-request races cleanly).
- **Endpoints (`app/api/v1/me.py`)**: `GET /api/v1/me` and `PATCH /api/v1/me` read and update allowed profile fields (`display_name`, `home_city`, `currency`).

## Place Search (`backend/app/services/` & `app/api/v1/places.py`)

```text
/explore → web/lib/api/places.js → GET /api/v1/places/* → SlidingWindowLimiter → GeoapifyClient (TTLCache) → Geoapify API
```

- **Geoapify Adapter (`app/services/geoapify.py`)**: Uses a single shared `httpx.AsyncClient` managed in FastAPI's `lifespan` (`app.state.geoapify_http_client`) and injected via `get_geoapify_client`. Handles city geocoding (`geocode_city`), category place search (`search_places`), and place details (`place_details`), translating upstream timeouts, HTTP errors, and rejected keys into generic `503` responses without logging or returning the `GEOAPIFY_API_KEY`.
- **Caching & Rate Limiting (`app/services/cache.py`, `rate_limit.py`)**: `TTLCache` caches city lookups (24h default) and search/detail responses (15m default) with LRU eviction; `SlidingWindowLimiter` enforces per-user per-minute search limits (`429` with `Retry-After`).

## Database Layer (`backend/app/db/` & `backend/app/models/`)

- **Engine & Sessions (`app/db/session.py`)**: Creates the async SQLAlchemy 2 engine from `settings.database_url` (normalizing `postgres://` and `postgresql://` to `postgresql+asyncpg://`) and exposes the `get_db` dependency, which yields one `AsyncSession` per request, rolls back on errors, and always closes.
- **Base & Naming (`app/db/base.py`)**: Defines `Base` with consistent constraint naming conventions (`NAMING`) and `TimestampMixin` (`created_at`, `updated_at`).
- **Migrations (`backend/alembic/`)**: Configured with Alembic's async template reading `settings.database_url`, importing `app.models` for autogeneration.
- **Tables**:
  - `profiles` (`app/models/profile.py`): One row per user (`id` `Uuid` primary key matching the Supabase Auth user id, indexed unique `email`, optional `display_name`, `avatar_url`, `home_city`, `currency` defaulting to `"INR"`, and timestamps). Row Level Security is enabled on PostgreSQL with no public policies so Supabase's Data API cannot read or write rows directly.
- **Health Checks**: `GET /api/v1/health` reports service liveness (`200`), and `GET /api/v1/health/db` runs `SELECT 1` (`200 {"database": "ok"}` or `503 {"database": "unavailable"}` without exposing connection details).
