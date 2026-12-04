# Implementation Plan

Budget: **16 working hours** (hard). Priorities follow the evaluation weights: logic 40%, UI/map 40%,
code 15%, docs 5%.

## Decisions (approved 2026-12-05)

| # | Decision | Outcome |
|---|----------|---------|
| OD-1 | Alternatives for trips > 100 km | ORS `driving-hgv` native alternatives ≤ 100 km; otherwise via-point alternatives (ASSUMPTIONS §2). |
| OD-2 | No Travel in ranking | Not a ranking criterion. No Travel routes are ineligible; eligible routes follow RK-1..4 exactly; `no_safe_route` if none qualify. |
| OD-3 | Missing weather | Stays Unknown; visible on checkpoints, route summary and recommendation. |
| OD-4 | Threshold edges | Half-open interpretation, each boundary traced to the PDF wording (A-1). |
| OD-5 | Slider | Hours after departure, 0–48; fetched once, filtered on the client. |

## Milestones

| M | Scope | Est. | Exit criteria |
|---|-------|------|---------------|
| M0 | Read brief; requirements, traceability, architecture, risks, plan | 0.75 h | Docs committed |
| M1 | Foundation: Django/DRF skeleton (env settings, health endpoint, error envelope, request ID, CORS, throttling), pytest + ruff + mypy; Vite/React/TS strict + Tailwind, Vitest, ESLint; `.gitignore`, `.env.example`, README skeleton | 1.5 h | `pytest`, `ruff`, `mypy`, `tsc`, `vitest`, `eslint`, `vite build` all pass |
| M2 | Domain core (pure Python): enums, thresholds, risk engine + load rules, geo, checkpoints + midpoint miles, ETA, forecast slot matching, summaries, ranking + recommendation | 2.5 h | Every boundary tested; reconciliation tests; ranking determinism tests |
| M3 | Providers: ORS directions (+ OD-1 strategy), ORS geocoding, Open-Meteo batch client; HTTPX timeouts/retry; respx tests for success, timeout, 429, malformed, partial | 2 h | Provider tests green, with no network access in tests |
| M4 | Analysis service + corridor sampling + `POST /trips/analyze`, `GET /geocoding/search`; API tests; manual smoke test against real providers | 1.5 h | Real analysis of e.g. Chicago → Denver succeeds locally |
| M5 | Frontend: API client, Zod schemas, TripForm + autocomplete, loading/error states, route comparison + recommendation | 2 h | Form → real results rendered; Vitest for form + states. **Done 1.75 h** (`@playwright/test` installed early for a live UI check; E2E suite still M7) |
| M6 | Map: routes, selection sync, checkpoints + detail panel, legend; heatmap layer + 0–48 h slider (canvas, style-only updates) | 3 h | Smooth slider with hundreds of points; selection sync. **Done 1.75 h** (SVG renderer: ~190 cells update smoothly, canvas not needed) |
| M7 | Playwright E2E (mocked API), responsive pass, accessibility (labels, non-colour cues) | 1.25 h | E2E green on desktop + mobile viewport. **Done 1.25 h** (26 E2E incl. axe scan; `@axe-core/playwright` added as a dev dependency) |
| M8 | Deploy (Render + static host), production config, README, final docs, submission checklist, Loom outline | 1.5 h | Public URL verified end-to-end. **Prep done 0.75 h** (Render + Netlify config, README, Loom outline); deployment pending account setup |
| | **Total** | **16 h** | |

Cut list if time runs short, in this order: per-hazard heatmap toggles → mobile polish beyond
"not broken" → Playwright mobile project → corridor lateral offsets (heatmap along routes only).
Never cut: correct risk/ranking, ETA matching, slider, tests of the domain core.

## Dependencies

### Backend (`requirements.txt`, pinned)
| Package | Why |
|---------|-----|
| Django, djangorestframework | Required stack, API layer |
| django-cors-headers | Explicit CORS for the separately hosted SPA |
| httpx | Timeouts, connection pooling, testable with respx |
| gunicorn | Production WSGI server (JSON-only API, so no static-file middleware is needed) |
| *(dev)* pytest, pytest-django, respx, ruff, mypy, django-stubs, djangorestframework-stubs | Tests, lint, types (the clock is injected, so no time-freezing library) |

Pydantic is not used: domain models are frozen `dataclasses`, and DRF serializers validate at the edge.
Adding Pydantic would duplicate validation.

### Frontend
| Package | Why |
|---------|-----|
| react, react-dom, vite, typescript | Required stack |
| @tanstack/react-query | Server state, request lifecycle |
| react-hook-form, zod, @hookform/resolvers | Form state + one schema for validation and types |
| leaflet, react-leaflet | Map (decided) |
| tailwindcss, shadcn/ui primitives (Radix: slider, select, popover), lucide-react, clsx, tailwind-merge, class-variance-authority | UI |
| *(dev)* vitest, @testing-library/react, @testing-library/user-event, @testing-library/jest-dom, jsdom, @playwright/test, oxlint | Tests and lint (oxlint is the Vite template default: one fast dependency instead of the ESLint toolchain) |

No heatmap plugin: `leaflet.heat` renders point **density**, not a forecast **value**, which would
misrepresent the risk levels. Risk cells are drawn as colour-coded canvas markers instead.
