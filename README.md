# Weather-Aware Truck Routing

A React + Django app that compares truck routes by forecast weather risk, load weight and travel time.
It samples the forecast at each checkpoint's estimated arrival time, classifies risk using the
assessment's rules, and recommends the safest route.

> Status: in development. See [`docs/PROGRESS.md`](docs/PROGRESS.md).

## Documentation

| Document | Purpose |
|----------|---------|
| [Assessment requirements](docs/ASSESSMENT_REQUIREMENTS.md) | Brief restated with IDs; every ambiguity and the interpretation adopted |
| [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) | Requirement → code → test → status |
| [Architecture](docs/ARCHITECTURE.md) | Layers, pipeline, API contract, forecast matching |
| [API reference](docs/API.md) | Endpoints, validation rules, real response examples, error codes |
| [Assumptions & limitations](docs/ASSUMPTIONS_AND_LIMITATIONS.md) | Provider findings, risks, modelling limits |
| [Implementation plan](docs/IMPLEMENTATION_PLAN.md) | Milestones, time budget, dependencies |

## Stack

- **Backend:** Python 3.12, Django, Django REST Framework, HTTPX. Stateless, with no database.
- **Frontend:** React 19, TypeScript (strict), Vite, Tailwind CSS, TanStack Query, React Hook Form, Zod,
  Leaflet / React Leaflet.
- **Providers:** OpenRouteService (HGV routing and geocoding) and Open-Meteo (hourly forecast).

## Local development

Prerequisites: Python 3.12+ and Node 20+.

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env            # then set ORS_API_KEY (free key: https://openrouteservice.org/dev/#/signup)
set -a; . ./.env; set +a
.venv/bin/python manage.py runserver   # http://127.0.0.1:8000/api/v1/health/
```

### Frontend

```bash
cd frontend
npm ci
npm run dev                      # http://localhost:5173 (proxies /api to :8000)
```

## Quality checks

```bash
# backend
cd backend && .venv/bin/pytest && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy .
# frontend
cd frontend && npm run typecheck && npm run lint && npm test && npm run build
# frontend end-to-end (Playwright; API mocked with recorded responses, no backend or key needed)
cd frontend && npx playwright install chromium && npm run test:e2e
```
