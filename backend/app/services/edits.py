"""Changes to a stored plan. A change keeps the other stops where they are when they still fit. When they don't, the
genetic algorithm arranges the days again around the places already chosen. Every price shown before a change is
worked out by making the change on a draft, so it is what the traveller gets."""
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..models import POI, Hotel, Plan, PlanItem, TransportOption
from ..scheduler.base import HOTEL, Schedule, Visit
from ..scheduler.validity import fit_visit, gap_ok, violations
from ..schemas import (
    AddChoice,
    Alternative,
    AlternativesOut,
    HotelChoice,
    HotelOut,
    ModeChoice,
    PlaceOut,
    TransportChoice,
)
from .budget import rooms_needed
from .checks import require_sound
from .filtering import allowed, matching
from .journeys import Journey, best_journey, usable
from .planner import (
    DEFAULT_SCHEDULER,
    MODE_ORDER,
    Context,
    Rests,
    build_context,
    build_items,
    choose_hotel,
    context_of,
    plan_journey,
    schedule_of,
    store,
    transport_for,
)
from .trips import transport_out

MAX_OFFERS = 12
MAX_REARRANGED = 4  # offers that move the day's other stops, only added when few places fit as they are


def _cost(ctx: Context, schedule: Schedule, rests: Rests) -> float:
    return round(sum(i.cost for i in build_items(ctx, schedule, rests)), 2)


@dataclass
class Draft:
    """A changed plan that has not been saved."""
    ctx: Context
    schedule: Schedule
    rests: Rests
    rearranged: bool = False

    @property
    def total(self) -> float:
        return _cost(self.ctx, self.schedule, self.rests)


def save(db: Session, plan: Plan, d: Draft) -> None:
    j = d.ctx.journey
    plan.outbound, plan.inbound, plan.hotel, plan.rooms = j.out, j.back, d.ctx.hotel, d.ctx.rooms
    plan.nights, plan.edited = d.ctx.nights, True
    if j.out.mode == j.back.mode:
        plan.transport_mode = j.out.mode
    store(plan, d.ctx, d.schedule, d.rests)
    db.flush()
    require_sound(db, plan)
    db.commit()


def find_item(plan: Plan, item_id: int) -> PlanItem:
    item = next((i for i in plan.items if i.id == item_id), None)
    if item is None:
        raise HTTPException(404, "That stop is no longer in the plan. Reload the page and try again.")
    return item


def _used(plan: Plan) -> set[int]:
    return {i.poi_id for i in plan.items if i.poi_id}


def _over(plan: Plan, total: float) -> bool:
    return total > plan.trip.budget + 1e-6


# Places ---------------------------------------------------------------------------------------------

def arrange_day(plan: Plan, ctx: Context, schedule: Schedule, index: int, places: Iterable[int]) -> list[Visit] | None:
    """Let the genetic algorithm fit exactly these places into one day, or say it can't."""
    wanted = set(places)
    p = replace(ctx.problem, places={i: ctx.problem.places[i] for i in wanted}, days=[ctx.problem.days[index]],
                spend_cap=None, must_see=frozenset(wanted))
    if any(p.places[i].visit_min > p.days[0].end - p.days[0].start for i in wanted):
        return None
    day = DEFAULT_SCHEDULER(population=20, generations=10).schedule(p, seed=plan.id * 31 + index).schedule[0]
    return day if {v.place_id for v in day} == wanted else None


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

    def with_day(self, day: list[Visit]) -> Schedule:
        return [day if n == self.index else d for n, d in enumerate(self.schedule)]

    def fit(self, poi_id: int) -> Visit | None:
        p = self.ctx.problem
        return fit_visit(p, p.places[poi_id], p.days[self.index], self.prev, self.prev_end, self.nxt, self.nxt_start,
                         length=self.old[1] - self.old[0], prefer=self.old[0], bounds=self.bounds)

    def put(self, plan: Plan, poi_id: int, rearrange: bool) -> Draft | None:
        """Use the gap itself, or if allowed move the day's other stops to make room."""
        day = self.schedule[self.index]
        v = self.fit(poi_id)
        if v:
            return Draft(self.ctx, self.with_day(sorted([*day, v])), self.rests)
        if not rearrange:
            return None
        new = arrange_day(plan, self.ctx, self.schedule, self.index, [*(v.place_id for v in day), poi_id])
        number = self.ctx.problem.days[self.index].day
        return new and Draft(self.ctx, self.with_day(new), {d: r for d, r in self.rests.items() if d != number}, True)


def _slot(db: Session, plan: Plan, item: PlanItem, wider: bool = False) -> Slot:
    ctx = context_of(db, plan, wider=wider)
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


