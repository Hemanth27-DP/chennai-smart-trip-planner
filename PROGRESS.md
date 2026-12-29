# Progress

## Done
- **Phase 0**: repo layout, rules, CI on GitHub (tests, builds, Docker image).
- **Phase 1**: models, seed data for Chennai with 5 origin cities, fixture and live clients, database cache, feasibility, filtering, budget.
- **Phase 2**: genetic scheduler, validity checker, plan generation, frozen contract in `docs/openapi.json`.
- **Phase 3**: web app: landing, login, trip form, budget result, plan comparison, plan detail.
- **Phase 4**: place swap, rest time, transport change, Place Guide with Photos and 360° tabs.
- **Phase 5**: confirm screen, booking checklist, My Trips, in-app reminders, optional email script (off).
- **Phase 5b**: Video and Listen tabs behind `FEATURE_VIDEO_LISTEN`, recording script, local and Azure Blob storage. 10 videos seeded: YouTube allows embedding all of them, but nobody has watched them. English descriptions and narration text for 22 places, Tamil for 22, Hindi for 9, copied from Wikipedia and unverified. No audio recorded yet.
- **Redesign** (25 December 2026): photo-led screens inspired by pickyourtrail.com, 24 credited Wikimedia Commons cover photos, trip search and place picks on the start page, `/credits`. Every feature re-tested: `docs/TEST-RECORD.md`.
- **Phase 7**: simulated annealing behind the Scheduler interface (comparison only, the app still uses the genetic algorithm), `scripts/benchmark.py` with results in `docs/benchmark/`, feedback form at `/feedback`, `scripts/export_feedback.py`.
- **Browsing** (25 December 2026): places sorted by type and part of the city (`area` in `pois.json`, unverified), `/places` page with search and filters, must-see list by type, My Trips by stage, `start.py` to run everything locally.
- **All India to Tamil Nadu** (25 December 2026):
  - 57 starting cities covering all 28 states and 8 union territories; 10 destinations with 201 places in 12 types.
  - Trains: real numbers, names and times from the public timetable at github.com/datameet/railways (CC0, around 2016). Fares, buses, flights and hotels are still sample data.
  - Change was broken: any service that moved a day was refused (22 of 104 could be chosen). Now the genetic algorithm fits the stops around the new times (103 of 104), and transport mode and hotel can be switched and places added. Each shows the price change first.
  - `POST /api/quote` gives the lowest price per mode and hotel class while the form is filled in.
  - Sign-up needs a 6-digit code (10 minutes, 5 tries, 30 seconds between codes). Password boxes have a show button.
  - Clips play without sound first, from YouTube. Photos and texts for the new cities are from Wikimedia Commons and Wikipedia, unverified.
- **Second brief, first part** (25 December 2026):
  - Fares follow the 2025 railway fare table and looked-up bus and flight prices per km. Before, a bus cost about three times a sleeper train. Still sample data.
  - Every city has at least 20 places (Chennai 55) and 8 hotels. `scripts/check_data.py` keeps it so.
  - The change panel is at the top of the plan, and a chosen plan can be opened again (`POST /api/trips/{id}/reopen`).
  - `services/checks.py` works every rule out again for each saved plan, and the page shows the result.
  - Greedy planner added to the benchmark (1,680 runs), with charts on the Method page.
  - `start.py --apis` says which outside services are connected. None is yet.
  - New wording on every page, one-row trip search, slim bar for picked places, drawn cards where a photo is missing, and no empty tabs in the place guide.
- **Beyond the base paper** (29 December 2026): what the paper lists as missing, now in the app:
  - Every single ride over 30 minutes costs points. Mutation adds and removes stops, selection is stronger, 60 rounds.
    The paper's own version is kept in `scheduler/paper.py` for the benchmark.
  - Avoid list: types of place, single places, and a limit on single rides. All are hard rules for new plans and suggestions.
  - Each traveller can have their own likes and avoids. One person's avoid counts for all. `fair_share` balances the likes.
  - `services/live.py`: running late or skipping a stop arranges the rest of the day again, shown first and saved on request.
    Before the trip it works as practice and saves nothing. It follows the clock, not the location.
  - Each stop shows the time from the stop before it, and each day its total and longest ride.

## Next
1. Read the Wikipedia text and watch the videos, then mark them verified. Four places have no text: Thiruvanmiyur Beach, Fort Museum, Birla Planetarium, Theosophical Society Gardens.
2. Add Google keys, then make the first live calls. The live clients have only been tested against fake responses.
3. Add Azure Speech, then `python -m scripts.generate_audio`.
4. Phase 6 (free cloud, provider to be chosen). Add Alembic migrations first: tables are created on start, which cannot alter an existing database.

## Decisions
- "Return" date and time mean when the group leaves the destination. Each service within 4 hours of the requested time is considered and the cheapest wins.
- The minimum budget covers the round trip, the hotel, and rides between the station or airport and the hotel. Sightseeing rides and entry fees come on top.
- An over-budget plan is still shown, marked as such, and only suggests places that are free to enter.
- Vehicle mix (bike/auto/cab) is the cheapest that seats the group. The ride time is that of the slowest vehicle.
- One travel-time matrix is used per plan (10:00 on Day 1), not one per hour. Doing it per hour would multiply Google costs.
- Default preference weights favour fewer transfers (1.0). The paper leaves weights to the user.
- Photo names are never cached because Google's terms forbid it. This is the one exception to "cache all Google responses".

- 360° shows only for places with `street_view_ok: true`, because the Embed API cannot report missing imagery. `scripts/check_street_view.py` sets it (needs Street View Static API on the server key), or set it by hand.
- Unverified videos show in dev and are left out when `APP_ENV=prod`.
- With live routes the shortlist is 12 places instead of 30, because each pair of places is billed.

## Known weaknesses
- Real fares and room prices need a paid or approved partner service. None is connected.
- Buses are listed only for cities up to 620 km away in a straight line. Flights go to the nearest airport.
- A plan with the same inputs differs between trips because the algorithm is random.
- Login tokens are kept in localStorage, and there is no rate limit or password reset.

## Open questions
- `street_view_ok`: the owner agreed on 25 December 2026 to use the Street View Static API. Run `scripts/check_street_view.py` once the server key is set.
- Every value in `backend/data/cities` needs your check.
