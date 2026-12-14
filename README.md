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
