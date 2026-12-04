# Architecture

## 1. Overview

A stateless **modular monolith**: one Django/DRF API and one React SPA. Nothing is persisted. Each analysis
is computed in memory within a single request.

```text
┌───────────────────────────── Browser ─────────────────────────────┐
│ React + TS (Vite)                                                  │
│  TripForm ──► useAnalyzeTrip (TanStack Query) ──► POST /analyze    │
│  RouteComparison  ◄─┐                                              │
│  TripMap (Leaflet) ◄┼── AnalysisResult (server state, immutable)   │
│  Heatmap + Slider ◄─┘    slider hour = local UI state only         │
└──────────────────────────────┬─────────────────────────────────────┘
                               │ HTTPS, JSON, /api/v1
┌──────────────────────────────▼─────────────────────────────────────┐
│ Django + DRF                                                        │
│  api/        serializers (validation, response contract), views     │
│  services/   analysis orchestration (application layer)             │
│  domain/     pure Python: models, enums, thresholds, risk engine,   │
│              checkpoints, ETA, risk miles, ranking, geo math        │
│  providers/  routing (ORS), geocoding (ORS/Pelias), weather (Open-  │
│              Meteo): HTTPX clients that output normalized domain    │
│              objects                                                │
└──────────────┬───────────────────────────────┬─────────────────────┘
               ▼                               ▼
     OpenRouteService API              Open-Meteo Forecast API
```

## 2. Layering rules

| Layer | May depend on | Must not depend on |
|-------|---------------|--------------------|
| `domain/` | stdlib only | Django, DRF, HTTPX, provider formats |
| `services/` | `domain/`, provider **protocols** | concrete provider classes (they are injected) |
| `providers/` | `domain/` models, HTTPX, settings | DRF, views |
| `api/` | `services/`, `domain/` models, DRF | provider internals |

So the risk engine, checkpoint generator, ETA calculator and ranking can all be unit-tested with plain
pytest, with no Django and no network.

## 3. Backend layout

The backend follows the structure in the brief. There is one deliberate deviation: pure computation
(risk, checkpoints, ETA, ranking) lives in `domain/` rather than `services/`, because those functions have
no I/O. `services/` keeps the orchestration that coordinates providers.

```text
backend/
├── config/                 settings (env-driven), urls, wsgi
├── apps/trips/
│   ├── api/                serializers.py, views.py, urls.py, exceptions.py (error envelope)
│   ├── domain/
│   │   ├── enums.py        RiskLevel, Hazard, AnalysisStatus, RecommendationStatus
│   │   ├── thresholds.py   all numeric rules from the brief, in one place
│   │   ├── models.py       frozen dataclasses: Coordinate, Route, Checkpoint, WeatherSample...
│   │   ├── geo.py          haversine, interpolation, polyline measures, lateral offset
│   │   ├── units.py        conversions (m↔mi, s↔h)
│   │   ├── risk.py         classify_wind/rain/snow, apply_load_rules, overall
│   │   ├── checkpoints.py  generate checkpoints along geometry + represented miles
│   │   ├── eta.py          proportional ETA
│   │   ├── forecast.py     ETA → hourly forecast slot matching
│   │   ├── summary.py      risk-mile aggregation, distance-weighted average
│   │   ├── route_similarity.py  overlap measure used to reject duplicate alternatives
│   │   └── ranking.py      lexicographic route ranking + recommendation
│   ├── services/
│   │   ├── analysis_service.py   orchestrates the full pipeline
│   │   └── corridor_service.py   heatmap sample-point generation
│   ├── providers/
│   │   ├── http.py               shared HTTPX client factory (timeouts, retries)
│   │   ├── routing/{base,ors_provider}.py
│   │   ├── geocoding/{base,ors_provider}.py
│   │   └── weather/{base,open_meteo_provider}.py
│   └── tests/              unit, provider (respx), api
└── manage.py
```

## 4. Analysis pipeline (`POST /api/v1/trips/analyze/`)

1. **Validate** the request (serializer): coordinates in range, origin ≠ destination, timezone-aware
   departure inside the forecast window, weight in range, interval ∈ {10, 25, 50}.
2. **Route**: `RoutingProvider.get_routes(origin, destination)` returns 1–3 normalized `Route`s
   (geometry, metres, seconds, warnings).
3. **Checkpoints**: for each route, walk the polyline and place points every *interval* miles, plus the
   destination. Each point gets a cumulative distance, a represented segment length (midpoint attribution)
   and a proportional ETA.
4. **Corridor**: build heatmap sample points along each route plus lateral offsets, de-duplicated and capped.
5. **Weather**: collect every unique location (checkpoints ∪ corridor). Snap each to a grid of about
   0.05° (≈5 km, at or below the forecast model resolution) to remove duplicates, then fetch hourly data
   from Open-Meteo in bounded batches. One time window covers
   `[departure − 1h, max(last ETA, departure + 48h) + 1h]`.
6. **Match**: each checkpoint takes the hourly slot that matches its ETA (see §6). Corridor points keep
   their 49 hourly slots (h = 0…48) for the slider.
