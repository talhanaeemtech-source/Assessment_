# Weather-Aware Truck Routing

Compares truck routes between two places by **forecast weather risk at the time the truck will
actually be there**, adjusted for load weight, and recommends the safest one.

Enter an origin, destination, departure time, load weight and checkpoint interval. The app:

1. fetches up to three genuine heavy-goods-vehicle routes (OpenRouteService `driving-hgv`);
2. places checkpoints every 10, 25 or 50 miles and estimates each checkpoint's arrival time;
3. matches each checkpoint to the hourly forecast (Open-Meteo) for that hour, and classifies wind, rain
   and snow risk with the assessment's thresholds and load-weight rules;
4. sums risk miles per route and recommends a route: routes with any **No Travel** segment are
   ineligible; the rest are ranked by fewest Severe miles → fewest High miles → lowest average risk →
   shortest time;
5. shows routes, checkpoints and a 0–48 h corridor weather heatmap on an interactive map.

> **Live demo:
Hosted application: https://weather-truck-routing-g3hk.netlify.app/
Walkthrough video: https://www.awesomescreenshot.com/video/59056143?key=82ba6cfcc86b61da76919582127532ca

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [API](#api)
- [Local development](#local-development)
- [Environment variables](#environment-variables)
- [Testing](#testing)
- [Deployment](#deployment)
- [Known limitations](#known-limitations)
- [Project documentation](#project-documentation)

## Features

- **Trip form:** place search (geocoded, must be picked from the list), departure with explicit
  timezone, load weight (up to 200,000 lb), checkpoint interval (10/25/50 mi), validated in the
  browser and on the server.
- **Route comparison:** distance, duration, worst level, average risk, risk-mile breakdown, eligibility,
  recommendation with its deciding reason and cautions; an honest route count when fewer than three
  distinct routes exist.
- **Map:** every route the provider returned, the recommended route labelled, card ↔ map selection in
  both directions, checkpoint markers whose size and outline (not just colour) show risk, and popups
  with distance, ETA, forecast values and per-hazard risk.
- **Heatmap:** corridor forecast for any hour 0–48 h after departure. The slider filters data already
  loaded; it never triggers another request.
- **Honest data:** missing forecasts are **Unknown** (hollow, dashed, "no data, not safe"), never Low.
  Provider warnings and partial results are always shown.
- **Accessible and responsive:** keyboard-operable throughout, screen-reader announcements for map
  changes, clean WCAG 2.1 A/AA automated scan, layouts from 320 px phones to wide desktops.

### Risk rules (from the brief)

| Hazard | Low | Moderate | High | Severe | No Travel |
|--------|-----|----------|------|--------|-----------|
| Wind (mph, sustained) | < 25 | 25–34 | 35–44 | 45–54 | ≥ 55 |
| Rain (in/h) | < 0.10 | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | > 1.00 |
| Snow (in/h) | < 0.5 | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | > 3.0 |

Load rules: 45–54 mph with > 30,000 lb → **No Travel**; 35–44 mph with > 40,000 lb → **Severe**.
How each band edge is interpreted is traced to the brief in
[ASSESSMENT_REQUIREMENTS.md](docs/ASSESSMENT_REQUIREMENTS.md).

## Architecture

A stateless modular monolith: a Django REST API and a React single-page app. No database, sessions or
accounts. Every analysis is computed in memory within one request.

```text
React SPA (Netlify)                         Django API (Render)
  TripForm ─► POST /api/v1/trips/analyze/ ─►  api/        validation, response contract
  RouteCards ◄─┐                              services/   analysis orchestration
  Leaflet map ◄┼─ analysis result (JSON)      domain/     pure Python: thresholds, risk, checkpoints,
  Heatmap + slider (local filtering only)                 ETAs, risk miles, ranking
                                              providers/  OpenRouteService (routing, geocoding),
                                                          Open-Meteo (forecast)
```

- **All risk classification and ranking happen in the backend** `domain/` layer, which has no Django
  or HTTP imports and is unit-tested directly. The frontend only displays what the API returns.
- The ORS API key lives only in the backend's environment. The browser never sees it.
- Route alternatives: ORS native alternatives for trips ≤ 100 km (the provider's limit); for longer
  trips, the primary route plus up to two real routes forced through left/right via points, each
  validated (detour ≤ 1.5×, < 85% overlap). Routes are never fabricated.

Details: [ARCHITECTURE.md](docs/ARCHITECTURE.md) (layers, pipeline, forecast matching, frontend layout).

**Stack:** Python 3.12, Django 6, Django REST Framework, HTTPX, gunicorn · React 19, TypeScript
(strict), Vite, Tailwind CSS, TanStack Query, React Hook Form + Zod, Leaflet / React Leaflet ·
pytest, ruff, mypy (strict), Vitest, Testing Library, Playwright, axe-core.

## API

Base path `/api/v1`. JSON only. Full reference with real responses and error codes:
[docs/API.md](docs/API.md).

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/health/` | Liveness check |
| `GET` | `/geocoding/search/?q=<text>` | Place suggestions (US and Canada) |
| `POST` | `/trips/analyze/` | Routes, checkpoints, risk, recommendation and heatmap |

```json
POST /api/v1/trips/analyze/
{
  "origin": { "lat": 41.8781, "lon": -87.6298, "label": "Chicago, IL, USA" },
  "destination": { "lat": 39.7392, "lon": -104.9903, "label": "Denver, CO, USA" },
  "departure_time": "2026-12-06T08:00:00-06:00",
  "load_weight_lb": 42000,
  "checkpoint_interval_miles": 25
}
```

Errors use one envelope, `{"error": {"code", "message", "details"}, "request_id"}`, and every response
carries an `X-Request-ID` header. Requests are rate-limited per client (analysis: 10/min by default).

## Local development

Prerequisites: Python 3.12+, Node 20.19+ (22 recommended), and a free OpenRouteService key
([sign up](https://openrouteservice.org/dev/#/signup)).

### Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env                 # then set ORS_API_KEY in .env (never commit .env)
set -a; . ./.env; set +a
.venv/bin/python manage.py runserver # http://127.0.0.1:8000/api/v1/health/
```

### Frontend

```bash
cd frontend
npm ci
npm run dev                          # http://localhost:5173 (proxies /api to :8000)
```

## Environment variables

Secrets are only ever environment variables. `backend/.env` is git-ignored; the `.env.example` files
hold placeholders only.

### Backend (`backend/.env` locally, Render dashboard in production)

| Variable | Required | Default | Notes |
|----------|----------|---------|-------|
| `ORS_API_KEY` | **yes** | — | **Secret.** OpenRouteService key; sent only in a request header to ORS, never logged. |
| `DJANGO_SECRET_KEY` | in production | dev-only key when `DJANGO_DEBUG=true` | **Secret.** Startup fails without it in production. Render generates it. |
| `DJANGO_DEBUG` | no | `false` | `true` only for local development. |
| `CORS_ALLOWED_ORIGINS` | in production | localhost:5173 in debug | Comma-separated **exact** origins, e.g. `https://your-site.netlify.app`. Wildcards, paths and plain `http` are rejected at startup in production. |
| `DJANGO_ALLOWED_HOSTS` | no | localhost in debug | Extra hostnames (custom domains). Render's own hostname is added automatically from `RENDER_EXTERNAL_HOSTNAME`. |
| `ORS_BASE_URL` | no | `https://api.heigit.org` | ORS moved here from api.openrouteservice.org on 2026-11-24. |
| `OPEN_METEO_BASE_URL` | no | `https://api.open-meteo.com` | |
| `GEOCODING_COUNTRIES` | no | `US,CA` | Place-search country filter. |
| `HTTP_CONNECT_TIMEOUT_SECONDS` / `HTTP_READ_TIMEOUT_SECONDS` | no | `5` / `20` | Provider timeouts. |
| `THROTTLE_ANALYSIS` / `THROTTLE_GEOCODING` / `THROTTLE_ANON` | no | `10/minute` / `60/minute` / `120/minute` | Per-client rate limits. |
| `DJANGO_SECURE_SSL_REDIRECT` | no | `true` in production | |
| `LOG_LEVEL` | no | `INFO` | |

### Frontend (`frontend/.env.local` locally, Netlify UI in production)

| Variable | Required | Notes |
|----------|----------|-------|
| `VITE_API_BASE_URL` | in production | Public URL of the API including `/api/v1`, e.g. `https://weather-routing-api.onrender.com/api/v1`. Not a secret: it is compiled into the bundle. Leave unset locally (Vite proxies `/api`). |

## Testing

```bash
# Backend: 255 tests (domain, providers with mocked HTTP, API, CORS), lint, format, strict typing
cd backend && .venv/bin/pytest && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy .

# Frontend: unit/component tests, strict type check (app + e2e), lint, production build
cd frontend && npm test && npm run typecheck && npm run lint && npm run build

# Frontend end-to-end: Playwright on desktop and a touch phone, against the production build
cd frontend && npx playwright install chromium && npm run test:e2e
```

- **Domain:** every threshold edge and load rule, missing-data policy, checkpoint placement, ETAs,
  forecast-hour matching, risk-mile reconciliation, ranking and eligibility.
- **Providers:** mocked HTTP (no network): retries, timeouts, error mapping, via-point validation,
  unit checks, partial weather failures.
- **E2E (26 tests):** the API is mocked at the network layer with **real responses recorded from this
  backend** (3-, 2- and 1-route trips) plus derived no-safe-route and missing-weather cases. Covers
  the full journey, card ↔ map sync (click and tap), checkpoint popups, the heatmap slider making no
  requests, keyboard-only use, an axe WCAG 2.1 A/AA scan and a 320–1920 px layout sweep. Any console
  error fails a test. Test data lives in `frontend/e2e/fixtures` and is never part of the app bundle.

## Deployment

Backend on **Render** (free web service, from [`render.yaml`](render.yaml)); frontend on **Netlify**
(from [`netlify.toml`](netlify.toml)). Both deploy from the GitHub repository.

1. **Push to GitHub.** Create an empty repository, then `git remote add origin <url>` and
   `git push -u origin main`.
2. **Render (API).** Dashboard → **New → Blueprint** → select the repository; Render reads
   `render.yaml`. When prompted, enter:
   - `ORS_API_KEY`: your OpenRouteService key;
   - `CORS_ALLOWED_ORIGINS`: a temporary valid origin such as `https://example.netlify.app`
     (updated in step 4).

   `DJANGO_SECRET_KEY` is generated by Render; `DJANGO_DEBUG=false` comes from the blueprint. After
   the deploy, `https://<service>.onrender.com/api/v1/health/` should return `{"status":"ok"}`.
3. **Netlify (frontend).** **Add new site → Import an existing project** → GitHub → the repository.
   Netlify reads `netlify.toml` (base `frontend`, command `npm run build`, publish `dist`, Node 22).
   Under **Site configuration → Environment variables** add
   `VITE_API_BASE_URL = https://<service>.onrender.com/api/v1`, then **Deploys → Trigger deploy**.
4. **Connect them.** In Render → the service → **Environment**, set
   `CORS_ALLOWED_ORIGINS = https://<your-site>.netlify.app` (exact, no trailing slash) and save;
   Render redeploys.
5. **Verify.** Open the Netlify URL, run a trip, and check the browser console is clean.

`netlify.toml` also sets a Content-Security-Policy that only allows API calls to `*.onrender.com` and
map tiles from OpenStreetMap; if the API moves elsewhere, update `connect-src`. Netlify deploy
previews use different origins and are intentionally **not** allowed by CORS.

## Known limitations

- **Free hosting:** Render's free service sleeps after ~15 minutes idle; the first request after that
  can take 30–60 s.
- **ETAs** are proportional to distance over the provider's total duration: no traffic, stops or
  Hours-of-Service breaks.
- **Forecast, not observation:** values are for the model grid cell nearest each checkpoint. Risk is
  applied to the distance each checkpoint represents; changes between checkpoints are not captured
  (a smaller interval gives finer resolution).
- **Not classified:** gusts and temperature are shown, but the brief gives no rule for them, so
  freezing rain and ice are not assessed.
- **Routing:** HGV profile without vehicle dimensions, hazmat or permits. Where the road network offers
  no distinct alternative (e.g. Los Angeles → Phoenix), fewer than three routes are shown, never
  invented ones.
- **Heatmap** is coarse (corridor points snapped to ~7 mi) and shows every location at the same hour,
  so it can differ from checkpoint colours, which use each checkpoint's ETA.
- **Map tiles** come from the public OpenStreetMap server, which suits a low-traffic demo, not
  production traffic.
- **Accessibility:** map lines and markers are not keyboard-focusable; the route cards and checkpoint
  table provide the same functions. Not yet tested with a physical screen reader.
- **Quotas:** the ORS free tier allows 2,000 requests/day; each analysis uses up to 3–5 routing calls.
  Rate limits are kept per server process.

More detail, including provider findings and risks:
[ASSUMPTIONS_AND_LIMITATIONS.md](docs/ASSUMPTIONS_AND_LIMITATIONS.md).

## Project documentation

| Document | Purpose |
|----------|---------|
| [Assessment requirements](docs/ASSESSMENT_REQUIREMENTS.md) | Brief restated with IDs; every ambiguity and the interpretation adopted |
| [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) | Requirement → code → test → status |
| [Architecture](docs/ARCHITECTURE.md) | Layers, pipeline, API contract, forecast matching |
| [API reference](docs/API.md) | Endpoints, validation rules, real response examples, error codes |
| [Assumptions & limitations](docs/ASSUMPTIONS_AND_LIMITATIONS.md) | Provider findings, risks, modelling limits |
| [Implementation plan](docs/IMPLEMENTATION_PLAN.md) | Decisions, milestones, time budget |
| [Progress log](docs/PROGRESS.md) | Time spent per milestone and verification results |
| [Loom outline](docs/LOOM_OUTLINE.md) | Walkthrough script for the video |
