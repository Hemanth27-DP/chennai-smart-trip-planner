"""An independent check of a finished plan. It starts from the stops and times the traveller sees and works every rule
out again. It shares no code with the genetic algorithm or its rules (app/scheduler), so a mistake there shows up here."""
from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..clients.factory import places_client, routes_client
from ..models import LocalRate, Plan, PlanItem
from ..schemas import PlanCheck
from .budget import Rate
from .travel import legs_between

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
BASE, ARRIVAL, DEPARTURE = "base", "arrival", "departure"


def _moment(day: datetime, hhmm: str) -> datetime:
    hours, minutes = hhmm.split(":")
    return datetime.combine(day.date(), time()) + timedelta(hours=int(hours), minutes=int(minutes))


def _closed(db: Session, visits: list[PlanItem]) -> list[str]:
    client, out = places_client(db), []
    for v in visits:
        hours = client.facts(v.poi).opening_hours or v.poi.opening_hours
        spans = [(_moment(v.start, a), _moment(v.start, b)) for a, b in hours.get(WEEKDAYS[v.start.weekday()], [])]
        if not any(a <= v.start and v.end <= b for a, b in spans):
            out.append(f"{v.label} is not open for the whole visit.")
    return out


def _wrong_length(visits: list[PlanItem]) -> list[str]:
    out = []
    for v in visits:
        length = int((v.end - v.start).total_seconds() // 60)
        if not v.poi.visit_min <= length <= v.poi.visit_max:
            out.append(f"{v.label} has {length} minutes, outside its usual {v.poi.visit_min} to {v.poi.visit_max}.")
    return out


def _too_tight(db: Session, plan: Plan, visits: list[PlanItem], leave: datetime, back: datetime) -> list[str]:
    """Every gap between two stops has to be at least as long as the ride between them."""
    city, hotel = plan.trip.city, plan.hotel
    hub_in, hub_out = city.hubs[plan.outbound.mode], city.hubs[plan.inbound.mode]
    points = {ARRIVAL: (hub_in["lat"], hub_in["lng"]), DEPARTURE: (hub_out["lat"], hub_out["lng"])}
    points[BASE] = (hotel.lat, hotel.lng) if hotel else points[ARRIVAL]
    points |= {v.poi_id: (v.poi.lat, v.poi.lng) for v in visits}
    rates = [Rate(r.mode, r.rate_per_km, r.min_fare, r.max_pax, r.max_km)
             for r in db.scalars(select(LocalRate).filter_by(city_id=city.id).order_by(LocalRate.id))]
    typical = datetime.combine(leave.date(), time(10))
    legs = legs_between(points, routes_client(db, city), rates, plan.trip.group_size, typical)
    ready = leave
    if hotel:
        ready += timedelta(minutes=legs[ARRIVAL, BASE].minutes)
    due = back - timedelta(minutes=hub_out["departure_buffer_min"] + (legs[BASE, DEPARTURE].minutes if hotel else 0))
    out = []

    def gap(a, b, start: datetime, end: datetime, name: str) -> None:
        if a == b:
            return
        leg = legs.get((a, b))
        if leg is None or end - start < timedelta(minutes=leg.minutes):
            out.append(f"There isn't enough time to reach {name}.")
    for day in sorted({v.day for v in visits}):
        today = [v for v in visits if v.day == day]
        gap(BASE, today[0].poi_id, ready if today[0].start.date() == ready.date() else _moment(today[0].start, "00:00"),
            today[0].start, today[0].label)
        for a, b in zip(today, today[1:]):
            gap(a.poi_id, b.poi_id, a.end, b.start, b.label)
        if today[-1].end.date() == due.date():
            gap(today[-1].poi_id, BASE, today[-1].end, due, "the hotel before you leave" if hotel else "your departure")
    return out


def _out_of_order(plan: Plan, visits: list[PlanItem], arrive: datetime, depart: datetime) -> list[str]:
    out, seen, day = [], set(), plan.trip.city.planning
    for v in visits:
        if v.poi_id in seen:
            out.append(f"{v.label} is in the plan twice.")
        seen.add(v.poi_id)
        opens, closes = _moment(v.start, day["day_start"]), _moment(v.start, day["day_end"])
        if v.start < max(arrive, opens) or v.end > min(depart, closes):
            out.append(f"{v.label} is outside the hours of the day.")
    stops = sorted((i for i in plan.items if i.type in ("poi", "rest", "transfer")), key=lambda i: (i.start, i.end))
    out += [f"{b.label} starts before {a.label} ends." for a, b in zip(stops, stops[1:]) if b.start < a.end]
    return out


def _unwanted(plan: Plan, visits: list[PlanItem], items: list[PlanItem]) -> list[str] | None:
    """What the group asked to avoid, or None when they asked for nothing."""
    trip = plan.trip
    kinds = {*trip.avoid_categories, *(c for t in trip.travellers for c in t["avoid"])}
    if not kinds and not trip.avoid_poi_ids and not trip.max_ride_min:
        return None
    out = [f"{v.label} is something you asked to avoid." for v in visits
           if v.poi.category in kinds or v.poi_id in trip.avoid_poi_ids]
    rides = [i for i in items if i.type == "transfer"]
    if plan.hotel:
        rides = rides[1:-1]  # the rides from and to the station or airport can't be avoided
    for r in rides if trip.max_ride_min else []:
        took = int((r.end - r.start).total_seconds() // 60)
        if took > trip.max_ride_min:
            out.append(f"{r.label} takes {took} minutes, over your limit of {trip.max_ride_min}.")
    return out


def check(db: Session, plan: Plan) -> list[PlanCheck]:
    items = sorted(plan.items, key=lambda i: (i.start, i.end))
    visits, travel = [i for i in items if i.type == "poi"], [i for i in items if i.type == "intercity"]
    arrive, depart = travel[0].end, travel[-1].start
    total = sum(i.cost for i in items)
    over = [f"The total is ₹{total - plan.trip.budget:,.0f} over your budget."] if total > plan.trip.budget else []
    if abs(total - plan.total_cost) > 0.5:
        over.append("The lines don't add up to the total.")
    found = {"open": _closed(db, visits), "length": _wrong_length(visits),
             "travel": _too_tight(db, plan, visits, arrive, depart),
             "order": _out_of_order(plan, visits, arrive, depart), "avoid": _unwanted(plan, visits, items), "budget": over}
    return [PlanCheck(key=k, ok=not p, problems=p) for k, p in found.items() if p is not None]


def require_sound(db: Session, plan: Plan) -> None:
    """Refuse to save a plan that breaks a rule. Going over the budget is allowed, because the plan says so.
    So is a ride over the group's limit, which can only come from the traveller taking out a stop."""
    bad = [p for c in check(db, plan) if c.key not in ("budget", "avoid") for p in c.problems]
    if bad:
        raise RuntimeError(f"The plan failed its check: {bad}")
