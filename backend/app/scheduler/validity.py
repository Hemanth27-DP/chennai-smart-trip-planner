"""Rules every itinerary must obey. The scheduler, the edit endpoints and the tests all use this module."""
from .base import HOTEL, STEP, DayWindow, Place, Problem, Schedule, Visit


def travel_slot(free_from: int, free_to: int, needed: int, lunch: tuple[int, int]) -> tuple[int, int] | None:
    """Latest departure and arrival that fit in the gap without using the lunch block."""
    for lo, hi in ((max(free_from, lunch[1]), free_to), (free_from, min(free_to, lunch[0]))):
        if hi - lo >= needed and hi >= lo:
            return hi - needed, hi
    return None


def visit_problems(v: Visit, place: Place, window: DayWindow, lunch: tuple[int, int]) -> list[str]:
    out = []
    if not place.open_during(v.start, v.end, window.date):
        out.append(f"{place.name} is not open for the whole visit")
    if not place.visit_min <= v.end - v.start <= place.visit_max:
        out.append(f"{place.name}: visit length outside {place.visit_min}-{place.visit_max} min")
    if v.start < lunch[1] and v.end > lunch[0]:
        out.append(f"{place.name} overlaps the lunch break")
    if v.start < window.start:
        out.append(f"{place.name} starts before the day can begin")
    if v.end > window.end:
        out.append(f"{place.name} ends after the day must finish")
    return out


def gap_ok(p: Problem, a, a_end: int, b, b_start: int) -> bool:
    leg = p.legs.get((a, b))
    return leg is not None and travel_slot(a_end, b_start, leg.minutes, p.lunch) is not None


def ride_ok(p: Problem, a, b) -> bool:
    """The traveller can refuse single rides above a length."""
    return p.max_ride is None or p.legs[a, b].minutes <= p.max_ride


def spend(p: Problem, schedule: Schedule) -> float:
    total = 0.0
    for visits in schedule:
        if visits:
            stops = [HOTEL, *(v.place_id for v in visits), HOTEL]
            total += sum(p.legs[a, b].cost for a, b in zip(stops, stops[1:]))
            total += sum(p.places[v.place_id].fee * p.group for v in visits)
    return total


def violations(p: Problem, schedule: Schedule) -> list[str]:
    out: list[str] = []
    if len(schedule) != len(p.days):
        return ["Schedule and trip have a different number of days"]
    seen: set[int] = set()
    for window, visits in zip(p.days, schedule):
        prev, prev_end = HOTEL, window.start
        for v in visits:
            place = p.places.get(v.place_id)
            if place is None:
                out.append(f"Unknown place {v.place_id}")
                return out
            if v.place_id in seen:
                out.append(f"{place.name} is repeated")
            seen.add(v.place_id)
            out += visit_problems(v, place, window, p.lunch)
            if not gap_ok(p, prev, prev_end, v.place_id, v.start):
                out.append(f"Not enough time to reach {place.name}")
            elif not ride_ok(p, prev, v.place_id):
                out.append(f"The ride to {place.name} is longer than {p.max_ride} min")
            prev, prev_end = v.place_id, v.end
        if visits and not gap_ok(p, prev, prev_end, HOTEL, window.end):
            out.append(f"Day {window.day}: not enough time to get back to the hotel")
        elif visits and not ride_ok(p, prev, HOTEL):
            out.append(f"Day {window.day}: the ride back to the hotel is longer than {p.max_ride} min")
    if not out and p.spend_cap is not None and spend(p, schedule) > p.spend_cap + 1e-6:
        out.append("Entry fees and local rides exceed the remaining budget")
    return out


def fit_visit(p: Problem, place: Place, window: DayWindow, prev, prev_end: int, nxt, nxt_start: int,
              length: int | None = None, prefer: int | None = None,
              bounds: tuple[int, int] | None = None) -> Visit | None:
    """Place one visit between two fixed stops, or return None. Picks the start closest to `prefer`
    (or the earliest), and the longest allowed stay up to `length`."""
    lo, hi = max(prev_end, window.start), min(nxt_start, window.end)
    if bounds:
        lo, hi = max(lo, bounds[0]), min(hi, bounds[1])
    leg = p.legs.get((prev, place.id))
    if leg is None or (place.id, nxt) not in p.legs:
        return None
    if not ride_ok(p, prev, place.id) or not ride_ok(p, place.id, nxt):
        return None
    lo = max(lo, prev_end + leg.minutes)
    starts = range(-(-lo // STEP) * STEP, hi - place.visit_min + 1, STEP)
    if prefer is not None:
        starts = sorted(starts, key=lambda s: abs(s - prefer))
    longest = min(place.visit_max, max(place.visit_min, length or place.visit_max))
    for s in starts:
        for d in range(longest, place.visit_min - 1, -STEP):
            v = Visit(s, s + d, place.id)
            if (v.end <= hi and not visit_problems(v, place, window, p.lunch)
                    and gap_ok(p, prev, prev_end, place.id, s) and gap_ok(p, place.id, v.end, nxt, nxt_start)):
                return v
    return None