7. **Classify**: per-hazard levels, then load rules, then overall = max. Missing data gives `UNKNOWN`.
8. **Summarize**: risk miles per level, plus the distance-weighted average risk score.
9. **Rank**: lexicographic comparison, then a recommendation status (`RECOMMENDED`,
   `RECOMMENDED_WITH_CAUTION`, `NO_SAFE_ROUTE`) and a plain-language reason.
10. **Respond**: one normalized payload. Provider formats never reach the client.

Request budget per analysis: 1 ORS directions call (more if alternatives have to be derived, see the plan)
and ⌈locations / batch_size⌉ Open-Meteo calls. Both are capped.

## 5. Response contract (summary)

```jsonc
{
  "request_id": "uuid",
  "status": "complete" | "partial",          // partial = some weather missing
  "input": { ...echoed normalized input... },
  "forecast": { "window_start": "...Z", "window_end": "...Z", "slider_hours": 48 },
  "routes": [{
    "id": "route-1", "rank": 1, "is_recommended": true,
    "distance_miles": 0.0, "duration_hours": 0.0,
    "geometry": [[lat, lon], ...],
    "summary": { "miles_by_level": {"low":..,"moderate":..,"high":..,"severe":..,"no_travel":..,"unknown":..},
                 "average_risk_score": 0.0, "max_level": "high", "has_no_travel": false },
    "checkpoints": [{
      "index": 0, "lat": 0, "lon": 0, "distance_miles": 0, "segment_miles": 12.5,
      "eta": "...Z", "forecast_time": "...Z",
      "weather": { "wind_mph": 0, "gust_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0, "temperature_f": 0 },
      "hazards": { "wind": "low", "rain": "low", "snow": "low" },
      "load_adjusted": false, "overall": "low", "driving_hazard": "wind", "data_complete": true
    }],
    "warnings": []
  }],
  "recommendation": { "status": "recommended", "route_id": "route-1", "reason": "..." },
  "heatmap": { "start_time": "...Z", "step_hours": 1,
               "points": [{ "lat": 0, "lon": 0, "levels": ["low", ...49] }] },
  "warnings": ["Only 2 alternative routes were returned by the routing provider."]
}
```

Errors always use the same envelope:
`{"error": {"code": "...", "message": "...", "details": {...}}, "request_id": "..."}`
The request ID is also returned in the `X-Request-ID` header.

## 6. Forecast matching

Open-Meteo hourly precipitation and snowfall at time *T* are the total over `(T−1h, T]`. Wind and
temperature at *T* are instantaneous. For a checkpoint ETA *t*:
- precipitation and snow use the slot `ceil_hour(t)`, the hour interval the truck is actually driving in;
- wind and temperature use `round_hour(t)`.

If the slot falls outside the returned window, or its value is `null`, that hazard is `UNKNOWN`. A
neighbouring hour or the departure-time weather is never substituted.

All times are handled in UTC inside the backend and serialized as ISO-8601 with `Z`. The frontend displays
them in the user's local time zone and shows the time zone label.

## 7. Frontend layout

```text
frontend/src/
├── app/                 App.tsx, providers.tsx (QueryClient)
├── features/trip-analysis/
│   ├── api/             analyzeTrip(), searchPlaces()
│   ├── schemas/         Zod: form schema + response schema (runtime-validated)
│   ├── types/           types inferred from the Zod schemas
│   ├── hooks/           useAnalyzeTrip, usePlaceSearch, useHeatmapFrame
│   ├── components/      TripForm, PlaceAutocomplete, RouteComparison, RouteCard,
│   │                    CheckpointPanel, ForecastSlider, RiskLegend, Recommendation
│   └── utils/           formatting, risk colour/label maps (presentation only)
├── components/map/      TripMap, RouteLayer, CheckpointLayer, HeatmapLayer
├── components/ui/       shadcn/ui primitives
└── lib/                 api-client.ts, utils.ts
```

Map performance principles:
- One `MapContainer` for the lifetime of the page, with `preferCanvas` so markers and cells draw on canvas.
- Each layer (routes, checkpoints, heatmap) is its own memoized component keyed on its own data.
- Moving the slider changes only the heatmap's per-point style (colour lookup per hour index). No refetch,
  no re-mount, no geometry rebuild.
- The response is validated once with Zod and then treated as immutable.

## 8. Cross-cutting

- **Configuration:** `django-environ`-style parsing with `os.environ`. Secrets are backend-only.
- **Errors:** domain exceptions map to HTTP codes in one DRF exception handler. Provider failures map to
  502/503/504 with safe messages.
- **Rate limiting:** DRF `AnonRateThrottle` per IP. It uses the local-memory cache, which is acceptable
  for a single instance with no persistence.
- **Logging:** structured, with the request ID. API keys and auth headers are never logged.
- **Security:** explicit CORS origin list, `ALLOWED_HOSTS`, `DEBUG=False` in production, HTTPS-only
  cookies and HSTS behind the platform's TLS.
