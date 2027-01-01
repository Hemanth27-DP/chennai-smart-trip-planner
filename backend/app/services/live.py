"""During the trip: what is on now, and a new plan for the rest of the day when the group is late or skips a stop.
Stops that have started, and all other days, stay as they are. The genetic algorithm arranges what is left of the day.
The position in the plan comes from the clock alone; nobody's location is read."""
from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import clock
from ..models import Plan
from ..scheduler.base import HOTEL, DayWindow, Problem, Schedule, Visit
from ..scheduler.validity import violations
from ..schemas import ItemOut, MovedStop, ReplanIn, ReplanOut, ReplanStop, TodayOut
from .edits import Draft, find_item, save
from .planner import DEFAULT_SCHEDULER, Rests, build_items, context_of, plan_journey, schedule_of

PREVIEW_LASTS = timedelta(minutes=15)


@dataclass
class Moment:
    now: datetime
    practice: bool
    phase: str
    first: datetime
    last: datetime


def _moment(plan: Plan, at: datetime | None) -> Moment:
    j, trip = plan_journey(plan), plan.trip
    now = clock.now_in(trip.city.timezone).replace(second=0, microsecond=0)
    chosen = trip.status == "confirmed" and trip.confirmed_plan_id == plan.id
    practice = now < j.out_arr or (now <= j.back_dep and not chosen)
    if at is not None:
        at = at.replace(second=0, microsecond=0)
        if practice and not j.out_arr <= at <= j.back_dep:
            raise HTTPException(422, "Choose a moment between your arrival and your departure.")
        if not practice and not timedelta() <= now - at <= PREVIEW_LASTS:
            raise HTTPException(409, "Time has moved on since this was worked out. Look at the new plan again.")
        now = at
    phase = "before" if now < j.out_arr else "after" if now > j.back_dep else "during"
    return Moment(now, practice, phase, j.out_arr, j.back_dep)


def today(plan: Plan, at: datetime | None) -> TodayOut:
    m = _moment(plan, at)
    if m.phase != "during":
        return TodayOut(phase=m.phase, practice=m.practice, now=m.now, first=m.first, last=m.last, day=None, here=None,
                        next=None, ahead=[])
    day = (m.now.date() - m.first.date()).days + 1
    items = sorted((i for i in plan.items if i.day == day and i.type != "transfer"), key=lambda i: (i.start, i.end))
    begun = [i for i in items if i.start <= m.now]
    ahead = [i for i in items if i.start > m.now]
    return TodayOut(phase="during", practice=m.practice, now=m.now, first=m.first, last=m.last, day=day,
                    here=begun[-1].label if begun else None, next=ItemOut.model_validate(ahead[0]) if ahead else None,
                    ahead=[ItemOut.model_validate(i) for i in ahead if i.type == "poi"])


def _rest_of_day(p: Problem, window: DayWindow, here, places: set[int], must: set[int], cap: float | None) -> Problem:
    """The same rules for one shorter day. It starts where the group is, so rides "from the hotel" start there."""
    legs = {(a, b): leg for (a, b), leg in p.legs.items() if a != HOTEL}
    legs |= {(HOTEL, b): leg for (a, b), leg in p.legs.items() if a == here and b != HOTEL}
    return replace(p, days=[window], legs=legs, places={i: p.places[i] for i in places}, must_see=frozenset(must),
                   spend_cap=cap)


def replan(db: Session, plan: Plan, data: ReplanIn) -> ReplanOut:
    m = _moment(plan, data.at)
    if m.phase != "during":
        raise HTTPException(409, "This works from your arrival until you leave for home.")
    if data.save and m.practice:
        raise HTTPException(409, "This is practice, so there is nothing to save.")
    if data.save and data.at is None:
        raise HTTPException(422, "Look at the new plan first, then save it.")
    ctx = context_of(db, plan)
    schedule, rests = schedule_of(plan)
    p = ctx.problem
    index, t = (m.now.date() - p.days[0].date).days, m.now.hour * 60 + m.now.minute
    w, day = p.days[index], schedule[index]
    begun, ahead = [v for v in day if v.start <= t], [v for v in day if v.start > t]
    here, free = (begun[-1].place_id, begun[-1].end) if begun else (HOTEL, w.start)
    skipped: set[int] = set()
    if data.kind == "skip":
        item = find_item(plan, data.item_id)
        skipped = {item.poi_id} & {v.place_id for v in ahead} if item.day == w.day else set()
        if not skipped:
            raise HTTPException(409, "You can skip places that are still to come today.")
        ready = max(t, free)
    else:
        leave = free if t < free else ahead[0].start - p.legs[here, ahead[0].place_id].minutes if ahead else t
        if begun and not ahead and t >= free + p.legs[here, HOTEL].minutes:
            here = HOTEL  # back from the last stop
        ready = max(t, leave + data.minutes)
    left = [v for v in ahead if v.place_id not in skipped]
    window = replace(w, start=ready)
    new, unchanged = _arrange(plan, ctx.problem, schedule, rests, index, begun, left, here, window, skipped, ctx)
    kept = rests if unchanged else _past_rests(rests, w.day, t)
    draft = Draft(ctx, [[*begun, *new] if n == index else d for n, d in enumerate(schedule)], kept, not unchanged)
    out = _compare(plan, draft, m, index, ahead, new, skipped, unchanged and not skipped)
    out.warning = _warning(plan, p, index, here, ready, new, w)
    if data.save:
        if not out.unchanged:
            plan.changes = [*plan.changes, {"at": m.now.isoformat(), "text": _describe(ctx, data, skipped, out)}]
            plan.skipped_poi_ids = [*plan.skipped_poi_ids, *skipped]
            save(db, plan, draft)
        out.saved = True
    return out


