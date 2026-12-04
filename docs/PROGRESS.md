# Progress Log

Budget: 16 h. Times are estimates of focused working time.

| Date | Milestone | Time | Notes |
|------|-----------|------|-------|
| 2026-12-05 | M0 Requirements & planning | 0.75 h | Brief read in full (2 pages). Requirements, traceability, architecture, risks and plan written. Found the ORS 100 km alternative-route cap (OD-1). Confirmed Open-Meteo multi-location batching and inch units with a live call. |

| 2026-12-05 | M1 Foundation | 1.25 h | Django/DRF stateless skeleton: env settings, health endpoint, request-ID middleware, JSON error envelope, CORS allow-list, throttling, production security settings. Vite/React 19/TS strict, Tailwind v4, TanStack Query, API client with runtime schema validation, health ping. WhiteNoise dropped (JSON-only API); oxlint used instead of ESLint (template default, one dependency). Checks: pytest 5/5, ruff, ruff format, mypy strict, `check --deploy`, tsc, oxlint, vitest 9/9, vite build: all pass. |

**Used:** 2.0 h · **Remaining:** 14.0 h

## Blockers / pending decisions
- OD-1: alternative-route strategy for trips >100 km (blocks M3).
- OD-2: No Travel tier in ranking (implemented as recommended; confirm).
- The candidate needs an ORS API key (free sign-up) in `backend/.env` before M4's live smoke test.
