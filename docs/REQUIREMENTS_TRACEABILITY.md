# Requirements Traceability

Status values: `Not started` · `In progress` · `Done` · `Blocked`. IDs refer to
[`ASSESSMENT_REQUIREMENTS.md`](ASSESSMENT_REQUIREMENTS.md). Paths are relative to the repo root.

| ID | Requirement | Implementation | Tests | Status | Open questions |
|----|-------------|----------------|-------|--------|----------------|
| G-1 | React frontend | `frontend/` | `frontend/src/**/*.test.tsx`, `frontend/e2e/*.spec.ts` | Done (deployment in M8) | — |
| G-2 | Django backend | `backend/` | `backend/apps/trips/tests/` | Done (deployment in M8) | — |
| IN-1/2 | Origin & destination | `backend/apps/trips/api/serializers.py` (backend, done); `frontend/src/features/trip-analysis/components/TripForm.tsx`, `PlaceAutocomplete.tsx` | `test_analyze.py`, `TripAnalysisPage.test.tsx`, `PlaceAutocomplete.test.tsx` | Done | — |
| IN-3 | Departure date/time | `backend/apps/trips/api/serializers.py::validate_departure_time` (tz required, window A-15); `TripForm.tsx` + `utils/datetime.ts` (local time → explicit offset) | `test_analyze.py`, `utils.test.ts` | Done | — |
| IN-4 | Load weight | `backend/apps/trips/api/serializers.py` (0 < w ≤ 200,000); `schemas/trip-form.ts` | `test_analyze.py`, `TripAnalysisPage.test.tsx` | Done | — |
| FR-1 | 3 route options via routing API | `backend/apps/trips/providers/routing/ors_provider.py`, `backend/apps/trips/domain/route_similarity.py` | `backend/apps/trips/tests/providers/test_ors_routing.py`, `test_route_similarity.py`; live-verified | Done | A-16 |
| FR-2 | Weather every 10/25/50 mi at ETA | `backend/apps/trips/domain/checkpoints.py`, `eta.py`, `forecast.py`, `backend/apps/trips/providers/weather/open_meteo_provider.py`, `backend/apps/trips/services/analysis_service.py` | `backend/apps/trips/tests/unit/test_analysis_service.py::test_checkpoint_weather_is_matched_at_eta_not_departure`, unit + provider tests | Done | — |
| RR-W/R/S | Threshold classification | `backend/apps/trips/domain/thresholds.py`, `risk.py` | `backend/apps/trips/tests/unit/test_risk.py` (every boundary; mutation-checked) | Done | A-1 |
| LR-1..3 | Load rules | `backend/apps/trips/domain/risk.py::apply_load_rules` | `backend/apps/trips/tests/unit/test_risk.py` | Done | A-3 |
| FR-3 | Risk calculation per checkpoint | `backend/apps/trips/domain/risk.py`, `backend/apps/trips/services/analysis_service.py` | `backend/apps/trips/tests/unit/test_risk.py`, `backend/apps/trips/tests/api/test_analyze.py` | Done | A-5, A-6 |
| RK-1..4 | Ranking priorities | `backend/apps/trips/domain/ranking.py` | `backend/apps/trips/tests/unit/test_forecast_summary_ranking.py` | Done | A-7 (No Travel → ineligible, approved), A-8, A-9 |
| FR-4 | Recommend best route | `backend/apps/trips/domain/ranking.py`, exposed in `backend/apps/trips/api/presenters.py`; shown by `RecommendationBanner.tsx` | `test_forecast_summary_ranking.py`, `test_analyze.py`, `Results.test.tsx` | Done | — |
| FR-5a | All routes on map | `frontend/src/features/trip-analysis/components/map/TripMap.tsx` (`RouteLine`), `utils/map.ts::routeStyle` | `TripAnalysisPage.test.tsx` (selection sync), `map.test.ts`, `e2e/trip-analysis.spec.ts` | Done | — |
| FR-5b | Checkpoints on map | `frontend/src/features/trip-analysis/components/map/TripMap.tsx` (`CheckpointMarkers`), `CheckpointTable.tsx` | `MapDetails.test.tsx`, `TripAnalysisPage.test.tsx`, live walkthrough | Done | — |
| FR-5c | Risk levels on map | `utils/map.ts::checkpointMarkerStyle`, `frontend/src/features/trip-analysis/components/RiskLegend.tsx` | `map.test.ts`, `MapDetails.test.tsx` | Done | — |
| FR-5d | ETAs on map | `frontend/src/features/trip-analysis/components/CheckpointDetails.tsx` (popup), `CheckpointTable.tsx` | `MapDetails.test.tsx` | Done | — |
| FR-5e | Route summaries | `frontend/src/features/trip-analysis/components/RouteComparison.tsx`, `RouteCard.tsx`, `RiskMilesBar.tsx` | `Results.test.tsx` | Done | — |
| FR-6 | Corridor heatmap, 0–48 h slider | `backend/apps/trips/services/corridor_service.py`, heatmap frames in `analysis_service.py` (done); `map/TripMap.tsx` (`HeatmapLayer`), `ForecastSlider.tsx`, `MapPanel.tsx`, `utils/map.ts::heatmapLevelAt` | `test_analysis_service.py::test_heatmap_*`, `map.test.ts`, `TripAnalysisPage.test.tsx` (no request on slide), `e2e/trip-analysis.spec.ts` (heatmap slider) | Done | A-11 |
| — | Health endpoint | `backend/apps/trips/api/views.py::HealthView` | `backend/apps/trips/tests/api/test_health.py` | Done | — |
| D-1 | GitHub repository | repo | — | In progress | Candidate creates the remote |
| D-2 | Hosted application | `render.yaml` (Render), `netlify.toml` (Netlify) | production rehearsal (gunicorn + CSP build); live smoke test after deploy | In progress (config ready, not deployed) | Candidate account access |
| D-3 | Loom 5–10 min | `docs/LOOM_OUTLINE.md` | — | In progress (outline ready) | Candidate records |
| — | Risk miles + reconciliation | `backend/apps/trips/domain/summary.py` | `backend/apps/trips/tests/unit/test_forecast_summary_ranking.py` | Done | A-10 |
| IN-1/2 (support) | Place search for origin/destination | `backend/apps/trips/providers/geocoding/ors_provider.py` | `backend/apps/trips/tests/providers/test_ors_geocoding.py` | Done (adapter, endpoint, UI autocomplete) | — |
| — | `POST /api/v1/trips/analyze/`, `GET /api/v1/geocoding/search/` | `backend/apps/trips/api/views.py`, `serializers.py`, `presenters.py`; contract in `docs/API.md` | `backend/apps/trips/tests/api/test_analyze.py` (36 tests) | Done | — |
