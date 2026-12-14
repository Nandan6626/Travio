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
                                      +-------------------+
                                      |   FastAPI API     |
                                      |    (backend/)     |
                                      +-------------------+
                                                |
                        (Planned in later stages: PostgreSQL,
                         Supabase Auth, LangGraph AI agents,
                         Geoapify / OSRM / Open-Meteo / Duffel)
```

## Web Application (`web/`)

The frontend is a Next.js App Router application written in JavaScript and JSX with Tailwind CSS v4. It renders the user interface, manages client-side theme and interactive state, and communicates with the backend exclusively through the FastAPI `/api/v1` endpoints configured via `NEXT_PUBLIC_API_URL`.

## Backend Application (`backend/`)

The backend is a Python FastAPI service structured around versioned API routes under `/api/v1`. Configuration is loaded via `pydantic-settings` from `backend/.env` with safe development defaults, and CORS is restricted to configured frontend origins (such as `http://localhost:3000`). In later stages, it will host database models, JWT verification, LangGraph travel agents, and third-party travel API integrations.
