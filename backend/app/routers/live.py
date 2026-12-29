from datetime import datetime

from fastapi import APIRouter

from ..auth import CurrentUser, Db
from ..schemas import ErrorOut, ReplanIn, ReplanOut, TodayOut
from ..services import live
from ..services.trips import owned_plan

router = APIRouter(prefix="/api/plans", tags=["during the trip"],
                   responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}})


@router.get("/{plan_id}/today", response_model=TodayOut,
            description="What is on now and next. Before the trip, `at` shows any moment of it as practice.")
def today(plan_id: int, db: Db, user: CurrentUser, at: datetime | None = None):
    return live.today(owned_plan(db, user, plan_id), at)


@router.post("/{plan_id}/replan", response_model=ReplanOut,
             description="Work out the rest of the day again after a delay or a skipped stop. Saved only when asked.")
def replan(plan_id: int, data: ReplanIn, db: Db, user: CurrentUser):
    return live.replan(db, owned_plan(db, user, plan_id), data)
