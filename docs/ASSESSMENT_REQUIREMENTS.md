# Assessment Requirements

Source of truth: [`assessment-brief.pdf`](assessment-brief.pdf) ("Full Stack Developer — Weather-Aware Truck Routing", Spotter, 2 pages).

This file restates the brief **verbatim where possible**, assigns each requirement a stable ID, and then
lists every ambiguity together with the interpretation we adopted. Engineering decisions and optional
improvements are kept separate so the reader can always tell what the brief actually says.

---

## 1. Goal (verbatim)

> Build a **React + Django** web app that helps a truck driver choose the safest route based on
> **weather, load weight, and travel time**.

| ID | Requirement |
|----|-------------|
| G-1 | Frontend is React. |
| G-2 | Backend is Django. |
| G-3 | Purpose: help a truck driver choose the safest route considering weather, load weight and travel time. |

## 2. Inputs (verbatim: "The user enters")

| ID | Input |
|----|-------|
| IN-1 | Origin |
| IN-2 | Destination |
| IN-3 | Departure date/time |
| IN-4 | Load weight |

The brief does not name a checkpoint-interval input. It does say "every 10 / 25 / 50 miles" (see A-2).

## 3. Functional requirements (verbatim: "The app should")

| ID | Requirement (verbatim) |
|----|-------------|
| FR-1 | "Generate **3 route options** using a routing API." |
| FR-2 | "Sample weather every **10 / 25 / 50 miles**, using the truck's **estimated arrival time** at each checkpoint." |
| FR-3 | "Calculate weather risk using the provided risk/load rules." |
| FR-4 | "Recommend the best route, balancing **weather risk and travel time**." |
| FR-5 | "Show all routes, checkpoints, risk levels, ETAs, and route summaries on a map." |
| FR-6 | "Show a **weather heatmap along the trip corridor** with a **0–48 hour forecast slider**." |
| FR-7 | "You may use third-party APIs for routing, geocoding, and weather. You do not need to build a routing engine." (permission, not obligation) |

FR-5 is broken down so each part can be traced:

| ID | Item shown on the map |
|----|------|
| FR-5a | All routes |
| FR-5b | Checkpoints |
| FR-5c | Risk levels |
| FR-5d | ETAs |
| FR-5e | Route summaries |

## 4. Risk rules (verbatim table)

"Use these thresholds to classify weather at each checkpoint:"

| Condition | Low | Moderate | High | Severe | No Travel |
|-----------|-----|----------|------|--------|-----------|
| Wind | <25 mph | 25–34 | 35–44 | 45–54 | ≥55 mph |
| Rain | <0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | >1.00 |
| Snow | <0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | >3.0 |

| ID | Rule |
|----|------|
| RR-W | Wind classification per the table. |
| RR-R | Rain classification per the table (in/hr). |
| RR-S | Snow classification per the table (in/hr). |

## 5. Load rules (verbatim)

| ID | Rule |
|----|------|
| LR-1 | "≥55 mph → **No Travel** for any load" |
| LR-2 | "45–54 mph + >30,000 lb → **No Travel**" |
| LR-3 | "35–44 mph + >40,000 lb → **Severe**" |

## 6. Route recommendation (verbatim: "Prefer")

| ID | Priority |
|----|----------|
| RK-1 | 1. Fewest Severe miles |
| RK-2 | 2. Fewest High miles |
| RK-3 | 3. Lowest average risk |
| RK-4 | 4. Shortest travel times |

## 7. Deliverables

| ID | Deliverable |
|----|-------------|
| D-1 | GitHub repository |
| D-2 | Hosted application |
| D-3 | 5–10 min Loom walkthrough |

## 8. Evaluation weighting (verbatim)

| Weight | Area |
|--------|------|
| 40% | Routes, weather, risk & recommendation logic |
| 40% | UI, map & heatmap smoothness and performance |
| 15% | Code quality |
| 5% | Documentation & walkthrough |

> "Prioritize correctness and clarity over extra features."

## 9. Constraints

| ID | Constraint | Source |
|----|-----------|--------|
| C-1 | React + Django. | Brief |
| C-2 | Third-party routing/geocoding/weather APIs allowed. | Brief |
| C-3 | ≤ 4 days and ≤ 16 working hours. | **Candidate's instructions, not the PDF.** The brief states no time limit. We treat it as a hard constraint anyway. |

---

## 10. Ambiguities and adopted interpretations

Each item gives the ambiguity, the options, and the decision. Decisions marked **(needs approval)** change
or extend a business rule. They are flagged for the candidate to confirm.

### A-1 Overlapping and integer-only threshold boundaries
Rain shows `0.10–0.25` and then `0.25–0.50`, so 0.25 sits in two bands. Snow does the same at 1.0 and 2.0.
Wind uses integer bands (`25–34`, `35–44`), so a value like 34.6 mph falls in no band.

**Decision:** read the bands as half-open intervals `[lower, next_lower)`. The `<` on Low and the `>` on
No Travel set the outer edges:

| Condition | Low | Moderate | High | Severe | No Travel |
|-----------|-----|----------|------|--------|-----------|
| Wind (mph) | `w < 25` | `25 ≤ w < 35` | `35 ≤ w < 45` | `45 ≤ w < 55` | `w ≥ 55` |
| Rain (in/hr) | `r < 0.10` | `0.10 ≤ r < 0.25` | `0.25 ≤ r < 0.50` | `0.50 ≤ r ≤ 1.00` | `r > 1.00` |
| Snow (in/hr) | `s < 0.5` | `0.5 ≤ s < 1.0` | `1.0 ≤ s < 2.0` | `2.0 ≤ s ≤ 3.0` | `s > 3.0` |

Every boundary, traced to the brief's wording (tested in `backend/apps/trips/tests/unit/test_risk.py`):

| Boundary | PDF wording | Rule implemented | Basis |
|----------|-------------|------------------|-------|
| Wind Low/Moderate | Low "<25 mph", Moderate "25–34" | 25.0 → Moderate | `<25` is explicit |
| Wind Moderate/High | "25–34", "35–44" | 34.6 → Moderate; 35.0 → High | Integer gap, so the lower band extends to the next band's start |
| Wind High/Severe | "35–44", "45–54" | 44.9 → High; 45.0 → Severe | as above |
| Wind Severe/No Travel | "45–54", "≥55 mph" | 54.99 → Severe; 55.0 → No Travel | `≥55` is explicit |
| Rain Low/Moderate | "<0.10 in/hr", "0.10–0.25" | 0.10 → Moderate | `<0.10` is explicit |
| Rain Moderate/High | "0.10–0.25", "0.25–0.50" | 0.25 → High | **Overlap**: shared edge goes to the more severe band |
| Rain High/Severe | "0.25–0.50", "0.50–1.00" | 0.50 → Severe | **Overlap**: more severe band |
| Rain Severe/No Travel | "0.50–1.00", ">1.00" | 1.00 → Severe; 1.001 → No Travel | `>1.00` is explicit |
| Snow Low/Moderate | "<0.5 in/hr", "0.5–1.0" | 0.5 → Moderate | `<0.5` is explicit |
| Snow Moderate/High | "0.5–1.0", "1.0–2.0" | 1.0 → High | **Overlap**: more severe band |
| Snow High/Severe | "1.0–2.0", "2.0–3.0" | 2.0 → Severe | **Overlap**: more severe band |
| Snow Severe/No Travel | "2.0–3.0", ">3.0" | 3.0 → Severe; 3.01 → No Travel | `>3.0` is explicit |
| LR-1 | "≥55 mph → No Travel for any load" | 55.0 mph at any weight (including 0) → No Travel | explicit |
| LR-2 | "45–54 mph + >30,000 lb → No Travel" | wind band Severe and weight > 30,000 (30,000 exactly → no change) | `>` is explicit |
| LR-3 | "35–44 mph + >40,000 lb → Severe" | wind band High and weight > 40,000 (40,000 exactly → no change) | `>` is explicit |

None of the supplied threshold values are changed. Only the band edges the brief leaves open are interpreted.

Why: a shared boundary goes to the more severe band, which is the safety-conservative choice. The brief's
explicit `>1.00` and `>3.0` mean exactly 1.00 / 3.0 is Severe, not No Travel. Wind is continuous data, so
the integer bands are widened to cover the gaps (34.6 → Moderate).

### A-2 Checkpoint interval "10 / 25 / 50 miles"
**Decision:** the user picks 10, 25 or 50 miles; the default is 25. The backend rejects any other value.

### A-3 Load-rule band boundaries and weight comparison
Load rules apply to the **wind** band, using the same half-open intervals as A-1. Weight comparisons are
strict as written: exactly 30,000 lb does **not** trigger LR-2, and exactly 40,000 lb does not trigger LR-3.
A load in the 35–44 mph band weighing 30,001–40,000 lb stays **High**, because no rule escalates it.
Load rules only ever raise a level; they never lower one.

### A-4 Load-weight unit and range
The brief uses pounds. **Decision:** input is in lb, validated as `0 < weight ≤ 200,000`. The upper bound
blocks garbage input without rejecting legitimate permitted oversize loads. This range is an engineering
decision, not a rule from the brief.

### A-5 Overall checkpoint risk with several hazards
**Decision:** overall risk is the **maximum** of wind (after load rules), rain and snow. The hazard that
produced the maximum is reported as the "driving hazard".

### A-6 Missing weather data
The brief is silent. **Decision:** a missing value is never treated as zero or as safe. A missing,
non-finite or negative value makes that hazard `UNKNOWN`. With incomplete data, the known hazards set a
*minimum* level:
- If the known maximum is Moderate or worse, overall = that level, flagged `data_complete: false`. It is a
  confirmed lower bound.
- If the known maximum is Low, or nothing is known, overall = `UNKNOWN`. Incomplete data can never produce
  a "Low" (safe) result.

`UNKNOWN` miles are reported separately and left out of the average risk score. Incomplete coverage is
shown in three places: each checkpoint's `data_complete` flag and per-hazard `unknown` labels, the route
summary's unknown miles, and a caution on the recommendation ("Forecast coverage is incomplete: risk is
Unknown for X mi"). Missing values are never set to zero.

