# Requirements Traceability

Status values: `Not started` · `In progress` · `Done` · `Blocked`. IDs refer to
[`ASSESSMENT_REQUIREMENTS.md`](ASSESSMENT_REQUIREMENTS.md). Paths are relative to the repo root.

| ID | Requirement | Implementation | Tests | Status | Open questions |
|----|-------------|----------------|-------|--------|----------------|
| G-1 | React frontend | `frontend/` | `frontend/src/**/*.test.tsx` | In progress | — |
| G-2 | Django backend | `backend/` | `backend/apps/trips/tests/` | In progress | — |
| IN-1/2 | Origin & destination | `backend/apps/trips/api/serializers.py` (backend, done); TripForm (M5) | `backend/apps/trips/tests/api/test_analyze.py` | In progress (backend done) | — |
| IN-3 | Departure date/time | `backend/apps/trips/api/serializers.py::validate_departure_time` (tz required, window A-15) | `backend/apps/trips/tests/api/test_analyze.py` | In progress (backend done) | — |
| IN-4 | Load weight | `backend/apps/trips/api/serializers.py` (0 < w ≤ 200,000) | `backend/apps/trips/tests/api/test_analyze.py` | In progress (backend done) | — |
| FR-1 | 3 route options via routing API | `backend/apps/trips/providers/routing/ors_provider.py`, `backend/apps/trips/domain/route_similarity.py` | `backend/apps/trips/tests/providers/test_ors_routing.py`, `test_route_similarity.py`; live-verified | Done | A-16 |
| FR-2 | Weather every 10/25/50 mi at ETA | `backend/apps/trips/domain/checkpoints.py`, `eta.py`, `forecast.py`, `backend/apps/trips/providers/weather/open_meteo_provider.py`, `backend/apps/trips/services/analysis_service.py` | `backend/apps/trips/tests/unit/test_analysis_service.py::test_checkpoint_weather_is_matched_at_eta_not_departure`, unit + provider tests | Done | — |
| RR-W/R/S | Threshold classification | `backend/apps/trips/domain/thresholds.py`, `risk.py` | `backend/apps/trips/tests/unit/test_risk.py` (every boundary; mutation-checked) | Done | A-1 |
| LR-1..3 | Load rules | `backend/apps/trips/domain/risk.py::apply_load_rules` | `backend/apps/trips/tests/unit/test_risk.py` | Done | A-3 |
| FR-3 | Risk calculation per checkpoint | `backend/apps/trips/domain/risk.py`, `backend/apps/trips/services/analysis_service.py` | `backend/apps/trips/tests/unit/test_risk.py`, `backend/apps/trips/tests/api/test_analyze.py` | Done | A-5, A-6 |
| RK-1..4 | Ranking priorities | `backend/apps/trips/domain/ranking.py` | `backend/apps/trips/tests/unit/test_forecast_summary_ranking.py` | Done | A-7 (No Travel → ineligible, approved), A-8, A-9 |
| FR-4 | Recommend best route | `backend/apps/trips/domain/ranking.py`, exposed in `backend/apps/trips/api/presenters.py` | `test_forecast_summary_ranking.py`, `test_analyze.py` | Done (backend) | — |
| FR-5a | All routes on map | `components/map/RouteLayer.tsx` | `TripMap.test.tsx`, E2E | Not started | — |
| FR-5b | Checkpoints on map | `components/map/CheckpointLayer.tsx` | E2E | Not started | — |
| FR-5c | Risk levels on map | CheckpointLayer + `RiskLegend.tsx` | component tests | Not started | — |
| FR-5d | ETAs on map | `CheckpointPanel.tsx` / marker tooltip | component tests | Not started | — |
| FR-5e | Route summaries | `RouteComparison.tsx`, `RouteCard.tsx` | component tests | Not started | — |
| FR-6 | Corridor heatmap, 0–48 h slider | `backend/apps/trips/services/corridor_service.py`, heatmap frames in `analysis_service.py` (done); `HeatmapLayer.tsx`, `ForecastSlider.tsx` (M6) | `test_analysis_service.py::test_heatmap_*`, E2E (M7) | In progress (backend done) | A-11 |
| — | Health endpoint | `backend/apps/trips/api/views.py::HealthView` | `backend/apps/trips/tests/api/test_health.py` | Done | — |
| D-1 | GitHub repository | repo | — | In progress | Candidate creates the remote |
| D-2 | Hosted application | Render + static host | manual verification | Not started | Candidate account access |
| D-3 | Loom 5–10 min | `docs/LOOM_OUTLINE.md` | — | Not started | Candidate records |
| — | Risk miles + reconciliation | `backend/apps/trips/domain/summary.py` | `backend/apps/trips/tests/unit/test_forecast_summary_ranking.py` | Done | A-10 |
| IN-1/2 (support) | Place search for origin/destination | `backend/apps/trips/providers/geocoding/ors_provider.py` | `backend/apps/trips/tests/providers/test_ors_geocoding.py` | Done (adapter); endpoint in M4 | — |
| — | `POST /api/v1/trips/analyze/`, `GET /api/v1/geocoding/search/` | `backend/apps/trips/api/views.py`, `serializers.py`, `presenters.py`; contract in `docs/API.md` | `backend/apps/trips/tests/api/test_analyze.py` (36 tests) | Done | — |
