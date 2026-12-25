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
    TripDetail,
    TripIn,
    TripOut,
)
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
        raise HTTPException(409, "This trip is confirmed, so its plan can no longer be changed.")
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
        return ["You leave in under 7 days. Seats and rooms may be scarce or cost more."]
    return []


def apply_inputs(db: Session, trip: Trip, data: TripIn) -> Trip:
    city = db.scalar(select(City).filter_by(slug=data.city))
    if city is None:
        raise HTTPException(422, "We don't cover that destination yet.")
    if data.origin not in [o["name"] for o in city.origins]:
        raise HTTPException(422, "We don't have transport from that city yet.")
    known = {i["slug"] for i in city.interests}
    if not set(data.interests) <= known:
        raise HTTPException(422, "Choose interests from the list.")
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
                        price_pp=o.price_pp, name=o.name, source=o.source)


def cost_groups(plan: Plan) -> list[CostGroup]:
    def group(key, label, kinds, **flags) -> CostGroup:
        lines = [CostLine(label=i.label, amount=i.cost) for i in plan.items if i.type == kinds and
                 (i.cost or key != "entry")]
        return CostGroup(key=key, label=label, amount=sum(x.amount for x in lines), lines=lines, **flags)
    return [group("intercity", "Travel to and from the city", "intercity", is_estimate=False, is_sample=True),
            group("hotel", "Hotel", "hotel", is_estimate=False, is_sample=True),
            group("entry", "Entry fees", "poi", is_estimate=False, is_sample=True),
            group("local", "Local rides", "transfer", is_estimate=True, is_sample=False)]


def _summary(plan: Plan) -> dict:
    j = plan_journey(plan)
    return dict(id=plan.id, trip_id=plan.trip_id, transport_mode=plan.transport_mode, total_cost=plan.total_cost,
                within_budget=plan.within_budget, edited=plan.edited, remaining=plan.trip.budget - plan.total_cost,
                nights=plan.nights, rooms=plan.rooms,
                hotel=HotelOut.model_validate(plan.hotel) if plan.hotel else None,
                outbound=transport_out(j.out, j.out_dep, j.out_arr), inbound=transport_out(j.back, j.back_dep, j.back_arr),
                places=[PlaceOut.model_validate(i.poi) for i in plan.items if i.type == "poi"],
                costs=cost_groups(plan))


def plan_summary(plan: Plan) -> PlanSummary:
    return PlanSummary(**_summary(plan))


def plan_out(db: Session, plan: Plan) -> PlanOut:
    db.expire(plan, ["items"])  # reload in time order after an edit
    return PlanOut(**_summary(plan), budget=plan.trip.budget, trip_status=plan.trip.status,
                   items=[ItemOut.model_validate(i) for i in plan.items])


def _trip_fields(trip: Trip) -> dict:
    names = [f for f in TripOut.model_fields if f not in ("city", "city_name")]
    return {n: getattr(trip, n) for n in names} | {"city": trip.city.slug, "city_name": trip.city.name}


def trip_out(trip: Trip) -> TripOut:
    return TripOut(**_trip_fields(trip))


def trip_detail(db: Session, trip: Trip) -> TripDetail:
    for p in trip.plans:
        db.expire(p, ["items"])
    return TripDetail(**_trip_fields(trip), feasibility=feasibility(db, trip),
                      plans=[plan_summary(p) for p in trip.plans], unavailable_modes=trip.unavailable_modes or [])