def alternatives(db: Session, plan: Plan, item: PlanItem) -> AlternativesOut:
    """Places that match the interests come first, then the nearest others in the city."""
    _require_swappable(item)
    slot = _slot(db, plan, item, wider=True)
    p, used, interests = slot.ctx.problem, _used(plan), plan.trip.interests
    unused = sorted((i for i in p.places if i not in used and (slot.prev, i) in p.legs),
                    key=lambda i: (p.places[i].category not in interests, p.legs[slot.prev, i].minutes, -p.places[i].score))
    if not unused:
        return AlternativesOut(options=[], reason="Every place we have in this city is already in this plan.")
    found: list[tuple[int, Draft]] = []
    for rearrange, limit in ((False, MAX_OFFERS), (True, MAX_REARRANGED)):
        if rearrange and len(found) >= MAX_REARRANGED:
            break
        todo = [i for i in unused if i not in {f for f, _ in found}]
        tries = todo if not rearrange else todo[:limit * 2]
        added = 0
        for i in tries:
            draft = slot.put(plan, i, rearrange)
            if draft:
                found.append((i, draft))
                added += 1
            if added == limit:
                break
    midnight = item.start.replace(hour=0, minute=0)
    options = []
    for i, d in found:
        v = next(v for v in d.schedule[slot.index] if v.place_id == i)
        total = d.total
        options.append(Alternative(
            poi=PlaceOut.model_validate(slot.ctx.pois[i]), matches=p.places[i].category in interests,
            start=midnight.replace(hour=v.start // 60, minute=v.start % 60),
            end=midnight.replace(hour=v.end // 60, minute=v.end % 60), travel_minutes=p.legs[slot.prev, i].minutes,
            cost_change=round(total - plan.total_cost, 2), over_budget=_over(plan, total), rearranges=d.rearranged))
    return AlternativesOut(options=options, reason=None if options else
                           "No other place is open and close enough for this part of the day.")


def swap_place(db: Session, plan: Plan, item: PlanItem, poi_id: int) -> None:
    _require_swappable(item)
    if poi_id in _used(plan):
        raise HTTPException(409, "That place is already in your plan.")
    slot = _slot(db, plan, item, wider=True)
    draft = slot.put(plan, poi_id, rearrange=True) if poi_id in slot.ctx.problem.places else None
    if not draft:
        raise HTTPException(409, "That place doesn't fit this part of the day. Pick one from the list.")
    save(db, plan, draft)


def make_rest(db: Session, plan: Plan, item: PlanItem) -> None:
    if item.type != "poi":
        raise HTTPException(409, "Only a place can be turned into rest time.")
    slot = _slot(db, plan, item)
    skips_ride = slot.prev == slot.nxt == HOTEL
    if not skips_ride and not gap_ok(slot.ctx.problem, slot.prev, slot.prev_end, slot.nxt, slot.nxt_start):
        # Only possible when live travel times disagree with each other: the direct ride is longer than via this stop.
        raise HTTPException(409, "There is no direct ride that fits between the stops around this one.")
    slot.rests.setdefault(item.day, []).append(slot.old)
    save(db, plan, Draft(slot.ctx, slot.schedule, slot.rests))


def _insert(ctx: Context, schedule: Schedule, rests: Rests, poi_id: int) -> tuple[int, Draft] | None:
    """The gap, on any day, that adds the least riding. Existing stops and rests stay put."""
    p, best = ctx.problem, None
    for n, (w, visits) in enumerate(zip(p.days, schedule)):
        stops = [(HOTEL, w.start, w.start), *((v.place_id, v.start, v.end) for v in visits), (HOTEL, w.end, w.end)]
        for (a, _, a_end), (b, b_start, _) in zip(stops, stops[1:]):
            edges = [a_end, *(t for r in rests.get(w.day, []) for t in r if a_end <= t <= b_start), b_start]
            for lo, hi in zip(sorted(edges), sorted(edges)[1:]):
                if any(s <= lo and hi <= e for s, e in rests.get(w.day, [])):
                    continue
                v = fit_visit(p, p.places[poi_id], w, a, a_end, b, b_start, bounds=(lo, hi))
                if v is None:
                    continue
                direct = p.legs[a, b].minutes if a != b else 0
                extra = p.legs[a, poi_id].minutes + p.legs[poi_id, b].minutes - direct
                if best is None or extra < best[0]:
                    new = [sorted([*day, v]) if k == n else day for k, day in enumerate(schedule)]
                    best = (extra, n, Draft(ctx, new, rests))
    return best and best[1:]


def add_choices(db: Session, plan: Plan) -> list[AddChoice]:
    """Every place that isn't in the plan, with what adding it does to the total."""
    ctx = context_of(db, plan, wider=True)
    schedule, rests = schedule_of(plan)
    out = []
    for i in ctx.problem.places:
        if i in _used(plan):
            continue
        spot = _insert(ctx, schedule, rests, i)
        total = spot[1].total if spot else None
        out.append(AddChoice(poi=PlaceOut.model_validate(ctx.pois[i]), matches=ctx.pois[i].category in plan.trip.interests,
                             day=spot[0] + 1 if spot else None,
                             cost_change=None if total is None else round(total - plan.total_cost, 2),
                             over_budget=total is not None and _over(plan, total)))
    return sorted(out, key=lambda c: (c.day is None, not c.matches, c.cost_change or 0, c.poi.name))


def add_place(db: Session, plan: Plan, poi_id: int) -> None:
    if poi_id in _used(plan):
        raise HTTPException(409, "That place is already in your plan.")
    ctx = context_of(db, plan, wider=True)
    if poi_id not in ctx.problem.places:
        if poi_id in ctx.pois:
            raise HTTPException(409, "That place is on this trip's avoid list. Change your trip details to add it.")
        raise HTTPException(404, "We don't have that place for this city.")
    schedule, rests = schedule_of(plan)
    spot = _insert(ctx, schedule, rests, poi_id)
    if spot:
        return save(db, plan, spot[1])
    drafts = []
    for n, day in enumerate(schedule):
        new = arrange_day(plan, ctx, schedule, n, [*(v.place_id for v in day), poi_id])
        if new:
            number = ctx.problem.days[n].day
            drafts.append(Draft(ctx, [new if k == n else d for k, d in enumerate(schedule)],
                                {d: r for d, r in rests.items() if d != number}, True))
    if not drafts:
        raise HTTPException(409, "Your days are too full for that place, or it is closed. Swap or remove a stop first.")
    save(db, plan, min(drafts, key=lambda d: d.total))


# Transport and hotel --------------------------------------------------------------------------------

def redo(db: Session, plan: Plan, j: Journey, hotel: Hotel | None, rooms: int) -> Draft:
    """The plan with another journey or hotel. Stops stay as they are if they still work."""
    trip, used, now = plan.trip, _used(plan), plan_journey(plan)
    schedule, rests = schedule_of(plan)
    ctx = build_context(db, trip, j, hotel, rooms, keep=used)
    same_days = j.out_arr.date() == now.out_arr.date() and j.back_dep.date() == now.back_dep.date()
    if same_days and used <= ctx.problem.places.keys() and not violations(replace(ctx.problem, spend_cap=None), schedule):
        return Draft(ctx, schedule, rests)
    # A list of choices runs this once for each, so it uses fewer rounds than a new plan.
    # Keep to the chosen places unless the new times leave a longer stay to fill.
    p = ctx.problem
    if j.back_dep - j.out_arr <= now.back_dep - now.out_arr + timedelta(hours=1):
        p.places = {i: x for i, x in p.places.items() if i in used}
    p.must_see = frozenset(used & p.places.keys())
    new = DEFAULT_SCHEDULER(generations=20).schedule(p, seed=plan.id * 31).schedule
    return Draft(ctx, new, {}, True)


def _blocked(plan: Plan, j: Journey) -> str | None:
    trip = plan.trip
    if min(j.out.seats, j.back.seats) < trip.group_size:
        return "Not enough seats for your group."
    if j.out_dep <= clock.now_in(trip.city.timezone):
        return "This one has already left."
    if not usable(j, trip.city):
        return "It leaves too little time in the city."
    if not j.nights and j.out.mode != j.back.mode:
        return "A day trip has to use the same kind of transport both ways."
    return None


def _with_journey(db: Session, plan: Plan, j: Journey) -> Draft:
    if not j.nights:
        return redo(db, plan, j, None, 0)
    if plan.hotel:
        return redo(db, plan, j, plan.hotel, plan.rooms)
    hotels = list(db.scalars(select(Hotel).filter_by(city_id=plan.trip.city_id).order_by(Hotel.id)))
    everywhere = list(db.scalars(select(POI).filter_by(city_id=plan.trip.city_id)))
    pois = matching(allowed(everywhere, plan.trip), plan.trip.interests)
    return redo(db, plan, j, *choose_hotel(plan.trip, j, hotels, pois))


def _lost(plan: Plan, d: Draft) -> list[str]:
    kept = {v.place_id for day in d.schedule for v in day}
    return [i.label for i in plan.items if i.type == "poi" and i.poi_id not in kept]


def _new_journey(plan: Plan, option: TransportOption) -> Journey:
    return plan_journey(plan, out=option) if option.direction == "outbound" else plan_journey(plan, back=option)


def transport_choices(db: Session, plan: Plan, direction: str) -> list[TransportChoice]:
    current = plan.outbound if direction == "outbound" else plan.inbound
    out = []
    for option in transport_for(db, plan.trip):
        if option.direction != direction:
            continue
        j, selected = _new_journey(plan, option), option.id == current.id
        reason = None if selected else _blocked(plan, j)
        draft = None if selected or reason else _with_journey(db, plan, j)
        total = draft.total if draft else plan.total_cost
        times = (j.out_dep, j.out_arr) if direction == "outbound" else (j.back_dep, j.back_arr)
        out.append(TransportChoice(
            option=transport_out(option, *times), selected=selected, fits=reason is None, reason=reason,
            cost_change=round(total - plan.total_cost, 2), over_budget=_over(plan, total),
            rearranges=bool(draft and draft.rearranged), drops=_lost(plan, draft) if draft else [], nights=j.nights))
    return sorted(out, key=lambda c: (not c.selected, not c.fits, c.option.departs, c.option.id))


def swap_transport(db: Session, plan: Plan, direction: str, option_id: int) -> None:
    option, trip = db.get(TransportOption, option_id), plan.trip
    if (option is None or option.direction != direction or option.city_id != trip.city_id
            or option.origin != trip.origin):
        raise HTTPException(404, "That service isn't available for this trip.")
    j = _new_journey(plan, option)
    reason = _blocked(plan, j)
    if reason:
        raise HTTPException(409, reason)
    save(db, plan, _with_journey(db, plan, j))


def mode_choices(db: Session, plan: Plan) -> list[ModeChoice]:
    """Travelling both ways by another kind of transport."""
    options = transport_for(db, plan.trip)
    modes, now, out = {o.mode for o in options}, plan_journey(plan), []
    for mode in [m for m in MODE_ORDER if m in modes] + sorted(modes - set(MODE_ORDER)):
        selected = now.out.mode == now.back.mode == mode
        j = now if selected else best_journey(plan.trip, options, mode)
        reason = "No service fits your dates and group size." if j is None else None if selected else _blocked(plan, j)
        if j is None or reason:
            out.append(ModeChoice(mode=mode, selected=False, reason=reason))
            continue
        draft = None if selected else _with_journey(db, plan, j)
        total = draft.total if draft else plan.total_cost
        out.append(ModeChoice(
            mode=mode, selected=selected, reason=None, total=total, cost_change=round(total - plan.total_cost, 2),
            over_budget=_over(plan, total), outbound=transport_out(j.out, j.out_dep, j.out_arr),
            inbound=transport_out(j.back, j.back_dep, j.back_arr), nights=j.nights,
            places=sum(map(len, draft.schedule)) if draft else len(_used(plan)), drops=_lost(plan, draft) if draft else []))
    return out


def change_mode(db: Session, plan: Plan, mode: str) -> None:
    j = best_journey(plan.trip, transport_for(db, plan.trip), mode)
    reason = "No service fits your dates and group size." if j is None else _blocked(plan, j)
    if reason:
        raise HTTPException(409, reason)
    save(db, plan, _with_journey(db, plan, j))


def hotel_choices(db: Session, plan: Plan) -> list[HotelChoice]:
    if not plan.hotel:
        return []
    j, out = plan_journey(plan), []
    for h in db.scalars(select(Hotel).filter_by(city_id=plan.trip.city_id).order_by(Hotel.price_per_night)):
        rooms, selected = rooms_needed(plan.trip.group_size, h.room_capacity), h.id == plan.hotel_id
        draft = None if selected else redo(db, plan, j, h, rooms)
        total = draft.total if draft else plan.total_cost
        out.append(HotelChoice(hotel=HotelOut.model_validate(h), rooms=rooms, selected=selected,
                               cost_change=round(total - plan.total_cost, 2), over_budget=_over(plan, total),
                               drops=_lost(plan, draft) if draft else []))
    return out


def change_hotel(db: Session, plan: Plan, hotel_id: int) -> None:
    hotel = db.get(Hotel, hotel_id)
    if hotel is None or hotel.city_id != plan.trip.city_id or not plan.hotel:
        raise HTTPException(404, "That hotel isn't available for this trip.")
    save(db, plan, redo(db, plan, plan_journey(plan), hotel, rooms_needed(plan.trip.group_size, hotel.room_capacity)))
