# Chennai trip planner

AI-Based Personalized Itinerary Generation with Budget-Aware Planning and Guided Booking. A final-year prototype.

Enter where you start, your dates, group size, budget and interests. You get one budget-checked Chennai plan per
way of travelling (train, bus, flight), can swap stops, and then follow a booking checklist.

**All fares, hotels, opening hours and entry fees are unverified sample data.** Nothing is booked or paid for here.

## Run it
Needs Python 3.12+ and Node 22+. No keys are needed: the app uses fixtures until you add some.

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
To start clean, stop the API and delete `backend/var/app.db`.

## Test it
```bash
cd backend && ruff check app scripts tests && pytest -q
cd frontend && npm run lint && npm run build && npm run e2e
```

## Layout
| Path | What it holds |
|---|---|
| `backend/app/scheduler` | Genetic algorithm, the validity rules, and the `Scheduler` interface |
| `backend/app/clients` | Places, Routes and TTS interfaces, each with fixture and live versions, and the cache |
| `backend/app/services` | Feasibility, filtering, budget, planning, edits, booking, reminders, Place Guide |
| `backend/data/cities/<slug>` | All city data. Copy the folder to add a city |
| `backend/config/vendors.json` | Booking link templates |
| `docs/openapi.json` | Frozen API contract |
| `frontend/src/copy.ts` | Every piece of UI text |

Copy `.env.example` to `.env` to add keys. See `PLAN.md` and `PROGRESS.md` for status.
