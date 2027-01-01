"""Trip rules and the shapes returned by the API."""
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..models import POI, City, Hotel, Plan, TransportOption, Trip, User
from ..schemas import (
    CostGroup,
    CostLine,
    FeasibilityOut,
    HotelOut,
    ItemOut,
    PlaceOut,
    PlanOut,
    PlanSummary,
    TransportOut,
    TravellerShare,
    TripDetail,
    TripIn,
    TripOut,
)
from .checks import check
from .journeys import at, cheapest_trip
from .planner import local_rates, plan_journey, transport_for

MAX_TRIP_DAYS = 7
MAX_DAYS_AHEAD = 365
SHORT_NOTICE_DAYS = 7


def owned_trip(db: Session, user: User, trip_id: int) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None or trip.user_id != user.id:
        raise HTTPException(404, "Trip not found.")
    return refresh_status(db, trip)


def owned_plan(db: Session, user: User, plan_id: int, draft: bool = False) -> Plan:
    plan = db.get(Plan, plan_id)
    if plan is None or plan.trip.user_id != user.id:
        raise HTTPException(404, "Plan not found.")
    refresh_status(db, plan.trip)
    if draft and plan.trip.status != "draft":
        raise HTTPException(409, "You have already chosen a plan for this trip. Press Change this plan first.")
    return plan


def refresh_status(db: Session, trip: Trip) -> Trip:
    """A confirmed trip becomes completed once the group is home."""
    if trip.status == "confirmed":
        plan = db.get(Plan, trip.confirmed_plan_id)
        if plan and plan_journey(plan).back_arr < clock.now_in(trip.city.timezone):
            trip.status = "completed"
            db.commit()
    return trip


def date_problem(data, now: datetime) -> str | None:
    if data.return_date < data.depart_date:
        return "Return date must be on or after the departure date."
    if at(data.depart_date, data.depart_time) <= now:
        return "Departure must be in the future."
    if (data.depart_date - now.date()).days > MAX_DAYS_AHEAD:
        return "Departure must be within the next year."
    if (data.return_date - data.depart_date).days + 1 > MAX_TRIP_DAYS:
        return f"Trips can be up to {MAX_TRIP_DAYS} days long."
    return None


def date_warnings(trip, now: datetime) -> list[str]:
    if 0 <= (trip.depart_date - now.date()).days < SHORT_NOTICE_DAYS:
        return ["Your trip starts in under a week. Train seats and hotel rooms may be limited."]
    return []


def apply_inputs(db: Session, trip: Trip, data: TripIn) -> Trip:
    city = db.scalar(select(City).filter_by(slug=data.city))
    if city is None:
        raise HTTPException(422, "We don't cover that destination yet.")
    if data.origin not in [o["name"] for o in city.origins]:
        raise HTTPException(422, "We don't have transport from that city yet.")
    known = {i["slug"] for i in city.interests}
    asked = {*data.interests, *data.avoid_categories, *(c for t in data.travellers for c in [*t.interests, *t.avoid])}
    if not asked <= known:
        raise HTTPException(422, "Choose interests from the list.")
    if data.avoid_poi_ids:
        ours = set(db.scalars(select(POI.id).where(POI.id.in_(data.avoid_poi_ids), POI.city_id == city.id)))
        if ours != set(data.avoid_poi_ids):
            raise HTTPException(422, "Choose places to avoid from this destination.")
    now = clock.now_in(city.timezone)
    problem = date_problem(data, now)
    if problem:
        raise HTTPException(422, problem)
    if data.must_see_poi_ids:
        ok = set(db.scalars(select(POI.id).where(POI.id.in_(data.must_see_poi_ids), POI.city_id == city.id,
                                                 POI.category.in_(data.interests))))
        if ok != set(data.must_see_poi_ids):
            raise HTTPException(422, "Must-see places have to match your interests.")
    trip.city = city
    for k, v in data.model_dump(exclude={"city"}).items():
        setattr(trip, k, v)
    return trip


def feasibility(db: Session, trip: Trip) -> FeasibilityOut:
    best = cheapest_trip(trip, transport_for(db, trip), list(db.scalars(select(Hotel).filter_by(city_id=trip.city_id))),
                         local_rates(db, trip))
    warnings = date_warnings(trip, clock.now_in(trip.city.timezone))
    if best is None:
        return FeasibilityOut(feasible=False, possible=False, minimum=None, shortfall=0, mode=None, intercity=0,
                              hotel=0, local=0, nights=0, warnings=warnings)
    return FeasibilityOut(feasible=trip.budget >= best["minimum"], possible=True,
                          shortfall=max(0, best["minimum"] - trip.budget), warnings=warnings, **best)


