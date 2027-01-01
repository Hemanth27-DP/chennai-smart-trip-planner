"""Build, price and store plans. Edits reuse the same context and the same item builder."""
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..clients.factory import places_client, routes_client
from ..models import POI, Hotel, LocalRate, Plan, PlanItem, TransportOption, Trip
from ..scheduler.base import (
    HOTEL,
    STEP,
    DayWindow,
    Leg,
    Problem,
    Schedule,
    Scheduler,
    Visit,
    Weights,
    minutes,
)
from ..scheduler.ga import GeneticScheduler
from ..scheduler.validity import travel_slot, violations
from .budget import Rate
from .checks import require_sound
from .filtering import allowed, matching, pick_hotel, shortlist
from .journeys import Journey, best_journey, journey
from .travel import legs_between

HUB_IN, HUB_OUT = "hub_in", "hub_out"
MAX_PLACES = {"fixture": 30, "google": 12}  # live route lookups are billed per pair of places
LOCAL_RESERVE = 0.15  # share of the money left after intercity fares that the hotel may not use
DEFAULT_SCHEDULER = GeneticScheduler  # a project rule: the app schedules with the genetic algorithm only
MODE_ORDER = ["train", "bus", "flight"]

Rests = dict[int, list[tuple[int, int]]]  # day -> [(start, end)]


@dataclass
class Context:
    trip: Trip
    journey: Journey
    hotel: Hotel | None
    rooms: int
    problem: Problem
    pois: dict[int, POI]

    @property
    def nights(self) -> int:
        return self.journey.nights if self.hotel else 0

    @property
    def base_name(self) -> str:
        return self.hotel.name if self.hotel else self.trip.city.hubs[self.journey.out.mode]["name"]


def _load(db: Session, model, trip: Trip) -> list:
    return list(db.scalars(select(model).filter_by(city_id=trip.city_id).order_by(model.id)))


def transport_for(db: Session, trip: Trip) -> list[TransportOption]:
    return [o for o in _load(db, TransportOption, trip) if o.origin == trip.origin]


def local_rates(db: Session, trip: Trip) -> list[Rate]:
    return [Rate(r.mode, r.rate_per_km, r.min_fare, r.max_pax, r.max_km) for r in _load(db, LocalRate, trip)]


