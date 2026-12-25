# Chennai trip planner: standing rules

"AI-Based Personalized Itinerary Generation with Budget-Aware Planning and Guided Booking."
Final-year prototype. Read PLAN.md and PROGRESS.md before starting work. Update PROGRESS.md
and commit at the end of every phase. Chennai is the only destination for now; adding a city
must be a data change (`backend/data/cities/<slug>/`), not a code change. Dates are relative
to today; timezone Asia/Kolkata.

## HARD CONSTRAINTS
- Scheduling is done by a genetic algorithm only. No LLM scheduling, no ML model.
- No real payments, no scraping, no automated booking. Booking = pre-filled deep links to official sites plus a self-reported checklist. We cannot verify bookings, and the UI must say so.
- Intercity transport and hotels come from curated seed data. Label it "sample data" in the UI. Don't present invented fares as real.
- Local transport (bike/auto/cab) cost is an estimate, always labelled "est.", never bookable.
- No food cost line. Hotels only have breakfast_included (bool).
- Place facts (descriptions, narration scripts) come only from Google Places editorial summaries, Wikipedia summaries, or text the owner supplies. Never let an LLM invent facts about a place.
- Google API keys stay server-side. The browser key is separate, referrer-restricted and used only for the Maps Embed API. Cache all Google responses in a DB table with a TTL. (Exception forced by Google's terms: photo resource names may not be cached.)

## GOOGLE API RULE
Use Places API (New) and Routes API (computeRouteMatrix, with the X-Goog-FieldMask header). Do NOT use the legacy Places API or the Distance Matrix API: Google no longer lets new projects enable them, and coding assistants often generate them by default. For traffic-aware travel times, set routingPreference to TRAFFIC_AWARE_OPTIMAL with a future departureTime, check the current element limits for that mode, and batch accordingly. Read the current docs before writing the clients.
(Checked 2026-12-25: 100 elements per request for TRAFFIC_AWARE_OPTIMAL, 625 otherwise, 3,000 elements per minute.)

## STACK
React + Vite + TypeScript + Tailwind frontend. Python FastAPI backend with SQLAlchemy. SQLite locally, PostgreSQL in cloud. JWT email/password auth. pytest. Dockerfile for the backend. GitHub Actions CI/CD to Azure (backend on App Service or Container Apps, frontend on Static Web Apps, audio in Blob Storage). Keep it portable to AWS.

## WHEN TO ASK ME
Never ask me to paste secrets into the chat. When you need a key or account, stop, give me exact console steps, and name the .env variable to fill (.env is git-ignored). Until I've provided it, keep going on fixtures. Needed, in order:
- GOOGLE_MAPS_SERVER_KEY (Places API (New) + Routes API), before the first live Google call
- GOOGLE_MAPS_BROWSER_KEY (Maps Embed API only), Phase 4
- GitHub repo access, for CI
- Azure login and subscription, Phase 6
- AZURE_SPEECH_KEY and region, Phase 5b
- SMTP credentials only if I switch on email reminders (default off)

No LLM or other AI API keys are needed. Nothing in this app calls an LLM.

## Working notes
- Fixture values are drafted from general knowledge and carry `"status": "unverified"`. Keep that marker until the owner verifies a value.
- `docs/openapi.json` is the frozen contract. A test fails if the app drifts from it. Change it on purpose with `python -m scripts.export_openapi`, then `npm run gen:api` in frontend.
- All UI copy lives in `frontend/src/copy.ts`. The owner's copy is to be used verbatim.
- Plan times are naive wall-clock times in the city's timezone. Never convert them through the browser's timezone.
