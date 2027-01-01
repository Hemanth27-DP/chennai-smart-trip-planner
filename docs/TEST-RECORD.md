# Feature test record

Run on 25 December 2026 against the running app with a new database and sample data. Every plan was also re-checked separately:
no overlaps, no repeated place, lunch hour free, visits inside opening hours, and costs that add up.

| Feature | Result | Seen |
|---|---|---|
| Sign up | Pass | account created, token issued |
| Sign up twice with the same email is refused | Pass |  |
| Log in; wrong password refused | Pass |  |
| Pages with trips need a login | Pass |  |
| 26 places, 24 photos load with credit | Pass | 26 places, 24 with photos |
| Bad trips refused (past date, return before departure, no interests, too long) | Pass |  |
| Budget too low: refused with the amount needed | Pass | minimum ₹5390 |
| Demo: Mumbai, 3 people, ₹15,000 | Pass | train ₹7804, 8 places, flight ₹33782, 7 places |
| Plans from Mumbai | Pass | train ₹5559 (10 places), flight ₹26760 (9 places) |
| Plans from Bengaluru | Pass | train ₹7635 (13 places), bus ₹8187 (11 places), flight ₹19255 (7 places) |
| Plans from Hyderabad | Pass | train ₹5400 (8 places), bus ₹8380 (9 places), flight ₹22594 (12 places) |
| Plans from Coimbatore | Pass | train ₹5983 (12 places), bus ₹6517 (10 places), flight ₹19700 (10 places) |
| Plans from Delhi | Pass | train ₹5689 (5 places), flight ₹32831 (10 places) |
| Interest: Heritage | Pass | 5 places, all heritage |
| Interest: Temples | Pass | 5 places, all temples |
| Interest: Beaches | Pass | 4 places, all beaches |
| Interest: Museums | Pass | 3 places, all museums |
| Interest: Nature | Pass | 3 places, all nature |
| Interest: Shopping | Pass | 2 places, all shopping |
| Group sizes 1 and 12 | Pass | 1: 1 room(s), 12: 6 room(s) |
| Hotel type is respected | Pass | budget ₹7570, mid ₹12685, premium ₹13424 |
| Pace changes the number of stops | Pass | {'relaxed': [4, 3, 5], 'packed': [9, 13, 12]} |
| Must-see places are included when they fit | Pass | [2, 2] of 2 |
| Same-day, 1-day and longest trips | Pass | 0 nights: 3 plans, 1 nights: 3 plans, 6 nights: 3 plans |
| Swap a place | Pass | the cost change shown beforehand matched |
| Rest instead of a place, then add a place back | Pass | rested and refilled |
| Change arrival and departure service | Pass | 13 changes made on trips from Bengaluru, Coimbatore and Hyderabad, each with the promised cost; 21 others refused with a reason |
| Place guide for all 26 places | Pass | photos 24, descriptions 22, videos 10, narration 0, 360° 0 (needs key) |
| Another account cannot see or change the trip | Pass |  |
| Choose a plan, then it is locked | Pass |  |
| Booking checklist: links and ticks saved | Pass | IRCTC, IRCTC, Booking.com |
| Reminders appear the day before, and can be dismissed | Pass | Your trip to Chennai starts tomorrow. |
| Changing a trip removes its old plans | Pass |  |
| My trips lists drafts and chosen trips | Pass | 28 drafts, 2 chosen |

In a real browser, at desktop and phone size, with an accessibility scan on each screen (`frontend/e2e/flow.spec.ts`): the full demo from
start page to booking checklist, three plans from Bengaluru, start-page picks kept through sign-up, and error messages with retry. All 8 pass.

## All India to Tamil Nadu (25 December 2026)

| Check | Result | Seen |
|---|---|---|
| Backend tests | Pass | 198 |
| Browser tests, desktop and phone, with accessibility scans | Pass | 9 flows on each |
| Change transport: services that can be chosen | Fixed | 22 of 104 before, 103 of 104 after; the other gives its reason |
| Swap a place: stops with another place to choose | Fixed | 101 of 113 before, 113 of 113 after |
| Switch between train, bus and flight | Pass | the total matched the amount shown before the change |
| Change hotel, add a place, one way by another mode | Pass | the total matched the amount shown before the change |
| Every city can be reached from every state and union territory | Pass | 57 starting cities, 10 destinations |
| Budget too low is said while typing | Pass | with the lowest price and an amount that works |
| Sign-up code: right, wrong, expired, too many tries | Pass | an account can't be used before its email is confirmed |
| Video that can't play | Pass | the photo and a link are shown instead |

Photos: 170 of 201 places. Descriptions: 184 of 201. Videos: 27.

## Second brief, first part (25 December 2026)

| Check | Result | Seen |
|---|---|---|
| Backend tests | Pass | 221 |
| Demo A: Mumbai to Chennai, 3 people, ₹15,000 | Pass | train about ₹6,500 within budget, flight about ₹37,000 over budget |
| Demo B: the same with ₹5,000 | Pass | refused, the minimum is ₹5,060 |
| Demo C: swap a stop, rest, earlier then later return train | Pass | every step passes the independent check |
| Demo D: leaving in 3 days | Pass | warning shown, plans made |
| Demo E: overnight train | Pass | nights, hotel cost and first visit follow the arrival time |
| Demo F: Coimbatore to Madurai, no flight | Pass | only the services that exist |
| City data check | Pass | 10 of 10 cities have 20 or more places and 8 hotels |
| Benchmark | Pass | 1,680 runs, all valid |
| Outside services (`start.py --apis`) | Off | none has a key, so none has been called live |

The demos are in `backend/tests/test_demos.py`.

## Beyond the base paper (29 December 2026)

| Check | Result | Seen |
|---|---|---|
| Backend tests | Pass | 247 |
| Browser tests, desktop and phone, with accessibility scans | Pass | 10 flows on each |
| Avoided types and places | Pass | never planned, never offered as a swap or an addition |
| Ride limit of 30 minutes, Chennai and Ooty | Pass | no ride between stops is longer |
| Three travellers with different interests | Pass | everyone gets at least one stop they like |
| Running late and skipping, every 2 hours of a trip | Pass | nothing overlaps, stops already begun never change |
| Saving a delay on the day | Pass | with the clock set to the trip; the plan passes its check |
| A database made by the version before | Pass | trips and plans open as before |

## Not tested

- Live Google calls (places, travel times, photos, 360°): no keys yet.
- Voice recording: no Azure Speech key yet.
- Sending real emails (codes and reminders): no mail account is set up. Tested with a stand-in.
- What the booking sites show after a link opens.
- Watching the 27 videos. The player loads, but this test machine can't reach YouTube's video servers.
- Whether the sample hours, fees, fares and hotels are right.
