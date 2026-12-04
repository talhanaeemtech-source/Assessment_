# Assumptions, Limitations and Technical Risks

Business-rule interpretations are recorded in [`ASSESSMENT_REQUIREMENTS.md` §10](ASSESSMENT_REQUIREMENTS.md#10-ambiguities-and-adopted-interpretations).
This file covers provider, platform and modelling limitations.

## 1. Provider findings (checked on 2026-12-05)

### OpenRouteService (routing, geocoding)
| Finding | Source | Impact |
|---------|--------|--------|
| The public API restricts **alternative routes to trips ≤ 100 km**, with at most 3 alternatives. | [ORS API restrictions](https://openrouteservice.org/restrictions/) | **High.** Most truck trips are longer than 100 km, so native alternatives will usually be unavailable. See R-1. |
| Avoid-area routing is limited to 150 km. | same | Rules out `avoid_polygons` as a general way to derive alternatives. |
| `driving-hgv` routes over long distances (thousands of km); max 50 waypoints. | ORS docs / forum | The primary HGV route is fine for long trips. |
| HGV restrictions depend on OpenStreetMap tagging, and no vehicle dimensions are sent. | ORS forum | Disclosed: the routes are HGV-profile routes, not permit-verified routes. |
| Free tier: daily and per-minute quotas per key. | ORS dashboard | Bounded calls per analysis; 429 is mapped to a clear error. To be confirmed on the candidate's key dashboard. |

### Open-Meteo (weather)
| Finding | Source | Impact |
|---------|--------|--------|
| Several comma-separated coordinates per request are supported (up to ~1000) and return a JSON list. Verified live. | [Open-Meteo docs](https://open-meteo.com/en/docs), live call | Batching is possible. |
| Free tier: 10,000 calls/day, 5,000/hour, 600/minute. A multi-location request probably counts once **per location**. | [Open-Meteo blog](https://openmeteo.substack.com/p/weather-data-for-multiple-locations), terms | Locations per analysis must be capped (R-3). |
| The free API is for **non-commercial use**. | [Open-Meteo terms](https://open-meteo.com/en/terms) | A hiring assessment demo is non-commercial. A production Spotter deployment would need a paid plan, which the README states. |
| With `precipitation_unit=inch`, `rain`, `showers` and `snowfall` are returned in inches. Verified live. | live call | No cm→in conversion is needed. The unit is asserted defensively from `hourly_units`. |
| Hourly precipitation is the total over the preceding hour. | docs | This equals in/hr and determines how ETA is matched to a slot (ARCHITECTURE §6). |
| Forecast horizon is up to 16 days (7 by default). | docs | The departure window is limited to 7 days ahead. |

## 2. Route alternatives method

ORS's public API only computes native alternatives for trips ≤ 100 km. To still offer distinct options on
long trips without inventing geometry:

1. **Choose the strategy.** If the straight-line origin→destination distance is ≤ 100 km, request native
   alternatives (`alternative_routes`, target 3). If ORS rejects that request because of the limit (road
   distance can exceed straight-line distance), fall back to step 2. Above 100 km straight-line, go
   straight to step 2.
2. **Primary route.** A plain ORS `driving-hgv` request from origin to destination.
3. **Via points.** Take the point halfway along the primary route's geometry. Offset it perpendicular to
   the origin→destination bearing, once to the left and once to the right. The offset is 12% of the
   primary distance, clamped to 8–50 mi. Each side is calculated independently.
4. **Via routes.** For each via point, make one ORS `driving-hgv` request: origin → via → destination,
   with `continue_straight` so ORS does not U-turn at the via point. ORS may snap the via point to the
   nearest routable road within a bounded radius.
5. **Validate** each via route:
   - geometry has at least 2 distinct vertices, with distance and duration > 0;
   - distance ≤ 1.5 × the primary distance (rejects implausible detours);
   - not a near-duplicate: < 85% of its length lies within ~0.7 mi of an already accepted route.
6. **Fail softly.** A failed via request (no route, timeout, rate limit, bad response) or a rejected route
   is dropped and noted in the warnings. The analysis continues with the routes that remain. Only a failed
   primary request fails the analysis.
7. **Label** each route `primary`, `native_alternative` or `via_point_alternative`. The UI shows the
   source and states when fewer than 3 distinct routes were found.

Limitations: via-point routes are *forced* through a corridor. They are real HGV routes, but not
necessarily what a dispatcher would choose. On sparse road networks both via points may snap back onto the
primary corridor and be rejected as duplicates, leaving 1–2 routes. Each long trip costs up to 3 ORS
directions calls.

## 3. Technical risks and mitigations

| ID | Risk | Likelihood / impact | Mitigation |
|----|------|---------------------|------------|
| R-1 | ORS gives no alternatives beyond 100 km, so FR-1 ("3 route options") cannot be met natively for long trips. | Certain / High | Approved via-point method (§2). The actual number of distinct routes is shown, never padded. |
| R-2 | Checkpoint interpolation errors (great-circle vs planar, cumulative drift). | Medium / High | Haversine on every polyline segment, linear interpolation within a segment (segments are short, so the error is negligible), and exhaustive unit tests including reconciliation with the total. |
| R-3 | Weather quota blow-up: a 2,500 mi route at a 10 mi interval × 3 routes ≈ 750 locations. | Medium / High | Snap locations to a ~0.05° grid (≈5 km, at or below model resolution) and de-duplicate across routes, then cap total locations (e.g. 400). Above the cap, return a clear 422 suggesting a larger interval. Accuracy is never degraded silently. |
| R-4 | Matching ETAs to the wrong hour, or timezone bugs. | Medium / High | UTC everywhere internally; departure must include a timezone; explicit slot rules for accumulated vs instantaneous variables; tests across DST and day boundaries. |
| R-5 | Threshold boundary misinterpretation. | Medium / High | Half-open interval table (A-1) in `thresholds.py`, with a parametrized test for every boundary. |
| R-6 | Heatmap semantics are unclear ("corridor", "0–48 h"). | Medium / Medium | Interpretation A-11 is documented and explained on screen (legend plus slider caption "conditions at departure + h"). |
| R-7 | Map jank when the slider moves with hundreds of points. | Medium / High (40% of the score) | Canvas renderer, precomputed per-hour level arrays, style-only updates, no React re-mount of layers. |
| R-8 | Free hosting cold starts (the backend sleeps when idle). | High / Medium | Health-check ping on page load, a visible "waking server" state, and a note in the README and Loom. |
| R-9 | ORS 429 or timeouts during a demo. | Low / High | HTTPX timeouts, one retry on 5xx/timeout only, and clear 503/504 errors. |
| R-10 | Geocoding quota or abuse via autocomplete. | Medium / Low | Debounced autocomplete (≥300 ms, ≥3 chars), backend proxy with throttle, max 5 results. |

## 4. Modelling limitations (shown to users)

- ETAs are **proportional** to distance over the provider's total duration. They do not model traffic,
  fuel stops, rest breaks or Hours-of-Service rules.
- Weather is a **forecast** for the model grid cell nearest each checkpoint, not a point observation.
- Wind risk uses sustained 10 m wind. Gusts are shown but not classified.
- Temperature is displayed but not classified, because the brief gives no temperature rule. Freezing rain
  and ice are therefore not assessed.
- HGV routing does not include vehicle dimensions, hazmat or permit restrictions.
- Risk applies to the whole distance a checkpoint represents (midpoint attribution). Weather changes
  between checkpoints are not captured. A smaller interval gives finer resolution.

## 5. Hosting constraints (to be verified at deployment time)

| Option | Fit | Notes |
|--------|-----|-------|
| **Render** free web service (backend) | Good | Allows outbound HTTPS; sleeps after ~15 min idle (cold start ~30–60 s). |
| **Vercel / Cloudflare Pages / Netlify** (frontend) | Good | Static SPA hosting; API base URL set at build time. |
| PythonAnywhere free | Poor | Outbound HTTP is limited to an allow-list. |
| Fly.io / Railway | Uncertain | Free tiers have changed repeatedly; to be re-checked before use. |
