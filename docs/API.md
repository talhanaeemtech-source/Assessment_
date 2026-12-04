# API Reference (v1)

Base path: `/api/v1/`. All endpoints are JSON. Every response has an `X-Request-ID` header, and error
bodies repeat the same ID. The examples below are **real responses** captured on 2026-12-05 from the local
server calling live ORS and Open-Meteo. Long arrays are trimmed (`…`).

Conventions: units are in field names (`_miles`, `_hours`, `_mph`, `_in_per_hr`, `_f`, `_lb`). Times are
ISO-8601 UTC with `Z`. Positions are `[lat, lon]`.

## `GET /health/`

`200 {"status": "ok"}`. Not throttled. Used by the platform health check and the frontend wake-up ping.

## `GET /geocoding/search/?q=<text>`

`q`: 2–200 characters. Returns up to 5 places (US and Canada by default, `GEOCODING_COUNTRIES`).
Throttled per IP (`THROTTLE_GEOCODING`, default 60/min). Live response for `q=Denver` (0.8 s):

```json
{
  "results": [
    {
      "label": "Denver, CO, USA",
      "lat": 39.740959,
      "lon": -104.985798
    },
    {
      "label": "Denver County, CO, USA",
      "lat": 39.76204,
      "lon": -104.87635
    },
    {
      "label": "Denver Harbor, Houston, TX, USA",
      "lat": 29.780672,
      "lon": -95.301697
    },
    {
      "label": "Denver, Norman, OK, USA",
      "lat": 35.230196,
      "lon": -97.288399
    },
    {
      "label": "Denver City, TX, USA",
      "lat": 32.968657,
      "lon": -102.830376
    }
  ]
}
```

## `POST /trips/analyze/`

Throttled per IP (`THROTTLE_ANALYSIS`, default 10/min).

### Request

| Field | Type | Rules |
|-------|------|-------|
| `origin`, `destination` | `{lat, lon, label}` | lat −90…90, lon −180…180, label ≤ 200 chars; must be ≥ 0.5 mi apart |
| `departure_time` | string | ISO-8601 **with timezone offset** (or `Z`); from now − 1 h to now + 7 days |
| `load_weight_lb` | number | > 0 and ≤ 200,000 |
| `checkpoint_interval_miles` | integer | 10, 25 or 50 (default 25) |

```json
{
  "origin": {
    "lat": 41.879,
    "lon": -87.6606,
    "label": "Chicago, IL, USA"
  },
  "destination": {
    "lat": 39.741,
    "lon": -104.9858,
    "label": "Denver, CO, USA"
  },
  "departure_time": "2026-12-04T18:00:00-06:00",
  "load_weight_lb": 38000,
  "checkpoint_interval_miles": 25
}
```

### Response 200 (Chicago → Denver, 38,000 lb, 25 mi): 3.1 s, 134 KB (22 KB gzipped)

