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
