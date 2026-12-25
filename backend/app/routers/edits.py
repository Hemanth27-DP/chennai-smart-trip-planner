from fastapi import APIRouter, HTTPException, Query

from ..auth import CurrentUser, Db
from ..schemas import AlternativesOut, Direction, ErrorOut, PlanOut, SwapIn, TransportChoice, TransportSwapIn

router = APIRouter(prefix="/api/plans", tags=["edits"],
                   responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}})


@router.get("/{plan_id}/items/{item_id}/alternatives", response_model=AlternativesOut)
def alternatives(plan_id: int, item_id: int, db: Db, user: CurrentUser):
    raise HTTPException(501)


@router.post("/{plan_id}/items/{item_id}/swap", response_model=PlanOut)
def swap_place(plan_id: int, item_id: int, data: SwapIn, db: Db, user: CurrentUser):
    raise HTTPException(501)


@router.post("/{plan_id}/items/{item_id}/rest", response_model=PlanOut)
def make_rest(plan_id: int, item_id: int, db: Db, user: CurrentUser):
    raise HTTPException(501)


@router.get("/{plan_id}/transport", response_model=list[TransportChoice])
def transport_choices(plan_id: int, db: Db, user: CurrentUser, direction: Direction = Query()):
    raise HTTPException(501)


@router.post("/{plan_id}/transport", response_model=PlanOut)
def swap_transport(plan_id: int, data: TransportSwapIn, db: Db, user: CurrentUser):
    raise HTTPException(501)