```json
{
  "api_version": "v1",
  "request_id": "3f6c2a9e-8f1b-4c43-9d55-2b7f0d6c1e10",
  "status": "complete",
  "input": {
    "origin": {
      "label": "Chicago, IL, USA",
      "position": [
        41.879,
        -87.6606
      ]
    },
    "destination": {
      "label": "Denver, CO, USA",
      "position": [
        39.741,
        -104.9858
      ]
    },
    "departure_time": "2026-12-05T00:00:00Z",
    "load_weight_lb": 38000.0,
    "checkpoint_interval_miles": 25
  },
  "routing": {
    "strategy": "via_points",
    "route_count": 3
  },
  "forecast": {
    "window_start": "2026-12-04T23:00:00Z",
    "window_end": "2026-12-07T01:00:00Z",
    "slider_hours": 48
  },
  "recommendation": {
    "status": "recommended",
    "route_id": "route-1",
    "deciding_criterion": "duration",
    "reason": "Route 1 is recommended: shortest travel time (19.1 h vs 20.3 h on Route 3).",
    "cautions": [],
    "ranked_route_ids": [
      "route-1",
      "route-3",
      "route-2"
    ],
    "ineligible_route_ids": []
  },
  "routes": [
    {
      "id": "route-1",
      "label": "Route 1",
      "rank": 1,
      "source": "primary",
      "provider": "openrouteservice",
      "is_eligible": true,
      "distance_miles": 1000.85,
      "duration_hours": 19.121,
      "geometry": [
        [
          41.87899,
          -87.6606
        ],
        [
          41.87889,
          -87.66679
        ],
        [
          41.87635,
          -87.66674
        ],
        "… 580 more [lat, lon] pairs"
      ],
      "summary": {
        "miles_by_level": {
          "low": 1000.85,
          "moderate": 0.0,
          "high": 0.0,
          "severe": 0.0,
          "no_travel": 0.0,
          "unknown": 0.0
        },
        "average_risk_score": 0.0,
        "max_level": "low",
        "has_no_travel": false,
        "unknown_miles": 0.0,
        "checkpoint_count": 42,
        "incomplete_checkpoint_count": 0
      },
      "checkpoints": [
        {
          "index": 0,
          "position": [
            41.87899,
            -87.6606
          ],
          "distance_miles": 0,
          "segment_miles": 12.5,
          "is_origin": true,
          "is_destination": false,
          "eta": "2026-12-05T00:00:00Z",
          "forecast_time": "2026-12-05T00:00:00Z",
          "precipitation_period_end": "2026-12-05T00:00:00Z",
          "weather": {
            "wind_mph": 7.0,
            "gust_mph": 14.5,
            "rain_in_per_hr": 0.0,
            "snow_in_per_hr": 0.0,
            "temperature_f": 53.9
          },
          "risk": {
            "wind": "low",
            "wind_before_load_rules": "low",
            "rain": "low",
            "snow": "low",
            "overall": "low",
            "driving_hazard": null,
            "load_rule_applied": null,
            "data_complete": true
          }
        },
        {
          "index": 1,
          "position": [
            41.80584,
            -88.10071
          ],
          "distance_miles": 25,
          "segment_miles": 25.0,
          "is_origin": false,
          "is_destination": false,
          "eta": "2026-12-05T00:28:39Z",
          "forecast_time": "2026-12-05T00:00:00Z",
          "precipitation_period_end": "2026-12-05T01:00:00Z",
          "weather": {
            "wind_mph": 7.9,
            "gust_mph": 17.9,
            "rain_in_per_hr": 0.0,
            "snow_in_per_hr": 0.0,
            "temperature_f": 54.3
          },
          "risk": {
            "wind": "low",
            "wind_before_load_rules": "low",
            "rain": "low",
            "snow": "low",
            "overall": "low",
            "driving_hazard": null,
            "load_rule_applied": null,
            "data_complete": true
          }
        },
        "… 40 more checkpoints"
      ],
      "warnings": []
    },
    {
      "id": "route-3",
      "label": "Route 3",
      "rank": 2,
      "source": "via_point_alternative",
      "provider": "openrouteservice",
      "is_eligible": true,
      "distance_miles": 1022.8,
      "duration_hours": 20.252,
      "geometry": [
        [
          41.87899,
          -87.6606
        ],
        [
          41.87889,
          -87.66679
        ],
        [
          41.87635,
          -87.66674
        ],
        "… 586 more [lat, lon] pairs"
      ],
      "summary": {
        "miles_by_level": {
          "low": 1022.8,
          "moderate": 0.0,
          "high": 0.0,
          "severe": 0.0,
          "no_travel": 0.0,
          "unknown": 0.0
        },
        "average_risk_score": 0.0,
        "max_level": "low",
        "has_no_travel": false,
        "unknown_miles": 0.0,
        "checkpoint_count": 42,
        "incomplete_checkpoint_count": 0
      },
      "checkpoints": [
        {
          "index": 0,
          "position": [
            41.87899,
            -87.6606
          ],
          "distance_miles": 0,
          "segment_miles": 12.5,
          "is_origin": true,
          "is_destination": false,
          "eta": "2026-12-05T00:00:00Z",
          "forecast_time": "2026-12-05T00:00:00Z",
          "precipitation_period_end": "2026-12-05T00:00:00Z",
          "weather": {
            "wind_mph": 7.0,
            "gust_mph": 14.5,
            "rain_in_per_hr": 0.0,
            "snow_in_per_hr": 0.0,
            "temperature_f": 53.9
          },
          "risk": {
            "wind": "low",
            "wind_before_load_rules": "low",
            "rain": "low",
            "snow": "low",
            "overall": "low",
            "driving_hazard": null,
            "load_rule_applied": null,
            "data_complete": true
          }
        },
        {
          "index": 1,
          "position": [
            41.80584,
            -88.10071
          ],
          "distance_miles": 25,
          "segment_miles": 25.0,
          "is_origin": false,
          "is_destination": false,
          "eta": "2026-12-05T00:29:42Z",
          "forecast_time": "2026-12-05T00:00:00Z",
          "precipitation_period_end": "2026-12-05T01:00:00Z",
          "weather": {
            "wind_mph": 7.9,
            "gust_mph": 17.9,
            "rain_in_per_hr": 0.0,
            "snow_in_per_hr": 0.0,
            "temperature_f": 54.3
          },
          "risk": {
            "wind": "low",
            "wind_before_load_rules": "low",
            "rain": "low",
            "snow": "low",
            "overall": "low",
            "driving_hazard": null,
            "load_rule_applied": null,
            "data_complete": true
          }
        },
        "… 40 more checkpoints"
      ],
      "warnings": []
    },
    "… 1 more route"
  ],
  "heatmap": {
    "start_time": "2026-12-05T00:00:00Z",
    "step_hours": 1,
    "level_codes": [
      "low",
      "moderate",
      "high",
      "severe",
      "no_travel"
    ],
    "points": [
      {
        "position": [
          41.9,
          -87.7
        ],
        "levels": [
          0,
          0,
          0,
          0,
          0,
          0,
          "… 43 more (one per hour)"
        ]
      },
      {
        "position": [
          41.6,
          -87.6
        ],
        "levels": [
          0,
          0,
          0,
          0,
          0,
          0,
          "… 43 more (one per hour)"
        ]
      },
      "… 184 more points"
    ]
  },
  "warnings": [],
  "limitations": [
    "ETAs are proportional to distance over the routing provider's total duration; traffic, stops and Hours-of-Service breaks are not modelled.",
    "Weather is an hourly forecast for the model grid cell nearest each point.",
    "Wind risk uses sustained 10 m wind speed; gusts are shown for reference only."
  ]
}
```

