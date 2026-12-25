from fastapi import APIRouter, HTTPException

from ..auth import CurrentUser, Db
from ..models import Reminder
from ..schemas import BookingOut, BookingStepOut, ErrorOut, ReminderOut, StepPatch, TripOut
from ..services import booking as service
from ..services.reminders import due_reminders
from ..services.trips import owned_plan, owned_trip, trip_out

router = APIRouter(prefix="/api", tags=["booking"], responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}})


@router.post("/plans/{plan_id}/confirm", response_model=BookingOut)
def confirm(plan_id: int, db: Db, user: CurrentUser):
    return service.confirm(db, owned_plan(db, user, plan_id))


@router.post("/trips/{trip_id}/reopen", response_model=TripOut,
             description="Go back to changing the plan. Removes the booking checklist and its ticks.")
def reopen(trip_id: int, db: Db, user: CurrentUser):
    return trip_out(service.reopen(db, owned_trip(db, user, trip_id)))


@router.get("/trips/{trip_id}/booking", response_model=BookingOut)
def booking(trip_id: int, db: Db, user: CurrentUser):
    return service.booking(db, owned_trip(db, user, trip_id))


@router.patch("/booking-steps/{step_id}", response_model=BookingStepOut)
def tick(step_id: int, data: StepPatch, db: Db, user: CurrentUser):
    return service.tick(db, user.id, step_id, data.done)


@router.get("/reminders", response_model=list[ReminderOut])
def reminders(db: Db, user: CurrentUser):
    return due_reminders(db, user.id)


@router.post("/reminders/{reminder_id}/dismiss", status_code=204)
def dismiss(reminder_id: int, db: Db, user: CurrentUser):
    row = db.get(Reminder, reminder_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "Reminder not found.")
    row.dismissed = True
    db.commit()
