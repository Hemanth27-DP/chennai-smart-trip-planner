"""Confirming a plan and the self-reported checklist. We only build links: nothing is booked, paid for or verified."""
import json
import string
from datetime import datetime, timedelta
from functools import lru_cache
from urllib.parse import quote

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import BACKEND
from ..models import BookingStep, Plan, Reminder, Trip
from ..schemas import BookingOut, BookingStepOut
from .planner import plan_journey
from .reminders import create_reminders
from .trips import plan_summary, trip_out

VENDORS = BACKEND / "config" / "vendors.json"


class DeepLinkBuilder:
    def __init__(self, vendors: dict):
        self.vendors = vendors

    def build(self, kind: str, values: dict) -> tuple[str, str, bool]:
        """Return (vendor name, url, prefilled)."""
        v = self.vendors.get(kind) or self.vendors["default"]
        template = v.get("template")
        if template:
            needed = [f for _, f, _, _ in string.Formatter().parse(template) if f]
            if all(values.get(f) not in (None, "") for f in needed):
                return v["name"], template.format(**{f: quote(str(values[f]), safe="") for f in needed}), True
        return v["name"], v["fallback"], False


@lru_cache
def link_builder() -> DeepLinkBuilder:
    return DeepLinkBuilder(json.loads(VENDORS.read_text(encoding="utf-8")))


def _day(d) -> str:
    return f"{d:%a} {d.day} {d:%b %Y}"


def _clock(t: datetime) -> str:
    return f"{t.hour % 12 or 12}:{t:%M} {'am' if t.hour < 12 else 'pm'}"


def build_steps(plan: Plan) -> list[BookingStep]:
    trip, j, links = plan.trip, plan_journey(plan), link_builder()
    city = trip.city
    origin_codes = next((o["codes"] for o in city.origins if o["name"] == trip.origin), {})
    steps = []

    def add(kind: str, vendor_key: str, label: str, values: dict, details: list[tuple[str, str]]) -> None:
        vendor, url, prefilled = links.build(vendor_key, values)
        steps.append(BookingStep(kind=kind, label=label, vendor=vendor, deep_link=url, prefilled=prefilled, done=False,
                                 details=[{"label": a, "value": b} for a, b in details]))

    def travel(kind: str, mode: str, a: str, b: str, codes: tuple[str, str], dep: datetime) -> None:
        def named(place: str, code: str) -> str:
            return f"{place} ({code})" if code else place
        add(kind, mode, f"{a} to {b} by {mode}",
            {"from": a, "to": b, "from_code": codes[0], "to_code": codes[1], "date": dep.date().isoformat()},
            [("From", named(a, codes[0])), ("To", named(b, codes[1])), ("Date", _day(dep)),
             ("Passengers", str(trip.group_size)), ("Sample departure time", _clock(dep))])

    out, back = j.out.mode, j.back.mode
    travel("outbound", out, trip.origin, city.name,
           (origin_codes.get(out, ""), city.hubs[out].get("code", "")), j.out_dep)
    travel("return", back, city.name, trip.origin,
           (city.hubs[back].get("code", ""), origin_codes.get(back, "")), j.back_dep)
    if plan.nights and plan.hotel:
        checkout = j.back_dep.date()
        checkin = checkout - timedelta(days=plan.nights)
        area = f"{plan.hotel.area}, {city.name}"
        add("hotel", "hotel", f"Hotel in {area}",
            {"area": area, "checkin": checkin.isoformat(), "checkout": checkout.isoformat(),
             "guests": trip.group_size, "rooms": plan.rooms},
            [("Area", area), ("Check-in", _day(checkin)), ("Check-out", _day(checkout)),
             ("Guests", str(trip.group_size)), ("Rooms", str(plan.rooms)),
             ("Sample price per room, per night", f"₹{plan.hotel.price_per_night:,.0f}"),
             ("Note", "The hotel in your plan is a sample, so look for a similar one in this area.")])
    return steps


def confirm(db: Session, plan: Plan) -> BookingOut:
    trip = plan.trip
    if trip.status != "draft":
        if trip.confirmed_plan_id != plan.id:
            raise HTTPException(409, "You have already confirmed a different plan for this trip.")
        return booking(db, trip)
    plan.steps = build_steps(plan)
    create_reminders(db, plan)
    trip.status, trip.confirmed_plan_id = "confirmed", plan.id
    db.commit()
    return booking(db, trip)


def reopen(db: Session, trip: Trip) -> Trip:
    """Undo the choice of plan so that it can be changed. The checklist is made again when a plan is chosen."""
    if trip.status == "completed":
        raise HTTPException(409, "This trip is over, so its plan can't be changed.")
    if trip.status == "confirmed":
        db.execute(delete(BookingStep).where(BookingStep.plan_id == trip.confirmed_plan_id))
        db.execute(delete(Reminder).where(Reminder.trip_id == trip.id))
        trip.status, trip.confirmed_plan_id = "draft", None
        db.commit()
        db.expire_all()  # the plan may still hold the old checklist
    return trip


def booking(db: Session, trip: Trip) -> BookingOut:
    plan = db.get(Plan, trip.confirmed_plan_id) if trip.confirmed_plan_id else None
    if plan is None:
        raise HTTPException(409, "Confirm a plan first to get its booking checklist.")
    return BookingOut(trip=trip_out(trip), plan=plan_summary(plan),
                      steps=[BookingStepOut.model_validate(s) for s in plan.steps])


def tick(db: Session, user_id: int, step_id: int, done: bool) -> BookingStep:
    step = db.scalar(select(BookingStep).join(Plan).join(Trip).where(BookingStep.id == step_id, Trip.user_id == user_id))
    if step is None:
        raise HTTPException(404, "Booking step not found.")
    step.done = done
    db.commit()
    return step