Field notes:
- `status`: `complete`, or `partial` when any weather is missing. Missing data shows as `unknown`
  risk and `null` values, never as zero or Low.
- `routes` are ordered by `rank`. `is_eligible: false` means the route has No Travel miles and cannot be
  recommended. `source` is `primary`, `native_alternative` or `via_point_alternative`.
- `checkpoints[].segment_miles` is the distance the checkpoint represents (midpoint attribution). The values
  add up to `distance_miles`. `forecast_time` is the hourly slot used for wind and temperature;
  `precipitation_period_end` is the end of the hour whose rain/snow total was used.
- `risk.driving_hazard` is `null` when nothing raises the risk above Low. `load_rule_applied` is `LR-2`,
  `LR-3` or `null`.
- `recommendation.status`: `recommended`, `recommended_with_caution` (High/Severe/Unknown miles on the
  chosen route, listed in `cautions`) or `no_safe_route` (`route_id: null`).
- `heatmap.points[].levels[h]` is the risk at `start_time + h` hours (h = 0…48), as an index into
  `level_codes`. `null` = unknown. The client filters this locally while the slider moves.

### Fewer than three routes (Los Angeles → Phoenix, live)

```json
{
  "status": "complete",
  "routing": {
    "strategy": "via_points",
    "route_count": 1
  },
  "recommendation": {
    "status": "recommended",
    "route_id": "route-1",
    "deciding_criterion": null,
    "reason": "Route 1 is the only distinct route available for this trip.",
    "cautions": [],
    "ranked_route_ids": [
      "route-1"
    ],
    "ineligible_route_ids": []
  },
  "warnings": [
    "The left-side alternative could not be routed.",
    "The right-side alternative could not be routed.",
    "Only 1 distinct route could be found for this trip (up to 3 are requested)."
  ]
}
```

### Errors

All errors use one envelope: `{"error": {"code", "message", "details"}, "request_id"}`.

| HTTP | `code` | When |
|------|--------|------|
| 400 | `validation_error` | Invalid input; `details.fields` maps field → messages |
| 400 | `parse_error` | Body is not valid JSON |
| 404 / 405 | `not_found` / `method_not_allowed` | Unknown path / wrong method |
| 422 | `no_route_found` | No truck route between the points, or the trip exceeds 6,000 km |
| 422 | `analysis_too_large` | Too many weather samples; choose a larger checkpoint interval |
| 429 | `rate_limited` | Our per-IP throttle; `details.retry_after_seconds` |
| 502 | `provider_error` | Provider returned an unusable response |
| 503 | `provider_rate_limited` / `provider_unavailable` / `provider_not_configured` | Provider quota, outage, or missing API key |
| 504 | `provider_timeout` | Provider did not respond in time (after one retry) |
| 500 | `internal_error` | Unexpected; generic message, details logged server-side only |

Real validation error (no timezone, weight 0, interval 30). Object-level checks such as
"origin = destination" run once the field-level errors are fixed:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request contains invalid fields.",
    "details": {
      "fields": {
        "departure_time": [
          "Include a timezone offset, e.g. 2026-12-06T08:00:00-06:00."
        ],
        "load_weight_lb": [
          "Load weight must be greater than 0 lb."
        ],
        "checkpoint_interval_miles": [
          "\"30\" is not a valid choice."
        ]
      }
    }
  },
  "request_id": "707e1006-ab8b-4c2a-b1db-9ae046e7db20"
}
```
