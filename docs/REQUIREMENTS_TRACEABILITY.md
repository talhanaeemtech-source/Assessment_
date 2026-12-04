# Requirements Traceability

Status values: `Not started` · `In progress` · `Done` · `Blocked`. IDs refer to
[`ASSESSMENT_REQUIREMENTS.md`](ASSESSMENT_REQUIREMENTS.md). Paths are relative to the repo root.

| ID | Requirement | Implementation | Tests | Status | Open questions |
|----|-------------|----------------|-------|--------|----------------|
| G-1 | React frontend | `frontend/` | `frontend/src/**/*.test.tsx` | In progress | — |
| G-2 | Django backend | `backend/` | `backend/apps/trips/tests/` | In progress | — |
| IN-1/2 | Origin & destination | `features/trip-analysis/components/TripForm.tsx`, `PlaceAutocomplete.tsx`; `api/serializers.py` | serializer + form tests | Not started | — |
| IN-3 | Departure date/time | TripForm; serializer (tz-aware, window A-15) | serializer tests | Not started | — |
| IN-4 | Load weight | TripForm; serializer (A-4) | serializer tests | Not started | — |
| FR-1 | 3 route options via routing API | `backend/apps/trips/providers/routing/ors_provider.py`, `backend/apps/trips/domain/route_similarity.py` | `backend/apps/trips/tests/providers/test_ors_routing.py`, `test_route_similarity.py` | Done (adapter); live check pending ORS key | A-16 approved method |
| FR-2 | Weather every 10/25/50 mi at ETA | `backend/apps/trips/domain/checkpoints.py`, `eta.py`, `forecast.py` (done); `backend/apps/trips/providers/weather/open_meteo_provider.py` | `backend/apps/trips/tests/unit/test_checkpoints_geo_eta.py`, `backend/apps/trips/tests/unit/test_forecast_summary_ranking.py`, `backend/apps/trips/tests/providers/test_open_meteo.py` | In progress | — |
| RR-W/R/S | Threshold classification | `backend/apps/trips/domain/thresholds.py`, `risk.py` | `backend/apps/trips/tests/unit/test_risk.py` (every boundary; mutation-checked) | Done | A-1 |
| LR-1..3 | Load rules | `backend/apps/trips/domain/risk.py::apply_load_rules` | `backend/apps/trips/tests/unit/test_risk.py` | Done | A-3 |
| FR-3 | Risk calculation per checkpoint | `backend/apps/trips/domain/risk.py::assess`; wiring in `services/analysis_service.py` (M4) | `backend/apps/trips/tests/unit/test_risk.py` | In progress | A-5, A-6 |
| RK-1..4 | Ranking priorities | `backend/apps/trips/domain/ranking.py` | `backend/apps/trips/tests/unit/test_forecast_summary_ranking.py` | Done | A-7 (No Travel → ineligible, approved), A-8, A-9 |
| FR-4 | Recommend best route | `backend/apps/trips/domain/ranking.py::recommend` | `backend/apps/trips/tests/unit/test_forecast_summary_ranking.py` | Done (domain) | — |
| FR-5a | All routes on map | `components/map/RouteLayer.tsx` | `TripMap.test.tsx`, E2E | Not started | — |
| FR-5b | Checkpoints on map | `components/map/CheckpointLayer.tsx` | E2E | Not started | — |
| FR-5c | Risk levels on map | CheckpointLayer + `RiskLegend.tsx` | component tests | Not started | — |
| FR-5d | ETAs on map | `CheckpointPanel.tsx` / marker tooltip | component tests | Not started | — |
| FR-5e | Route summaries | `RouteComparison.tsx`, `RouteCard.tsx` | component tests | Not started | — |
| FR-6 | Corridor heatmap, 0–48 h slider | `services/corridor_service.py`; `components/map/HeatmapLayer.tsx`, `ForecastSlider.tsx` | `test_corridor.py`, `ForecastSlider.test.tsx`, E2E | Not started | A-11 |
| — | Health endpoint | `backend/apps/trips/api/views.py::HealthView` | `backend/apps/trips/tests/api/test_health.py` | Done | — |
| D-1 | GitHub repository | repo | — | In progress | Candidate creates the remote |
| D-2 | Hosted application | Render + static host | manual verification | Not started | Candidate account access |
| D-3 | Loom 5–10 min | `docs/LOOM_OUTLINE.md` | — | Not started | Candidate records |
| — | Risk miles + reconciliation | `backend/apps/trips/domain/summary.py` | `backend/apps/trips/tests/unit/test_forecast_summary_ranking.py` | Done | A-10 |
| IN-1/2 (support) | Place search for origin/destination | `backend/apps/trips/providers/geocoding/ors_provider.py` | `backend/apps/trips/tests/providers/test_ors_geocoding.py` | Done (adapter); endpoint in M4 | — |
