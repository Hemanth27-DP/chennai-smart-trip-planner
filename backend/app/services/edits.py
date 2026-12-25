"""Changes to a stored plan. Each edit re-checks only the slot or day it touches, then lays the trip out again."""
from dataclasses import dataclass, replace

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import clock
from ..models import Plan, PlanItem, TransportOption
from ..scheduler.base import HOTEL, Schedule, Visit
from ..scheduler.validity import fit_visit, gap_ok, violations
from ..schemas import Alternative, AlternativesOut, PlaceOut, TransportChoice
from .journeys import Journey, usable
from .planner import Context, Rests, build_items, context_of, plan_journey, schedule_of, store, transport_for
from .trips import transport_out

MAX_OFFERS = 3


def _cost(ctx: Context, schedule: Schedule, rests: Rests) -> float:
    return round(sum(i.cost for i in build_items(ctx, schedule, rests)), 2)


def find_item(plan: Plan, item_id: int) -> PlanItem:
    item = next((i for i in plan.items if i.id == item_id), None)
    if item is None:
        raise HTTPException(404, "That stop is no longer in the plan. Reload the page and try again.")
    return item


@dataclass
class Slot:
    """The gap left when one stop or rest is lifted out of its day."""
    ctx: Context
    schedule: Schedule
    rests: Rests
    index: int  # position of the day in the schedule
    old: tuple[int, int]
    prev: int | str
    prev_end: int
    nxt: int | str
    nxt_start: int
    bounds: tuple[int, int]

    def with_visit(self, v: Visit) -> Schedule:
        return [sorted([*day, v]) if n == self.index else day for n, day in enumerate(self.schedule)]

    def fit(self, poi_id: int) -> Visit | None:
        p = self.ctx.problem
        return fit_visit(p, p.places[poi_id], p.days[self.index], self.prev, self.prev_end, self.nxt, self.nxt_start,
                         length=self.old[1] - self.old[0], prefer=self.old[0], bounds=self.bounds)


