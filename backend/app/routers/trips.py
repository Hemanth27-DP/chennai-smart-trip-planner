from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from ..auth import CurrentUser, Db
from ..models import Trip
from ..schemas import ErrorOut, PlanOut, TripDetail, TripIn, TripOut
from ..services import planner
from ..services.trips import (
    apply_inputs,
    feasibility,
    owned_plan,
    owned_trip,
    plan_out,
    refresh_status,
    trip_detail,
    trip_out,
)

router = APIRouter(prefix="/api", tags=["trips"], responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}})


@router.post("/trips", response_model=TripDetail, status_code=201)
def create_trip(data: TripIn, db: Db, user: CurrentUser):
    trip = Trip(user_id=user.id)
    with db.no_autoflush:
        apply_inputs(db, trip, data)
    db.add(trip)
    db.commit()
    return trip_detail(db, trip)


@router.get("/trips", response_model=list[TripOut])
def list_trips(db: Db, user: CurrentUser):
    trips = db.scalars(select(Trip).filter_by(user_id=user.id).order_by(Trip.id.desc())).all()
    return [trip_out(refresh_status(db, t)) for t in trips]


@router.get("/trips/{trip_id}", response_model=TripDetail)
def get_trip(trip_id: int, db: Db, user: CurrentUser):
    return trip_detail(db, owned_trip(db, user, trip_id))


def _draft(db, user, trip_id: int) -> Trip:
    trip = owned_trip(db, user, trip_id)
    if trip.status != "draft":
        raise HTTPException(409, "You have already chosen a plan for this trip. Press Change this plan first.")
    return trip


@router.put("/trips/{trip_id}", response_model=TripDetail, description="Changing a trip removes its plans.")
def update_trip(trip_id: int, data: TripIn, db: Db, user: CurrentUser):
    trip = _draft(db, user, trip_id)
    with db.no_autoflush:
        apply_inputs(db, trip, data)
    trip.plans.clear()
    trip.unavailable_modes = []
    db.commit()
    return trip_detail(db, trip)


@router.post("/trips/{trip_id}/plans", response_model=TripDetail,
             description="Run the scheduler. Refused with 409 when the budget is below the minimum.")
def generate_plans(trip_id: int, db: Db, user: CurrentUser):
    trip = _draft(db, user, trip_id)
    f = feasibility(db, trip)
    if not f.possible:
        raise HTTPException(409, "No sample service fits these dates and group size.")
    if not f.feasible:
        raise HTTPException(409, f"The lowest possible cost for this trip is ₹{f.minimum:,.0f}.")
    planner.generate(db, trip)
    return trip_detail(db, trip)


@router.get("/plans/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: int, db: Db, user: CurrentUser):
    return plan_out(db, owned_plan(db, user, plan_id))
