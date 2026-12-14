# Travio Architecture

Travio is an AI travel planner composed of two separate applications that communicate over HTTP/JSON:

```text
+-----------+       HTTP / JSON       +-------------------+
|  Browser  | <---------------------> |  Next.js Website  |
|  (User)   |                         |      (web/)       |
+-----------+                         +-------------------+
                                                |
                                    REST API (/api/v1/*)
                                                |
                                                v
                                      +-------------------+       Async SQLAlchemy 2       +--------------------+
                                      |   FastAPI API     | <----------------------------> | PostgreSQL         |
                                      |    (backend/)     |         (asyncpg / RLS)        | (Supabase / SQLite)|
                                      +-------------------+                                +--------------------+
                                                |
                        (Planned in later stages: Supabase Auth,
                         LangGraph AI agents, Geoapify / OSRM /
                         Open-Meteo / Duffel)
```

## Web Application (`web/`)

The frontend is a Next.js App Router application written in JavaScript and JSX with Tailwind CSS v4. It renders the user interface, manages client-side theme and interactive state, and communicates with the backend exclusively through the FastAPI `/api/v1` endpoints configured via `NEXT_PUBLIC_API_URL`.

## Backend Application (`backend/`)

The backend is a Python FastAPI service structured around versioned API routes under `/api/v1`. Configuration is loaded via `pydantic-settings` from `backend/.env` with safe development defaults, and CORS is restricted to configured frontend origins (such as `http://localhost:3000`). The FastAPI `lifespan` handler disposes the async SQLAlchemy connection pool cleanly on shutdown.

## Database Layer (`backend/app/db/` & `backend/app/models/`)

- **Engine & Sessions (`app/db/session.py`)**: Creates the async SQLAlchemy 2 engine from `settings.database_url` (normalizing `postgres://` and `postgresql://` to `postgresql+asyncpg://`) and exposes the `get_db` dependency, which yields one `AsyncSession` per request, rolls back on errors, and always closes.
- **Base & Naming (`app/db/base.py`)**: Defines `Base` with consistent constraint naming conventions (`NAMING`) and `TimestampMixin` (`created_at`, `updated_at`).
- **Migrations (`backend/alembic/`)**: Configured with Alembic's async template reading `settings.database_url`, importing `app.models` for autogeneration.
- **Tables**:
  - `profiles` (`app/models/profile.py`): One row per user (`id` `Uuid` primary key matching the future Supabase Auth user id, indexed unique `email`, optional `display_name`, `avatar_url`, `home_city`, `currency` defaulting to `"INR"`, and timestamps). Row Level Security is enabled on PostgreSQL with no public policies so Supabase's Data API cannot read or write rows directly.
- **Health Checks**: `GET /api/v1/health` reports service liveness (`200`), and `GET /api/v1/health/db` runs `SELECT 1` (`200 {"database": "ok"}` or `503 {"database": "unavailable"}` without exposing connection details).
