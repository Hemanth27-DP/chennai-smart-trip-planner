from fastapi import APIRouter, Query

from ..auth import CurrentUser, Db
from ..schemas import (
    AddChoice,
    AlternativesOut,
    Direction,
    ErrorOut,
    HotelChoice,
    HotelSwapIn,
    ModeChoice,
    ModeSwapIn,
    PlanOut,
    SwapIn,
    TransportChoice,
    TransportSwapIn,
)
from ..services import edits
from ..services.trips import owned_plan, plan_out

router = APIRouter(prefix="/api/plans", tags=["edits"],
                   responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}})


@router.get("/{plan_id}/items/{item_id}/alternatives", response_model=AlternativesOut)
def alternatives(plan_id: int, item_id: int, db: Db, user: CurrentUser):
    plan = owned_plan(db, user, plan_id, draft=True)
    return edits.alternatives(db, plan, edits.find_item(plan, item_id))


@router.post("/{plan_id}/items/{item_id}/swap", response_model=PlanOut)
def swap_place(plan_id: int, item_id: int, data: SwapIn, db: Db, user: CurrentUser):
    plan = owned_plan(db, user, plan_id, draft=True)
    edits.swap_place(db, plan, edits.find_item(plan, item_id), data.poi_id)
    return plan_out(db, plan)


@router.post("/{plan_id}/items/{item_id}/rest", response_model=PlanOut)
def make_rest(plan_id: int, item_id: int, db: Db, user: CurrentUser):
    plan = owned_plan(db, user, plan_id, draft=True)
    edits.make_rest(db, plan, edits.find_item(plan, item_id))
    return plan_out(db, plan)


@router.get("/{plan_id}/places", response_model=list[AddChoice])
def add_choices(plan_id: int, db: Db, user: CurrentUser):
    return edits.add_choices(db, owned_plan(db, user, plan_id, draft=True))


@router.post("/{plan_id}/places", response_model=PlanOut)
def add_place(plan_id: int, data: SwapIn, db: Db, user: CurrentUser):
    plan = owned_plan(db, user, plan_id, draft=True)
    edits.add_place(db, plan, data.poi_id)
    return plan_out(db, plan)


@router.get("/{plan_id}/transport", response_model=list[TransportChoice])
def transport_choices(plan_id: int, db: Db, user: CurrentUser, direction: Direction = Query()):
    return edits.transport_choices(db, owned_plan(db, user, plan_id, draft=True), direction)


@router.post("/{plan_id}/transport", response_model=PlanOut)
def swap_transport(plan_id: int, data: TransportSwapIn, db: Db, user: CurrentUser):
    plan = owned_plan(db, user, plan_id, draft=True)
    edits.swap_transport(db, plan, data.direction, data.option_id)
    return plan_out(db, plan)


@router.get("/{plan_id}/modes", response_model=list[ModeChoice])
def mode_choices(plan_id: int, db: Db, user: CurrentUser):
    return edits.mode_choices(db, owned_plan(db, user, plan_id, draft=True))


@router.post("/{plan_id}/mode", response_model=PlanOut)
def change_mode(plan_id: int, data: ModeSwapIn, db: Db, user: CurrentUser):
    plan = owned_plan(db, user, plan_id, draft=True)
    edits.change_mode(db, plan, data.mode)
    return plan_out(db, plan)


@router.get("/{plan_id}/hotels", response_model=list[HotelChoice])
def hotel_choices(plan_id: int, db: Db, user: CurrentUser):
    return edits.hotel_choices(db, owned_plan(db, user, plan_id, draft=True))


@router.post("/{plan_id}/hotel", response_model=PlanOut)
def change_hotel(plan_id: int, data: HotelSwapIn, db: Db, user: CurrentUser):
    plan = owned_plan(db, user, plan_id, draft=True)
    edits.change_hotel(db, plan, data.hotel_id)
    return plan_out(db, plan)