def _arrange(plan: Plan, p: Problem, schedule: Schedule, rests: Rests, index: int, begun: list[Visit], left: list[Visit],
             here, window: DayWindow, skipped: set[int], ctx) -> tuple[list[Visit], bool]:
    """The new visits for the rest of the day, and whether they are the old ones untouched."""
    keep = {v.place_id for v in left}
    done = Draft(ctx, [begun if n == index else d for n, d in enumerate(schedule)], rests).total
    if here != HOTEL:
        done -= p.legs[here, HOTEL].cost  # the ride back is counted again with the new stops
    over = plan.total_cost > plan.trip.budget
    cap = None if over else plan.trip.budget - done
    used = {v.place_id for d in schedule for v in d} | skipped | set(plan.skipped_poi_ids)
    spare = {i for i, x in p.places.items() if i not in used and (x.fee == 0 or not over)}

    def solve(places: set[int]) -> list[Visit]:
        problem = _rest_of_day(p, window, here, places, keep, cap)
        return DEFAULT_SCHEDULER().schedule(problem, seed=plan.id * 31 + window.start).schedule[0]
    if not skipped:
        if not violations(_rest_of_day(p, window, here, keep, keep, None), [left]):
            return left, True
        new = solve(keep)
        if {v.place_id for v in new} == keep:
            return new, False
    return solve(keep | spare), False


def _past_rests(rests: Rests, day: int, t: int) -> Rests:
    """A rest still to come today gives way to the new stops. One that is going on ends now."""
    today = [(a, min(b, t)) for a, b in rests.get(day, []) if a + 5 <= t]
    return {d: r for d, r in rests.items() if d != day} | ({day: today} if today else {})


def _warning(plan: Plan, p: Problem, index: int, here, ready: int, new: list[Visit], w: DayWindow) -> str | None:
    if index != len(p.days) - 1 or new:
        return None
    back = p.legs[here, HOTEL].minutes if here != HOTEL else 0
    if ready + back <= w.end:
        return None
    due = f"{(w.end // 60 - 1) % 12 + 1}:{w.end % 60:02d} {'am' if w.end < 720 else 'pm'}"
    must = "leave the hotel" if plan.hotel else "be back at the station, bus stand or airport"
    return f"You need to {must} by {due} to catch your ride home. Being this late, you may miss it."


def _compare(plan: Plan, d: Draft, m: Moment, index: int, ahead: list[Visit], new: list[Visit], skipped: set[int],
             unchanged: bool) -> ReplanOut:
    midnight = datetime.combine(d.ctx.problem.days[index].date, time())
    names, old = d.ctx.pois, {v.place_id: v for v in ahead}

    def at(minute: int) -> datetime:
        return midnight + timedelta(minutes=minute)

    def state(i) -> str:
        if i.start <= m.now:
            return "past"
        if i.type != "poi":
            return "same"
        if i.poi_id not in old:
            return "new"
        return "same" if at(old[i.poi_id].start) == i.start else "moved"
    items = [i for i in build_items(d.ctx, d.schedule, d.rests) if i.day == index + 1]
    now_in = {v.place_id for v in new}
    return ReplanOut(
        practice=m.practice, saved=False, now=m.now, day=index + 1, unchanged=unchanged, warning=None,
        items=[ReplanStop(start=i.start, end=i.end, type=i.type, label=i.label, detail=i.detail or "", cost=i.cost,
                          state=state(i)) for i in sorted(items, key=lambda i: (i.start, i.end))],
        moved=[MovedStop(label=names[v.place_id].name, was=at(old[v.place_id].start), now=at(v.start))
               for v in new if v.place_id in old and old[v.place_id].start != v.start],
        dropped=[names[v.place_id].name for v in ahead if v.place_id not in now_in | skipped],
        added=[names[v.place_id].name for v in new if v.place_id not in old],
        cost_change=round(d.total - plan.total_cost, 2))


def _describe(ctx, data: ReplanIn, skipped: set[int], out: ReplanOut) -> str:
    said = [f"Skipped {ctx.pois[i].name}" for i in skipped] or [f"Running {data.minutes} min late"]
    for verb, names in (("moved", [x.label for x in out.moved]), ("took out", out.dropped), ("added", out.added)):
        if names:
            said.append(f"{verb} {', '.join(names)}")
    return "; ".join(said) + "."
