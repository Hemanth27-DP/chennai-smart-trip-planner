# Build report, Phases 0 to 5b and 7

Checked on 25 December 2026: 163 backend tests pass, and 10 browser tests pass (5 flows, each at desktop and phone
size, with automatic accessibility checks). GitHub runs the same checks and builds the Docker image on every push. The demo
also ran on PostgreSQL 16. Feature-by-feature results: `TEST-RECORD.md`. Never tried: any live Google, Azure or email call.

## Run it
`python3 start.py` (Windows: `py start.py`) installs, starts and opens http://localhost:5173. No keys needed. See `README.md`.

## Acceptance demo
Mumbai to Chennai, 3 travellers, morning out, night back 2 days later, heritage + temples + beach, sample fares.
| Budget | Result |
|---|---|
| ₹15,000 | Train plan about ₹7,300 to ₹8,100 with 7 to 10 places, within budget. Flight plan about ₹34,000, marked over budget |
| ₹5,000 | Refused. The minimum is ₹5,390 (train ₹4,140 + one hotel night ₹1,250) |

The figures are ranges because the algorithm is random and each trip has its own seed.

## Phase 0: scaffold
**Check:** the README steps work on your machine; `.env` is ignored by git.
1. *Why FastAPI and React, not one framework?* The scheduler is Python, and the frozen API contract lets the two sides be built and tested apart. The cost is two deployments.
2. *How do you know the build is reproducible?* Direct dependencies are mostly pinned and npm has a lock file. Python's indirect dependencies are not locked, and CI has not run yet.
3. *How are secrets handled?* In a git-ignored `.env`, and the app refuses to start in production without a strong login secret. There is no secret manager yet.

**Improve:** get CI running (low effort, high impact); lock Python dependencies (low, medium).

## Phase 1: data and backend core
**Check:** go through `backend/data/cities/chennai/*.json` and change `unverified` to `verified` value by value; try a budget just under and just over the minimum.
1. *Where do your prices come from?* They are illustrative sample data, and the app says so. We cannot claim real-world accuracy.
2. *Does "within budget" mean the trip will cost that?* No. Fares and hotels are samples and rides are estimates from distance. It shows the method works, not a quote.
3. *Is adding a city really only data?* A test copies the Chennai folder to a new city and plans a trip there. The trip form would still need a city picker, because it uses the first city.

**Improve:** verify the data (medium, high); add a city picker (low, medium); time-of-day ride estimates (medium, medium).

## Phase 2: scheduler
**Check:** `pytest -q tests/test_scheduler.py`; read `validity.py` against your rules.
1. *How do you know no invalid plan is returned?* 200 random problems are checked by a second checker written separately, and every plan is checked again before it is saved. That is strong evidence, not a proof.
2. *Is the plan optimal?* No. The same inputs gave 7 to 10 places across 12 runs. We have not compared it with an exact method or another algorithm yet.
3. *What differs from the paper?* No crowding term, density is measured against a full day of 5 stops, unchanged parents can survive, and default weights favour less travel. The weights were chosen by judgement, not measured.

**Improve:** run the algorithm several times and keep the best (low, high); benchmark against Simulated Annealing (medium, high, Phase 7); tune weights with user ratings (medium, medium).

## Phase 3: web app
**Check:** run the demo on your phone; use only the keyboard; replace the wording in `frontend/src/copy.ts` with yours. A few messages (warnings, reasons, reminders) come from the backend.
1. *How was usability evaluated?* Only with automatic checks. No real users have tried it, so the user study matters.
2. *Is the login secure?* Passwords are hashed with Argon2 and trips are private to their owner. There is no rate limit or password reset, and the token is in browser storage, where a script injection could read it.
3. *Why show a plan that is over budget?* So people can see what flying would cost. It is clearly marked and only suggests free places.

**Improve:** test with 5 people (low, high); map view of each day (medium, high); rate limit logins (low, medium).

## Phase 4: edits and Place Guide
**Check:** swap a stop, rest instead, fill the rest slot again, change the return train; confirm the total follows.
1. *Why does Swap sometimes offer nothing?* Only 26 places exist, temples close at midday, and neighbouring stops stay fixed. In 12 demo trips 36% of stops had no alternative, and 37% had three.
2. *Could an edit break the plan?* Swaps and transport changes are checked against the same rules, and tests re-check the whole plan afterwards. Rest time is not checked, as specified.
3. *Why is 360° often missing?* Google's embed cannot say whether imagery exists. We only show places marked as checked, rather than a broken frame.

**Improve:** add 20 to 30 places (medium, high); let a swap move neighbouring stops (high, medium).

## Phase 5: booking and reminders
**Check:** open every link below by hand; tick a step and reload; see a reminder by planning a trip that leaves tomorrow.
1. *Is this really booking?* No. It is a guided checklist with links. We cannot see whether anything was booked, and the page says so.
2. *Why is the train link not pre-filled?* We found no documented way to pre-fill IRCTC, so the page lists the details to copy.
3. *What if prices differ from the plan?* They will. The user must compare, and the plan does not update from real prices.

**Improve:** let users enter the price they paid and compare it with the budget (low, high); calendar export (low, medium).

