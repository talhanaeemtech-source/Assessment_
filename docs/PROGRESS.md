# Progress Log

Budget: 16 h. Times are estimates of focused working time.

| Date | Milestone | Time | Notes |
|------|-----------|------|-------|
| 2026-12-05 | M0 Requirements & planning | 0.75 h | Brief read in full (2 pages). Requirements, traceability, architecture, risks and plan written. Found the ORS 100 km alternative-route cap (OD-1). Confirmed Open-Meteo multi-location batching and inch units with a live call. |
| 2026-12-05 | M1 Foundation | 1.25 h | Django/DRF stateless skeleton: env settings, health endpoint, request-ID middleware, JSON error envelope, CORS allow-list, throttling, production security settings. Vite/React 19/TS strict, Tailwind v4, TanStack Query, API client with runtime schema validation, health ping. WhiteNoise dropped (JSON-only API); oxlint used instead of ESLint (template default, one dependency). Checks: pytest 5/5, ruff, ruff format, mypy strict, `check --deploy`, tsc, oxlint, vitest 9/9, vite build: all pass. |

| 2026-12-05 | M2 Domain core | 1.5 h | Pure-Python domain: centralized thresholds (half-open bands), risk engine + load rules + missing-data policy, haversine geo, checkpoint placement scaled to provider distance with midpoint-attributed segment miles, proportional UTC ETA, forecast slot matching (ceil for accumulations, round for instantaneous values), risk-mile summary with reconciliation guard, lexicographic ranking + recommendation with reasons. 130 unit tests; 9/9 mutants on boundaries/rules/ranking caught. ruff, format, mypy strict: pass. |

| 2026-12-05 | Decisions OD-1..5 | 0.25 h | Ranking reworked: No Travel → ineligible (not a criterion); eligible routes follow RK-1..4 exactly. Boundary-to-PDF traceability table, route method and missing-data visibility documented. |
| 2026-12-05 | M3 Providers | 1.5 h | Shared HTTPX layer (timeouts, one retry on 502/503/504 or transport errors, typed error mapping, key in header only). ORS `driving-hgv`: native alternatives ≤100 km with fallback on rejection; otherwise primary + left/right via points (`continue_straight`), each validated (geometry, >0 distance/duration, ≤1.5× detour, <85% overlap). Via failures are soft. ORS autocomplete geocoder. Open-Meteo batches of 100, unit verification, nulls preserved, failed batches → Unknown with a warning. 49 provider tests (respx, no network); 5/5 safeguard mutants caught. Totals: 183 tests, ruff, mypy strict: pass. |

| 2026-12-05 | M3 live verification | 0.75 h | Key moved from tracked `.env.example` to git-ignored `.env` (never committed). Found `api.openrouteservice.org` retired (410) → migrated to `api.heigit.org` paths; fixed 406 by accepting `application/geo+json`. Removed `continue_straight` (34 s → 0.4 s per via request). Added halved-offset retry for unroutable via points. Live: geocoding OK; Chicago→Denver 3 routes in 1.5 s; Dallas→Atlanta 2; LA→Phoenix 1 (desert, documented); Open-Meteo 42 locations × 70 h in 2 s; ORS codes 2004/2010 confirmed. 185 tests, ruff, mypy: pass. |

| 2026-12-05 | M4 Analysis service + API | 1.5 h | Secrets re-verified (key only in ignored `.env`; 0 hits in tracked files/history). `TripAnalysisService` (injected providers): checkpoints/ETAs on full geometry → snapped, de-duplicated weather locations (cap 400, corridor thinned first, else 422) → one Open-Meteo fetch covering ETAs + 48 h → matching/risk/summary/ranking → heatmap frames (49 × points, integer codes). `POST /trips/analyze/` (validation incl. tz-required departure, window, weight, interval, origin≠destination), `GET /geocoding/search/`, scoped throttles, display geometry simplified (RDP, ~5000 → ~600 pts). Live: Chicago→Denver 3 routes in 3.1 s / 134 KB (22 KB gzip); LA→Phoenix 1 route + warnings in 2.1 s. Fixed after live review: calm `driving_hazard` → null, ETA to whole seconds, single-route wording. 238 tests, ruff, mypy: pass. `docs/API.md` from real responses. |

**Used:** 7.5 h · **Remaining:** 8.5 h

## Blockers / pending decisions
- OD-1..OD-5 approved 2026-12-05 (see IMPLEMENTATION_PLAN.md §Decisions). Ranking changed: No Travel → ineligible, not a criterion.
- ORS key configured in `backend/.env`; live calls verified.