def transport_out(o: TransportOption, departs, arrives) -> TransportOut:
    return TransportOut(id=o.id, mode=o.mode, direction=o.direction, departs=departs, arrives=arrives,
                        price_pp=o.price_pp, name=o.name, fare_class=o.fare_class, source=o.source)


def cost_groups(plan: Plan) -> list[CostGroup]:
    """What the trip costs, in the order the money is spent. Every rupee of the total is in exactly one group."""
    items = sorted(plan.items, key=lambda i: (i.start, i.end))
    travel, rides = [i for i in items if i.type == "intercity"], [i for i in items if i.type == "transfer"]
    out, back = travel[0], travel[-1]
    # With a hotel, the first ride comes from the station and the last one goes back to it.
    first, last, local = ([rides[0]], [rides[-1]], rides[1:-1]) if plan.hotel else ([], [], rides)

    def stop(mode: str) -> str:
        return "Airport" if mode == "flight" else "Bus stand" if mode == "bus" else "Station"

    def group(key, label, rows, estimate=False) -> CostGroup:
        return CostGroup(key=key, label=label, amount=sum(i.cost for i in rows), is_estimate=estimate,
                         is_sample=not estimate, lines=[CostLine(label=i.label, amount=i.cost) for i in rows if i.cost])
    groups = [group("out", "Journey out", [out])]
    if plan.hotel:
        nights = f"{plan.nights} night{'s' if plan.nights > 1 else ''}"
        groups += [group("to_hotel", f"{stop(plan.outbound.mode)} to hotel", first, True),
                   group("hotel", f"Hotel · {nights}", [i for i in items if i.type == "hotel"])]
    groups += [group("entry", "Entry fees", [i for i in items if i.type == "poi"]),
               group("local", "Local travel", local, True)]
    if plan.hotel:
        groups.append(group("to_station", f"Hotel to {stop(plan.inbound.mode).lower()}", last, True))
    return [*groups, group("back", "Journey back", [back])]


def _summary(plan: Plan) -> dict:
    j = plan_journey(plan)
    return dict(id=plan.id, trip_id=plan.trip_id, transport_mode=plan.transport_mode, total_cost=plan.total_cost,
                within_budget=plan.within_budget, edited=plan.edited, remaining=plan.trip.budget - plan.total_cost,
                nights=plan.nights, rooms=plan.rooms,
                hotel=HotelOut.model_validate(plan.hotel) if plan.hotel else None,
                outbound=transport_out(j.out, j.out_dep, j.out_arr), inbound=transport_out(j.back, j.back_dep, j.back_arr),
                places=[PlaceOut.model_validate(i.poi) for i in plan.items if i.type == "poi"],
                costs=cost_groups(plan), travellers=_shares(plan))


def _shares(plan: Plan) -> list[TravellerShare]:
    kinds = [i.poi.category for i in plan.items if i.type == "poi"]
    return [TravellerShare(name=t["name"], interests=t["interests"], stops=len(kinds),
                           liked=sum(k in t["interests"] for k in kinds)) for t in plan.trip.travellers]


def plan_summary(plan: Plan) -> PlanSummary:
    return PlanSummary(**_summary(plan))


def plan_out(db: Session, plan: Plan) -> PlanOut:
    db.expire(plan, ["items"])  # reload in time order after an edit
    return PlanOut(**_summary(plan), budget=plan.trip.budget, group_size=plan.trip.group_size,
                   trip_status=plan.trip.status, changes=plan.changes, checks=check(db, plan),
                   items=[ItemOut.model_validate(i) for i in plan.items])


def _booked(trip: Trip) -> bool:
    plan = next((p for p in trip.plans if p.id == trip.confirmed_plan_id), None)
    return bool(plan and plan.steps) and all(s.done for s in plan.steps)


def _trip_fields(trip: Trip) -> dict:
    names = [f for f in TripOut.model_fields if f not in ("city", "city_name", "booked")]
    return {n: getattr(trip, n) for n in names} | {"city": trip.city.slug, "city_name": trip.city.name,
                                                  "booked": _booked(trip)}


def trip_out(trip: Trip) -> TripOut:
    return TripOut(**_trip_fields(trip))


def trip_detail(db: Session, trip: Trip) -> TripDetail:
    for p in trip.plans:
        db.expire(p, ["items"])
    return TripDetail(**_trip_fields(trip), feasibility=feasibility(db, trip),
                      plans=[plan_summary(p) for p in trip.plans], unavailable_modes=trip.unavailable_modes or [])
