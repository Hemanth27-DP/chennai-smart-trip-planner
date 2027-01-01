# Tamil Nadu trip planner

AI-Based Personalized Itinerary Generation with Budget-Aware Planning and Guided Booking. A final-year prototype.

Choose where you start (any state in India), one of 10 Tamil Nadu cities, your dates, group size, budget and interests. The
lowest price shows as you type. You get one budget-checked plan per way of travelling (train, bus, flight), can change the
transport, hotel and places with the total updating each time, and then follow a booking checklist. You can list things to avoid,
give each traveller their own interests, and replan the rest of a day when you run late.

**All fares, hotels, opening hours and entry fees are unverified sample data.** Train names and times come from a [public
copy of the Indian Railways timetable](https://github.com/datameet/railways) from around 2016 and may be out of date.
Nothing is booked or paid for here.

## Run it
Needs [Python 3.12+](https://www.python.org/downloads/), [Node 22+](https://nodejs.org/) and [Git](https://git-scm.com/downloads).
No keys are needed: the app uses sample data until you add some.

```bash
git clone https://github.com/Hemanth27-DP/chennai-smart-trip-planner.git
cd chennai-smart-trip-planner
python3 start.py        # Windows: double-click start.bat, or type py start.py
```
It installs what it needs, starts everything and opens http://localhost:5173. Stop with Ctrl+C.

To run the two parts yourself, for development:
```bash
# Terminal 1: API on http://localhost:8000 (docs at /docs). Creates and seeds SQLite on first start.
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload

# Terminal 2: web app on http://localhost:5173
cd frontend
npm install
npm run dev
```

After editing files in `backend/data/cities`, reload them with `python -m scripts.seed`.
The app also does this by itself on start when the files have changed. To start clean, stop the app and delete
`backend/var/app.db`. This also deletes saved accounts and trips.

## Email codes
Signing up asks for a 6-digit code. Until email is set up, the page shows the code itself. The settings are in `.env.example`.

## Scripts
Run from `backend` with the virtual environment active.
| Command | What it does |
|---|---|
| `python -m scripts.check_apis` | Say which outside services are connected. Also `python3 start.py --apis` |
| `python -m scripts.check_data` | Check every city: number of places, fares, times and distances |
| `python -m scripts.benchmark` | Compare the schedulers, see `docs/benchmark` |
| `python -m scripts.export_feedback` | Save the user study answers as CSV, without names |
| `python -m scripts.seed` | Load `data/cities` into the database |
| `python -m scripts.import_timetable` | Rebuild `data/india/trains.json` from the public railway files |
| `python -m scripts.make_transport` | Rebuild every city's `transport.json`: real train times, sample fares, buses and flights |
| `python -m scripts.fetch_wikipedia` | Copy descriptions and narration text from Wikipedia, word for word |
| `python -m scripts.check_street_view` | Record which places have 360° imagery |
| `python -m scripts.generate_audio` | Record narration once per place and language |
| `python -m scripts.send_reminders` | Email due reminders, if switched on |
| `python -m scripts.export_openapi` | Change the frozen API contract on purpose |

## Test it
```bash
cd backend && ruff check app scripts tests && pytest -q -n auto
cd frontend && npm run lint && npm run build && npm run e2e   # first time: npx playwright install chromium
```
The browser tests start their own API and web server. Activate the backend virtual environment first.

## Layout
| Path | What it holds |
|---|---|
| `start.py` | Installs and runs the whole app on your computer. `start.bat` does it on Windows with a double-click |
| `backend/app/scheduler` | Genetic algorithm, the validity rules, and the `Scheduler` interface |
| `backend/app/clients` | Places, Routes and TTS interfaces, each with fixture and live versions, and the cache |
| `backend/app/services/checks.py` | Checks every finished plan again, sharing no code with the scheduler |
| `backend/app/services` | Feasibility, filtering, budget, planning, edits, booking, reminders, Place Guide |
| `backend/data/cities/<slug>` | All city data. Copy the folder to add a city |
| `backend/data/india` | Starting cities for every state, and the trains between them |
| `backend/config/vendors.json` | Booking link templates |
| `docs/openapi.json` | Frozen API contract |
| `frontend/src/copy.ts` | Every piece of UI text |

Copy `.env.example` to `.env` to add keys. See `PROJECT-RULES.md` for the design rules, and `PLAN.md` and `PROGRESS.md` for status.
