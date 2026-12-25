"""Date-based reminders. Shown in the app; scripts/send_reminders.py can also email them when switched on."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..models import Plan, Reminder, Trip
from .planner import plan_journey


def create_reminders(db: Session, plan: Plan) -> None:
    trip, j = plan.trip, plan_journey(plan)
    leave, arrive = j.out_dep.date(), j.out_arr.date()

    def add(kind: str, on, message: str) -> None:
        db.add(Reminder(user_id=trip.user_id, trip_id=trip.id, kind=kind, due_on=on, expires_on=on, message=message))
    add("trip_tomorrow", leave - timedelta(days=1), f"Your trip to {trip.city.name} starts tomorrow.")
    if plan.hotel:
        add("check_in_today", arrive, f"You check in to your hotel in {plan.hotel.area}, {trip.city.name} today.")


def due_reminders(db: Session, user_id: int | None = None) -> list[Reminder]:
    """Everything due today in each trip's own city, for one user or for all."""
    q = select(Reminder, Trip).join(Trip, Trip.id == Reminder.trip_id).where(Reminder.dismissed.is_(False))
    if user_id is not None:
        q = q.where(Reminder.user_id == user_id)
    rows = db.execute(q.order_by(Reminder.due_on, Reminder.id)).all()
    return [r for r, trip in rows if r.due_on <= clock.today_in(trip.city.timezone) <= r.expires_on]