def _windows(trip: Trip, j: Journey, legs: dict[tuple, Leg], has_hotel: bool) -> list[DayWindow]:
    plan, hubs = trip.city.planning, trip.city.hubs
    first, last = j.out_arr.date(), j.back_dep.date()

    def ride(a, b) -> int:
        return legs[a, b].minutes if has_hotel else 0
    out = []
    for n in range((last - first).days + 1):
        day = first + timedelta(days=n)
        start, end = minutes(plan["day_start"]), minutes(plan["day_end"])
        if n == 0:
            ready = j.out_arr.hour * 60 + j.out_arr.minute + ride(HUB_IN, HOTEL) + plan["checkin_buffer_min"]
            start = max(start, math.ceil(ready / STEP) * STEP)
        if day == last:
            leave = j.back_dep.hour * 60 + j.back_dep.minute - ride(HOTEL, HUB_OUT)
            end = min(end, (leave - hubs[j.back.mode]["departure_buffer_min"]) // STEP * STEP)
        out.append(DayWindow(n + 1, day, start, end))
    return out


def fixed_costs(trip: Trip, j: Journey, hotel: Hotel | None, rooms: int, legs: dict[tuple, Leg]) -> float:
    total = j.fare(trip.group_size)
    if hotel:
        total += hotel.price_per_night * rooms * j.nights + legs[HUB_IN, HOTEL].cost + legs[HOTEL, HUB_OUT].cost
    return total


def build_context(db: Session, trip: Trip, j: Journey, hotel: Hotel | None, rooms: int,
                  keep: set[int] = frozenset(), wider: bool = False, only: set[int] | None = None) -> Context:
    """keep: places that must stay available. wider: offer every place in the city, not only the chosen interests
    (sample travel times only, because live lookups are billed). only: offer nothing but these places."""
    city = trip.city
    hub_in, hub_out = city.hubs[j.out.mode], city.hubs[j.back.mode]
    base = (hotel.lat, hotel.lng) if hotel else (hub_in["lat"], hub_in["lng"])
    must = set(trip.must_see_poi_ids or [])
    pois = {p.id: p for p in _load(db, POI, trip)}
    wanted = [p for p in pois.values() if p.id in keep or p in allowed([p], trip)]
    routes = routes_client(db, city)
    limit, asked = MAX_PLACES[routes.source], must | set(keep)
    if only is not None:
        choice = [pois[i] for i in only]
    elif wider and routes.source == "fixture":
        choice, limit = wanted, len(pois)
    else:
        choice = [p for p in wanted if p.category in trip.interests or p.id in asked]
    likes = [set(t["interests"]) for t in trip.travellers or []]
    places = shortlist(choice, places_client(db), base, limit, asked, likes)

    points = {HOTEL: base, HUB_IN: (hub_in["lat"], hub_in["lng"]), HUB_OUT: (hub_out["lat"], hub_out["lng"])}
    points |= {p.id: (pois[p.id].lat, pois[p.id].lng) for p in places}
    rates = local_rates(db, trip)
    typical = datetime.combine(j.out_arr.date(), time(10))
    legs = legs_between(points, routes, rates, trip.group_size, typical)

    left = trip.budget - fixed_costs(trip, j, hotel, rooms, legs)
    if left <= 0:  # already over budget: keep the outing, but only suggest places that are free to enter
        places = [p for p in places if p.fee == 0 or p.id in keep]
    problem = Problem(
        places={p.id: p for p in places}, days=_windows(trip, j, legs, hotel is not None), legs=legs,
        lunch=(minutes(city.planning["lunch_start"]), minutes(city.planning["lunch_end"])),
        group=trip.group_size, spend_cap=left if left > 0 else None,
        must_see=frozenset(must & {p.id for p in places}), weights=Weights(**trip.preferences),
        travellers=tuple(frozenset(x) for x in likes), max_ride=trip.max_ride_min)
    return Context(trip, j, hotel, rooms, problem, pois)


def _earliest(free_from: int, needed: int, lunch: tuple[int, int]) -> tuple[int, int]:
    start = free_from if free_from + needed <= lunch[0] or free_from >= lunch[1] else lunch[1]
    return start, start + needed


def build_items(ctx: Context, schedule: Schedule, rests: Rests) -> list[PlanItem]:
    """Lay out the whole trip in order. Rides are timed to arrive just before each stop."""
    p, j, trip = ctx.problem, ctx.journey, ctx.trip
    group, items = trip.group_size, []
    hub_in, hub_out = trip.city.hubs[j.out.mode]["name"], trip.city.hubs[j.back.mode]["name"]
    last = p.days[-1].day

    def add(day: int, start: datetime, end: datetime, kind: str, label: str, **kw) -> None:
        items.append(PlanItem(day=day, start=start, end=end, type=kind, label=label,
                              **{"cost": 0, "detail": "", "is_estimate": False, "is_lunch": False} | kw))

    def ride(day: int, start: datetime, a, b, to: str) -> datetime:
        leg = p.legs[a, b]
        end = start + timedelta(minutes=leg.minutes)
        add(day, start, end, "transfer", f"Ride to {to}", cost=leg.cost, is_estimate=True,
            detail=f"{leg.vehicles}, {leg.km:g} km, about {leg.minutes} min")
        return end

    def fare(option):
        return f" ({option.fare_class})" if option.fare_class else ""

    add(1 if j.out_dep.date() == p.days[0].date else 0, j.out_dep, j.out_arr, "intercity",
        f"{trip.origin} to {trip.city.name} by {j.out.mode}", cost=j.out.price_pp * group,
        detail=f"₹{j.out.price_pp:,.0f} per person{fare(j.out)}, arrives at {hub_in}")
    if ctx.hotel:
        there = ride(1, j.out_arr, HUB_IN, HOTEL, ctx.hotel.name)
        add(1, there, there + timedelta(minutes=trip.city.planning["checkin_buffer_min"]), "hotel",
            f"Check in at {ctx.hotel.name}", cost=ctx.hotel.price_per_night * ctx.rooms * ctx.nights,
            detail=f"{ctx.rooms} room{'s' if ctx.rooms > 1 else ''}, "
                   f"{ctx.nights} night{'s' if ctx.nights > 1 else ''}")

    for w, visits in zip(p.days, schedule):
        def t(m: int, d: date = w.date) -> datetime:
            return datetime.combine(d, time()) + timedelta(minutes=m)
        rides: list[tuple[int, int]] = []
        prev, prev_end = HOTEL, w.start
        for v in visits:
            leg = p.legs[prev, v.place_id]
            slot = travel_slot(prev_end, v.start, leg.minutes, p.lunch)
            poi = ctx.pois[v.place_id]
            ride(w.day, t(slot[0]), prev, v.place_id, poi.name)
            rides.append(slot)
            fee = p.places[v.place_id].fee
            add(w.day, t(v.start), t(v.end), "poi", poi.name, poi_id=poi.id, cost=fee * group,
                detail=f"Entry ₹{fee:,.0f} per person" if fee else "Free entry")
            prev, prev_end = v.place_id, v.end
        if visits:
            slot = _earliest(prev_end, p.legs[prev, HOTEL].minutes, p.lunch)
            ride(w.day, t(slot[0]), prev, HOTEL, ctx.base_name)
            rides.append(slot)
        if w.start <= p.lunch[0] and w.end >= p.lunch[1]:
            add(w.day, t(p.lunch[0]), t(p.lunch[1]), "rest", "Lunch break", is_lunch=True)
        for start, end in rests.get(w.day, []):
            pieces = _free_pieces(max(start, w.start), min(end, w.end), rides)
            if pieces:
                a, b = max(pieces, key=lambda x: x[1] - x[0])
                add(w.day, t(a), t(b), "rest", "Rest time")

    if ctx.hotel:
        leave = j.back_dep - timedelta(minutes=trip.city.hubs[j.back.mode]["departure_buffer_min"]
                                       + p.legs[HOTEL, HUB_OUT].minutes)
        ride(last, leave, HOTEL, HUB_OUT, hub_out)
    add(last, j.back_dep, j.back_arr, "intercity", f"{trip.city.name} to {trip.origin} by {j.back.mode}",
        cost=j.back.price_pp * group, detail=f"₹{j.back.price_pp:,.0f} per person{fare(j.back)}, leaves from {hub_out}")
    return items


def _free_pieces(start: int, end: int, busy: list[tuple[int, int]]) -> list[tuple[int, int]]:
    pieces, at = [], start
    for a, b in sorted(busy):
        if b <= at or a >= end:
            continue
        if a > at:
            pieces.append((at, a))
        at = max(at, b)
    return [x for x in [*pieces, (at, end)] if x[1] > x[0]]


def store(plan: Plan, ctx: Context, schedule: Schedule, rests: Rests) -> None:
    plan.items = build_items(ctx, schedule, rests)
    plan.total_cost = round(sum(i.cost for i in plan.items), 2)
    plan.within_budget = plan.total_cost <= ctx.trip.budget


def choose_hotel(trip: Trip, j: Journey, hotels: list[Hotel], pois: list[POI]) -> tuple[Hotel, int]:
    hub = trip.city.hubs[j.out.mode]
    affordable = (trip.budget - j.fare(trip.group_size)) * (1 - LOCAL_RESERVE)
    return pick_hotel(hotels, trip.hotel_tier, trip.group_size, j.nights, affordable, (hub["lat"], hub["lng"]), pois)


def generate(db: Session, trip: Trip, scheduler: Scheduler | None = None) -> None:
    """One plan per transport mode sold from the origin. Replaces any earlier plans for the trip."""
    scheduler = scheduler or DEFAULT_SCHEDULER()
    options, hotels = transport_for(db, trip), _load(db, Hotel, trip)
    pois = matching(allowed(_load(db, POI, trip), trip), trip.interests)
    trip.plans.clear()
    db.flush()
    unavailable = []
    modes = {o.mode for o in options}
    for mode in [m for m in MODE_ORDER if m in modes] + sorted(modes - set(MODE_ORDER)):
        j = best_journey(trip, options, mode)
        if j is None:
            unavailable.append({"mode": mode, "reason": "No sample service fits your dates and group size."})
            continue
        hotel, rooms = None, 0
        if j.nights:
            hotel, rooms = choose_hotel(trip, j, hotels, pois)
        ctx = build_context(db, trip, j, hotel, rooms)
        result = scheduler.schedule(ctx.problem, seed=trip.id * 31 + len(mode))
        problems = violations(ctx.problem, result.schedule)
        if problems:  # the scheduler promises this never happens; refuse to store it if it does
            raise RuntimeError(f"Scheduler returned an invalid itinerary: {problems}")
        plan = Plan(trip=trip, transport_mode=mode, fitness=round(result.fitness, 4), hotel=hotel, rooms=rooms,
                    nights=ctx.nights, outbound=j.out, inbound=j.back)
        store(plan, ctx, result.schedule, {})
        db.add(plan)
        db.flush()
        require_sound(db, plan)
    trip.unavailable_modes = unavailable
    db.commit()


# Reading a stored plan back -------------------------------------------------------------------------

def schedule_of(plan: Plan) -> tuple[Schedule, Rests]:
    first = plan_journey(plan).out_arr.date()
    days = (plan.trip.return_date - first).days + 1
    schedule: Schedule = [[] for _ in range(days)]
    rests: Rests = {}

    def m(item: PlanItem, when: datetime) -> int:
        midnight = datetime.combine(first + timedelta(days=item.day - 1), time())
        return int((when - midnight).total_seconds() // 60)
    for i in plan.items:
        if i.type == "poi":
            schedule[i.day - 1].append(Visit(m(i, i.start), m(i, i.end), i.poi_id))
        elif i.type == "rest" and not i.is_lunch:
            rests.setdefault(i.day, []).append((m(i, i.start), m(i, i.end)))
    return [sorted(v) for v in schedule], rests


def plan_journey(plan: Plan, out: TransportOption | None = None, back: TransportOption | None = None) -> Journey:
    return journey(plan.trip, out or plan.outbound, back or plan.inbound)


def context_of(db: Session, plan: Plan, j: Journey | None = None, wider: bool = False) -> Context:
    used = {i.poi_id for i in plan.items if i.type == "poi"}
    return build_context(db, plan.trip, j or plan_journey(plan), plan.hotel, plan.rooms, keep=used, wider=wider)


def check_plan(db: Session, plan: Plan) -> list[str]:
    """Re-run every validity rule on a stored plan. The budget is reported by within_budget instead."""
    ctx = context_of(db, plan)
    ctx.problem.spend_cap = None
    return violations(ctx.problem, schedule_of(plan)[0])
