# Loom walkthrough outline (target 7–8 minutes, hard limits 5–10)

**Before recording**
- Open the live Netlify app and run one trip ~2 minutes beforehand, so Render's free service is awake
  (a cold start can take 30–60 s).
- Tabs ready: live app, GitHub repo (README), `backend/apps/trips/domain/`, `docs/REQUIREMENTS_TRACEABILITY.md`.
- Browser zoom ~110%, notifications off, devtools console open on a second screen to show it is clean.
- Suggested trips: **Chicago, IL → Denver, CO** (3 routes); **Los Angeles, CA → Phoenix, AZ**
  (1 route: shows honest route counts). If real weather is stormy somewhere that day, use a trip
  through it to show elevated risk live.

| Time | Section | Show | Say (key points) |
|------|---------|------|------------------|
| 0:00–0:30 | Intro | Live app | What it does in one sentence: compares truck routes by forecast risk at the time the truck reaches each point, adjusted for load, and recommends the safest. Stack: React + Django, ORS HGV routing, Open-Meteo, Leaflet. |
| 0:30–1:45 | Trip form | Fill Chicago → Denver, 42,000 lb, 25 mi | Place search must pick a real geocoded result; departure is sent with its timezone; client and server validation (try weight 0 to show an inline error). |
| 1:45–3:15 | Results | Banner, summary, route cards | Recommendation and its deciding reason. Ranking rule from the brief: No Travel routes are ineligible; then fewest Severe miles → fewest High → lowest average risk → shortest time. Risk-mile bar per route. Honest count ("3 distinct routes found"). |
| 3:15–4:45 | Map | Click cards and lines; open a checkpoint popup; checkpoint table "show on map" | Every line is a real provider route. Selection syncs both ways. Checkpoint popup: mile, ETA, forecast hour used, wind/rain/snow, per-hazard level, load rule if applied. Marker size/outline encode risk, not just colour. |
| 4:45–5:45 | Heatmap | Drag the slider 0 → 48 h; toggle heatmap | Corridor forecast for any hour after departure. Data is fetched once; the slider filters locally (no new requests: show the Network tab). Unknown = hollow/dashed, "no data, not safe", never shown as Low. |
| 5:45–6:30 | Edge cases | LA → Phoenix | Only one distinct route exists: the app says so instead of inventing alternatives; provider warnings are shown. Mention no-safe-route and missing-weather handling (covered by E2E tests). |
| 6:30–7:45 | Engineering | README, `domain/`, traceability | Stateless modular monolith; all risk logic in a pure-Python domain layer, unit-tested at every threshold edge. ORS key only in backend env. Tests: 255 backend, 60 frontend unit, 26 Playwright E2E on desktop + touch phone, axe accessibility scan. Requirements traced to code and tests. |
| 7:45–8:15 | Limitations and close | README "Known limitations" | Proportional ETAs (no HOS/stops), forecast grid resolution, gusts/temperature not classified (no rule in brief), free-tier cold starts, OSM tiles for demo use. Thanks. |

**If something goes wrong live**
- Slow first response: say it is the free-tier cold start and keep talking through the form.
- A provider error: the app shows a friendly message with a reference ID; that is itself worth showing.
