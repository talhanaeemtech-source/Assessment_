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
| FR-1 | 3 route options via routing API | `providers/routing/ors_provider.py` | `tests/providers/test_ors_routing.py` | Blocked | **OD-1**: ORS alternatives ≤100 km |
| FR-2 | Weather every 10/25/50 mi at ETA | `domain/checkpoints.py`, `domain/eta.py`, `domain/forecast.py`, `providers/weather/open_meteo_provider.py` | `test_checkpoints.py`, `test_eta.py`, `test_forecast.py`, `test_open_meteo.py` | Not started | — |
| RR-W/R/S | Threshold classification | `domain/thresholds.py`, `domain/risk.py` | `test_risk.py` (every boundary) | Not started | A-1 |
| LR-1..3 | Load rules | `domain/risk.py` | `test_risk.py` | Not started | A-3 |
| FR-3 | Risk calculation per checkpoint | `domain/risk.py`, `services/analysis_service.py` | `test_risk.py`, `test_analysis_service.py` | Not started | A-5, A-6 |
| RK-1..4 | Ranking priorities | `domain/ranking.py` | `test_ranking.py` | Not started | **OD-2**, A-8, A-9 |
| FR-4 | Recommend best route | `domain/ranking.py` | `test_ranking.py` | Not started | — |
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