### Links for you to verify (`backend/config/vendors.json`)
None of these has been opened.
| For | Site | Pre-filled | Address |
|---|---|---|---|
| Train | IRCTC | No | `https://www.irctc.co.in/nget/train-search` |
| Bus | redBus | No | `https://www.redbus.in/` |
| Flight | Google Flights | Yes, undocumented | `https://www.google.com/travel/flights?q=One%20way%20flights%20from%20{from_code}%20to%20{to_code}%20on%20{date}` |
| Hotel | Booking.com | Yes, undocumented | `https://www.booking.com/searchresults.html?ss={area}&checkin={checkin}&checkout={checkout}&group_adults={guests}&no_rooms={rooms}&group_children=0` |
| Other modes | Google Maps | Yes, documented | `https://www.google.com/maps/dir/?api=1&origin={from}&destination={to}&travelmode=transit` |

Google Flights and Booking.com are search sites, not the airline's or hotel's own site. Change them if "official sites" should be stricter.

## Phase 5b: Video and Listen
**Check:** watch the 10 videos and read the 22 Wikipedia texts, then mark each `verified` in `guide.json` (unverified videos are hidden when `APP_ENV=prod`).
1. *Is the narration accurate?* It is the opening paragraph of each Wikipedia article, word for word, with a link and licence. Wikipedia itself can be wrong.
2. *Why is there no audio yet?* It needs an Azure Speech key. The recording and storage steps are tested only with stand-ins.
3. *Do all languages cover all places?* No. English and Tamil cover 22 of 26, Hindi 9.

**Improve:** record the audio (low, high); supply text for the 4 missing places (low, medium); native speakers check pronunciation (low, medium).

## Phase 7: comparison and user study
**Check:** read `docs/benchmark/README.md`; send feedback from the page footer, change it, then run `python -m scripts.export_feedback`.
1. *Which method is better?* Simulated annealing scored 0.5% to 8% higher at every size, in about the same time. It can add and remove stops; the paper's mutation cannot.
2. *Then why does the app use the genetic algorithm?* The project follows the paper and compares against it. Both give valid plans in under a second.
3. *Does higher fitness mean a better trip?* Not shown. Fitness is our formula. The feedback form is there to ask people, and nobody has answered yet.

**Improve:** let mutation add and remove stops (low, high); run the study with 15 to 20 people (medium, high); tune both methods (medium, medium).

## Redesign
The layout takes pickyourtrail.com as its example (photo start page with a trip search, filterable place cards, photo plan
cards, day tabs). No text, images or branding were copied, and there are no invented reviews or customer numbers.
Photos are from Wikimedia Commons under free licences, credited on `/credits` and in the Place Guide. They cover 24 of 26
places: none for Pondy Bazaar and Theosophical Society Gardens. The Fort Museum photo shows the fort, not the museum building.
Add or change photos in `backend/data/cities/chennai/photos.json` and its `photos` folder, then run `python -m scripts.seed`.

## All India to Tamil Nadu
**Hotel classes** come only from the price of one room for one night: Budget under ₹2,000, Mid-range ₹2,000 to ₹4,499, Premium
₹4,500 or more (`backend/app/services/tiers.py`). They are not star ratings.

**Lowest price** = cheapest return fares for the group + cheapest rooms for the nights stayed + estimated rides between the station
or airport and the hotel. A budget below it is "too low". It is worked out for each way of travelling and each hotel class.

**Changing a plan**: each option is tried on a copy of the plan first, so the price shown is the price you get. When new travel times
cut a day short, the genetic algorithm arranges that day again and the page names any place that had to go.

| Information | Source | Real? |
|---|---|---|
| Train numbers, names, times | [datameet/railways](https://github.com/datameet/railways), CC0, around 2016 | Real, may be out of date |
| Train fares | Distance formula | Sample |
| Buses, flights, hotels and their prices | Written for this project | Sample |
| Local rides | Distance and a rate per km | Estimate |
| Place names and descriptions | Wikipedia | Real, not checked by us |
| Hours, fees, visit times, ratings | General knowledge | Unverified |
| Photos | Wikimedia Commons, credited on `/credits` | Real |
| Videos | YouTube, linked and credited | Real, not watched by us |

## Set up keys when you are ready
Put values in `.env` in the repo root, never in chat.

**`GOOGLE_MAPS_SERVER_KEY`**
1. In https://console.cloud.google.com create a project and turn on billing.
2. APIs & Services > Library: enable **Places API (New)**, **Routes API** and **Street View Static API** (the last one is for `python -m scripts.check_street_view`).
3. APIs & Services > Credentials > Create credentials > API key. Restrict it to those three APIs, and to your server's IP address once it is deployed.
4. Set a budget alert under Billing before the first call.

**`GOOGLE_MAPS_BROWSER_KEY`**: enable **Maps Embed API**, create a second key, restrict it to that API and to the
websites `http://localhost:5173/*` and your live address.

**`AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`**: in https://portal.azure.com create a Speech resource, then copy Key 1
and the region from Keys and Endpoint. Then run `python -m scripts.generate_audio`.

**What Google will cost:** a new hotel, weekday and set of places looks up about 225 pairs for cars and 225 for bikes.
At the [India prices](https://developers.google.com/maps/billing-and-pricing/pricing-india) read on 25 December 2026 ($3.00
and $4.50 per 1,000) that is about $1.70 per plan, with roughly 31 such plans a month free. Repeats within 24 hours come
from the cache. Whether your account gets India prices depends on your billing account.

**Google's terms:** they limit storing Places content beyond what the terms allow. We cache responses for 24 hours, as
you asked, but never photo names, which Google forbids. Check the 24 hours against the current terms before going live.
