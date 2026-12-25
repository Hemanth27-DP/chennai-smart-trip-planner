from fastapi import APIRouter, HTTPException

from ..auth import CurrentUser, Db
from ..schemas import BookingOut, BookingStepOut, ErrorOut, ReminderOut, StepPatch

router = APIRouter(prefix="/api", tags=["booking"], responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}})


@router.post("/plans/{plan_id}/confirm", response_model=BookingOut)
def confirm(plan_id: int, db: Db, user: CurrentUser):
    raise HTTPException(501)


@router.get("/trips/{trip_id}/booking", response_model=BookingOut)
def booking(trip_id: int, db: Db, user: CurrentUser):
    raise HTTPException(501)


@router.patch("/booking-steps/{step_id}", response_model=BookingStepOut)
def tick(step_id: int, data: StepPatch, db: Db, user: CurrentUser):
    raise HTTPException(501)


@router.get("/reminders", response_model=list[ReminderOut])
def reminders(db: Db, user: CurrentUser):
    raise HTTPException(501)


@router.post("/reminders/{reminder_id}/dismiss", status_code=204)
def dismiss(reminder_id: int, db: Db, user: CurrentUser):
    raise HTTPException(501)