def _slot(db: Session, plan: Plan, item: PlanItem) -> Slot:
    ctx = context_of(db, plan)
    schedule, rests = schedule_of(plan)
    index = item.day - 1
    window, start = ctx.problem.days[index], item.start.hour * 60 + item.start.minute
    old = (start, start + int((item.end - item.start).total_seconds() // 60))
    if item.type == "poi":
        schedule[index] = [v for v in schedule[index] if v.place_id != item.poi_id]
    else:
        rests[item.day] = [r for r in rests[item.day] if r != old]
    before = [v for v in schedule[index] if v.end <= old[0]]
    after = [v for v in schedule[index] if v.start >= old[1]]
    others = rests.get(item.day, [])
    return Slot(ctx, schedule, rests, index, old,
                before[-1].place_id if before else HOTEL, before[-1].end if before else window.start,
                after[0].place_id if after else HOTEL, after[0].start if after else window.end,
                (max([window.start, *(b for _, b in others if b <= old[0])]),
                 min([window.end, *(a for a, _ in others if a >= old[1])])))


def _require_swappable(item: PlanItem) -> None:
    if item.is_lunch or item.type not in ("poi", "rest"):
        raise HTTPException(409, "Only places and rest times can be swapped.")


def _used(plan: Plan) -> set[int]:
    return {i.poi_id for i in plan.items if i.poi_id}


def _affordable(plan: Plan, total: float) -> bool:
    return total <= max(plan.trip.budget, plan.total_cost) + 1e-6


def alternatives(db: Session, plan: Plan, item: PlanItem) -> AlternativesOut:
    _require_swappable(item)
    slot = _slot(db, plan, item)
    p = slot.ctx.problem
    unused = [i for i in p.places if i not in _used(plan)]
    if not unused:
        return AlternativesOut(options=[], reason="Every place we have for your interests is already in this plan.")
    fitting = [v for v in map(slot.fit, unused) if v]
    if not fitting:
        return AlternativesOut(options=[], reason="No other matching place is open and close enough for this slot.")
    fitting.sort(key=lambda v: (p.legs[slot.prev, v.place_id].minutes, -p.places[v.place_id].score))
    midnight = item.start.replace(hour=0, minute=0)
    options = []
    for v in fitting:
        total = _cost(slot.ctx, slot.with_visit(v), slot.rests)
        if _affordable(plan, total):
            options.append(Alternative(
                poi=PlaceOut.model_validate(slot.ctx.pois[v.place_id]),
                start=midnight.replace(hour=v.start // 60, minute=v.start % 60),
                end=midnight.replace(hour=v.end // 60, minute=v.end % 60),
                travel_minutes=p.legs[slot.prev, v.place_id].minutes, cost_change=round(total - plan.total_cost, 2)))
        if len(options) == MAX_OFFERS:
            break
    return AlternativesOut(options=options, reason=None if options else
                           "Other places fit the time, but each would take the trip over budget.")


def swap_place(db: Session, plan: Plan, item: PlanItem, poi_id: int) -> None:
    _require_swappable(item)
    slot = _slot(db, plan, item)
    if poi_id in _used(plan):
        raise HTTPException(409, "That place is already in your plan.")
    visit = slot.fit(poi_id) if poi_id in slot.ctx.problem.places else None
    if visit is None:
        raise HTTPException(409, "That place doesn't fit this slot. Pick one from the list.")
    schedule = slot.with_visit(visit)
    if not _affordable(plan, _cost(slot.ctx, schedule, slot.rests)):
        raise HTTPException(409, "That place would take the trip over budget.")
    store(plan, slot.ctx, schedule, slot.rests)
    db.commit()


def make_rest(db: Session, plan: Plan, item: PlanItem) -> None:
    if item.type != "poi":
        raise HTTPException(409, "Only a place can be turned into rest time.")
    slot = _slot(db, plan, item)
    skips_ride = slot.prev == slot.nxt == HOTEL
    if not skips_ride and not gap_ok(slot.ctx.problem, slot.prev, slot.prev_end, slot.nxt, slot.nxt_start):
        # Only possible when live travel times disagree with each other: the direct ride is longer than via this stop.
        raise HTTPException(409, "There is no direct ride that fits between the stops around this one.")
    slot.rests.setdefault(item.day, []).append(slot.old)
    store(plan, slot.ctx, slot.schedule, slot.rests)
    db.commit()


# Transport ------------------------------------------------------------------------------------------

@dataclass
class Change:
    journey: Journey
    reason: str | None
    ctx: Context | None = None


def _try_transport(db: Session, plan: Plan, option: TransportOption) -> Change:
    outbound = option.direction == "outbound"
    now, trip = plan_journey(plan), plan.trip
    new = plan_journey(plan, out=option) if outbound else plan_journey(plan, back=option)

    def no(reason: str) -> Change:
        return Change(new, reason)
    if option.seats < trip.group_size:
        return no("Not enough seats for your group.")
    if new.out_dep <= clock.now_in(trip.city.timezone):
        return no("This one has already left.")
    if not plan.nights and new.out.mode != new.back.mode:
        return no("A day trip has to use the same kind of transport both ways.")
    if new.out_arr.date() != now.out_arr.date() or new.nights != now.nights:
        return no("It arrives on a different day, which would change your hotel nights.")
    if not usable(new, trip.city):
        return no("It leaves too little time in the city.")
    ctx = context_of(db, plan, new)
    day = 0 if outbound else -1
    visits = schedule_of(plan)[0][day]
    if violations(replace(ctx.problem, days=[ctx.problem.days[day]], spend_cap=None), [visits]):
        return no("It arrives too late for your first stop on Day 1." if outbound else
                  "It leaves too early for your last day's stops.")
    return Change(new, None, ctx)


def transport_choices(db: Session, plan: Plan, direction: str) -> list[TransportChoice]:
    schedule, rests = schedule_of(plan)
    current = plan.outbound if direction == "outbound" else plan.inbound
    out = []
    for option in transport_for(db, plan.trip):
        if option.direction != direction:
            continue
        change = _try_transport(db, plan, option)
        j = change.journey
        if option.id == current.id:
            delta = 0.0
        elif change.ctx:
            delta = _cost(change.ctx, schedule, rests) - plan.total_cost
        else:
            delta = (option.price_pp - current.price_pp) * plan.trip.group_size
        times = (j.out_dep, j.out_arr) if direction == "outbound" else (j.back_dep, j.back_arr)
        out.append(TransportChoice(option=transport_out(option, *times), selected=option.id == current.id,
                                   fits=change.reason is None, reason=change.reason, cost_change=round(delta, 2)))
    return sorted(out, key=lambda c: (not c.selected, not c.fits, c.option.departs, c.option.id))


def swap_transport(db: Session, plan: Plan, direction: str, option_id: int) -> None:
    option = db.get(TransportOption, option_id)
    trip = plan.trip
    if (option is None or option.direction != direction or option.city_id != trip.city_id
            or option.origin != trip.origin):
        raise HTTPException(404, "That service isn't available for this trip.")
    change = _try_transport(db, plan, option)
    if change.ctx is None:
        raise HTTPException(409, change.reason)
    schedule, rests = schedule_of(plan)
    if direction == "outbound":
        plan.outbound = option
    else:
        plan.inbound = option
    if plan.outbound.mode == plan.inbound.mode:
        plan.transport_mode = option.mode
    store(plan, change.ctx, schedule, rests)
    db.commit()
