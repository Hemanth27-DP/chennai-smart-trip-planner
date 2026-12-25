# Project rules

"AI-Based Personalized Itinerary Generation with Budget-Aware Planning and Guided Booking." A final-year prototype.

These are the design rules the code follows. To run the project, see `README.md` or `HOW-TO-RUN.txt`. For status, see
`PLAN.md` and `PROGRESS.md`. Trips start in any Indian state or union territory and go to Chennai or another Tamil Nadu
city (10 so far). Adding a city must be a data change (`backend/data/cities/<slug>/`), not a code change. Dates are relative to today; the timezone is Asia/Kolkata.

## Hard constraints
- Scheduling is done by a genetic algorithm only. No language model and no machine learning model does it. (Simulated annealing is in the code for comparison only.)
- No real payments, no scraping, no automated booking. Booking = links to booking sites plus a self-reported checklist. We cannot verify bookings, and the UI must say so.
- Intercity transport and hotels come from curated seed data. Label it "sample data" in the UI. Don't present invented fares as real. Train names and times are from a public timetable (around 2016) and must be labelled as possibly out of date.
- Never claim what isn't built. Words on the pages must match what the app does.
- Voice recordings are made ahead of time, never when a visitor asks. An empty tab or a broken embed is never shown.
- Every city has at least 20 places. `python -m scripts.check_data` checks this and the sample fares.
- Local transport (bike/auto/cab) cost is an estimate, always labelled "est.", never bookable.
- No food cost line. Hotels only have breakfast_included (bool).
- Place facts (descriptions, narration scripts) come only from Google Places editorial summaries, Wikipedia summaries, or text the owner supplies. Facts about a place are never invented.
- Photos and clips must be freely licensed or embedded from YouTube, and always credited. Clips start without sound.
- Google API keys stay server-side. The browser key is separate, referrer-restricted and used only for the Maps Embed API. Cache all Google responses in a DB table with a TTL. (Exception forced by Google's terms: photo resource names may not be cached.)

## Google APIs
Use Places API (New) and Routes API (computeRouteMatrix, with the X-Goog-FieldMask header). Do NOT use the legacy Places API or the Distance Matrix API: Google no longer lets new projects enable them. For traffic-aware travel times, set routingPreference to TRAFFIC_AWARE_OPTIMAL with a future departureTime, check the current element limits for that mode, and batch accordingly.
(Checked 2026-12-25: 100 elements per request for TRAFFIC_AWARE_OPTIMAL, 625 otherwise, 3,000 elements per minute.)

## Stack
React + Vite + TypeScript + Tailwind frontend. Python FastAPI backend with SQLAlchemy. SQLite locally, PostgreSQL in cloud. JWT email/password auth. pytest. Dockerfile for the backend. GitHub Actions for tests. The hosting provider is not chosen yet.

## Keys
Keys go in `.env`, which is git-ignored, and never in the code or in messages. Without a key the app uses sample data.
| Key | Needed for |
|---|---|
| `GOOGLE_MAPS_SERVER_KEY` | Places API (New), Routes API and the 360° check |
| `GOOGLE_MAPS_BROWSER_KEY` | 360° views (Maps Embed API only) |
| `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` | Recording the narration |
| `SMTP_` values | Sending the sign-up code by email, and reminders if switched on. Without them the code is shown on the page (never in production) |

The app calls no language model, so it needs no key for one.

## Working notes
- Fixture values are drafted from general knowledge and carry `"status": "unverified"`. Keep that marker until the owner verifies a value.
- `docs/openapi.json` is the frozen contract. A test fails if the app drifts from it. Change it on purpose with `python -m scripts.export_openapi`, then `npm run gen:api` in frontend.
- A hotel's class comes only from its price for one room for one night: `backend/app/services/tiers.py`. A test keeps the data to it.
- The price shown before a change must be the price after it. `backend/app/services/edits.py` works out previews by making the change on a draft.
- All UI copy lives in `frontend/src/copy.ts`. Text supplied by the project owner is used word for word.
- A plan that fails `backend/app/services/checks.py` on anything but the budget is not saved. Keep that file free of scheduler imports.
- Plan times are naive wall-clock times in the city's timezone. Never convert them through the browser's timezone.