### A-7 No Travel and route eligibility (approved)
The ranking list (RK-1..4) never mentions No Travel miles.

**Decision (approved by the candidate):** No Travel is **not** a ranking criterion. A route with any No
Travel miles is **ineligible** for a safe recommendation.
- Eligible routes are ranked using exactly RK-1 → RK-4, then the provider's order as a deterministic final
  tie-break.
- Ineligible routes are listed after every eligible route, in the same order. They stay fully visible, with
  their No Travel segments and risk details.
- If no route is eligible, the status is `no_safe_route` and no route is recommended. The response lists
  each route's No Travel miles so the driver can see the exposure.

Recommendation statuses: `recommended` when the chosen route has only Low/Moderate miles;
`recommended_with_caution` when it has any High, Severe or Unknown miles (each caution is listed);
`no_safe_route` as above. The reason names the criterion that separated the winner from the runner-up,
e.g. "fewest Severe miles (5.0 mi vs 10.0 mi on Route 1)", and names any excluded routes.

### A-8 "Lowest average risk"
The brief does not define a number for risk. **Decision:** use an ordinal score
Low=0, Moderate=1, High=2, Severe=3, No Travel=4. The average is **distance-weighted** over the miles each
checkpoint represents. Unknown miles are left out of the average and reported separately.

### A-9 "Balancing weather risk and travel time"
FR-4 says "balancing", while RK-1..4 is an ordered preference list. **Decision:** apply the list as a
strict lexicographic comparison. No weighted formula is invented. To stop floating-point noise from
deciding the result, miles are compared at 0.1 mi resolution and average risk at 0.001. Duration is the
final tie-breaker, then the provider's route order, so the result is deterministic.

### A-10 Which distance each checkpoint represents (risk miles)
**Decision:** use midpoint attribution. A checkpoint represents the route from halfway back to the previous
checkpoint to halfway forward to the next one. The origin covers the first half-interval and the destination
covers the last half-segment, so the final partial segment is handled naturally. The represented distances
add up to the route length exactly, with no double counting.

### A-11 Heatmap and slider semantics (approved)
"Weather heatmap along the trip corridor with a 0–48 hour forecast slider."
**Decision:**
- *Corridor*: sample points along every returned route, plus points offset to each side of the route.
  Points are de-duplicated and capped in number.
- *Slider*: hour offset **from the departure time**, from 0 to 48 in 1-hour steps. At offset *h* the
  heatmap shows the forecast risk at every corridor point for the time `departure + h`. This is a snapshot
  of the whole corridor at one moment.
- The slider is separate from the checkpoint ETAs. Checkpoint risk always uses each checkpoint's own ETA.
- All 49 hours are fetched in the single analysis request, so moving the slider never calls the backend.

### A-12 Wind variable
**Decision:** classify on sustained 10 m wind speed (Open-Meteo `wind_speed_10m`). Gusts are shown for
information only. The brief's table says "Wind", and sustained speed is the standard reading.

### A-13 Rain variable
Open-Meteo splits liquid precipitation into `rain` (large-scale) and `showers` (convective).
**Decision:** rain rate = `rain + showers` per hour, in inches. Hourly values are the total over the
preceding hour, which equals in/hr. Snow uses `snowfall` in inches per hour.

### A-14 ETA model
The brief says "estimated arrival time". **Decision:** proportional ETA,
`departure + duration × (cumulative_distance / total_distance)`, using the routing provider's duration.
This ignores live traffic, stops and Hours-of-Service rules, and the README says so.

### A-15 Forecast horizon
Open-Meteo forecasts up to 16 days. **Decision:** the departure time must fall between "now minus 1 hour"
and "now plus 7 days". If a checkpoint ETA or slider hour is outside the available forecast, it is marked
`UNKNOWN` and never filled in with other data.

### A-16 "3 route options" (approved method)
ORS caps native alternative routes at 100 km. **Decision (approved):** use ORS `driving-hgv` only.
- Native ORS alternatives when the trip is within that limit.
- Otherwise the primary route plus up to two real ORS routes through left and right via points.
- Every route is a genuine ORS response. Routes are validated and near-duplicates are rejected.
- The UI shows the actual number of distinct routes (1–3), explains when fewer than 3 were found, and labels
  each route's source.

Full method and limitations: [`ASSUMPTIONS_AND_LIMITATIONS.md` §2](ASSUMPTIONS_AND_LIMITATIONS.md#2-route-alternatives-method).

---

## 11. Explicit vs. engineering vs. optional

| Category | Items |
|----------|-------|
| **Stated in the brief** | G-1..3, IN-1..4, FR-1..6, RR-*, LR-*, RK-1..4, D-1..3, evaluation weights |
| **Engineering decisions** | A-1..A-16, no database, ORS + Open-Meteo, Leaflet, API versioning, validation ranges |
| **Optional (only after all of the above)** | Temperature/ice advisories (temperature is fetched and displayed but never classified, because the brief gives no rule for it), gust display, per-hazard heatmap layers, shareable URLs |
