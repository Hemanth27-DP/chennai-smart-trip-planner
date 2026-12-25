"""Property tests: whatever the inputs, the scheduler never returns an itinerary that breaks a rule.
`independent_check` is written separately from app.scheduler.validity on purpose, minute by minute,
so a bug in the shared rules cannot hide itself."""
import random
from datetime import date, timedelta

import pytest

from app.scheduler.annealing import AnnealingScheduler
from app.scheduler.base import HOTEL, WEEKDAYS, DayWindow, Leg, Place, Problem, Visit, Weights
from app.scheduler.ga import GeneticScheduler, fitness
from app.scheduler.validity import travel_slot, violations
from app.services.planner import DEFAULT_SCHEDULER

LUNCH = (780, 840)


def random_problem(seed: int) -> Problem:
    r = random.Random(seed)
    places = {}
    for i in range(1, r.randint(1, 20) + 1):
        lo = r.randrange(30, 120, 5)
        kind = r.choice(["always", "split", "short", "closed_some_days"])
        spans = {"always": [(0, 1440)], "split": [(360, 720), (960, 1260)], "short": [(600, 700)],
                 "closed_some_days": [(540, 1020)]}[kind]
        hours = {d: ([] if kind == "closed_some_days" and r.random() < 0.4 else spans) for d in WEEKDAYS}
        places[i] = Place(i, f"P{i}", r.choice("abc"), r.random(), hours, lo, lo + r.randrange(0, 90, 5),
                          r.choice([0, 0, 20, 150]))
    keys = [HOTEL, *places]
    legs = {(a, b): Leg(r.randrange(5, 75, 5), 1, r.choice([50, 90, 200]), "1 auto")
            for a in keys for b in keys if a != b and r.random() > 0.03}
    first = date(2027, 1, 1) + timedelta(days=r.randrange(7))
    n = r.randint(1, 5)
    days = [DayWindow(k + 1, first + timedelta(days=k), 510, 1230) for k in range(n)]
    days[0] = DayWindow(1, first, r.choice([510, 700, 800, 1000, 1500]), 1230)
    days[-1] = DayWindow(n, days[-1].date, days[-1].start, r.choice([1230, 1100, 820, 400]))
    return Problem(places, days, legs, LUNCH, r.randint(1, 6), r.choice([None, 300, 1500, 6000]),
                   frozenset(r.sample(sorted(places), min(2, len(places)))) if r.random() < 0.5 else frozenset(),
                   Weights(*(r.random() for _ in range(4))))


def independent_check(p: Problem, schedule) -> None:
    ids = [v.place_id for day in schedule for v in day]
    assert len(ids) == len(set(ids)), "repeated place"
    spent = 0
    for w, day in zip(p.days, schedule):
        at, free_since = HOTEL, w.start
        for v in [*day, None] if day else []:
            to, by = (v.place_id, v.start) if v else (HOTEL, w.end)
            leg = p.legs[at, to]
            spent += leg.cost
            usable = longest = 0
            for minute in range(free_since, by):  # longest run of free minutes outside lunch
                usable = 0 if LUNCH[0] <= minute < LUNCH[1] else usable + 1
                longest = max(longest, usable)
            assert longest >= leg.minutes, "not enough time to travel"
            if v is None:
                break
            place = p.places[v.place_id]
            assert w.start <= v.start < v.end <= w.end
            assert place.visit_min <= v.end - v.start <= place.visit_max
            assert any(a <= v.start and v.end <= b for a, b in place.opening[WEEKDAYS[w.date.weekday()]])
            assert not set(range(v.start, v.end)) & set(range(*LUNCH)), "lunch is not free"
            spent += place.fee * p.group
            at, free_since = v.place_id, v.end
    if p.spend_cap is not None:
        assert spent <= p.spend_cap + 1e-6


@pytest.mark.parametrize("scheduler", [GeneticScheduler(), AnnealingScheduler()], ids=lambda s: s.name)
@pytest.mark.parametrize("block", range(8))
def test_no_invalid_schedule_is_ever_returned(block, scheduler):
    scheduled = 0
    for seed in range(block * 25, block * 25 + 25):
        p = random_problem(seed)
        result = scheduler.schedule(p, seed)
        assert violations(p, result.schedule) == []
        independent_check(p, result.schedule)
        scheduled += sum(map(len, result.schedule))
    assert scheduled > 25  # the check would be empty if nothing was ever scheduled


def simple() -> Problem:
    always = {d: [(0, 1440)] for d in WEEKDAYS}
    places = {i: Place(i, f"P{i}", "ab"[i % 2], 0.5 + i / 20, always, 60, 90, 10) for i in range(1, 9)}
    keys = [HOTEL, *places]
    legs = {(a, b): Leg(20, 3, 50, "1 auto") for a in keys for b in keys if a != b}
    d = date(2027, 1, 4)
    return Problem(places, [DayWindow(1, d, 510, 1230), DayWindow(2, d + timedelta(days=1), 510, 1230)], legs, LUNCH, 2)


@pytest.mark.parametrize("visits,expected", [
    ([Visit(600, 660, 1)], None),
    ([Visit(600, 640, 1)], "visit length"),
    ([Visit(600, 700, 1)], "visit length"),
    ([Visit(750, 810, 1)], "lunch"),
    ([Visit(520, 580, 1)], "Not enough time to reach"),
    ([Visit(600, 660, 1), Visit(670, 730, 2)], "Not enough time to reach P2"),
    ([Visit(700, 770, 1), Visit(850, 910, 2)], "Not enough time to reach P2"),  # the ride would eat into lunch
    ([Visit(1150, 1220, 1)], "back to the hotel"),
    ([Visit(480, 540, 1)], "before the day can begin"),
    ([Visit(1200, 1260, 1)], "after the day must finish"),
])
def test_checker_names_each_broken_rule(visits, expected):
    found = violations(simple(), [visits, []])
    assert (found == []) if expected is None else any(expected in f for f in found)


def test_checker_catches_repeats_closed_places_and_overspending():
    p = simple()
    assert any("repeated" in f for f in violations(p, [[Visit(600, 660, 1)], [Visit(600, 660, 1)]]))
    p.places[1].opening["mon"] = [(600, 640)]
    assert any("not open" in f for f in violations(p, [[Visit(600, 660, 1)], []]))
    p.spend_cap = 100
    assert any("budget" in f for f in violations(p, [[], [Visit(600, 660, 1)]]))


def test_travel_avoids_lunch():
    assert travel_slot(770, 850, 10, LUNCH) == (840, 850)
    assert travel_slot(770, 845, 10, LUNCH) == (770, 780)
    assert travel_slot(775, 845, 10, LUNCH) is None


def test_same_seed_gives_same_plan():
    p = random_problem(3)
    assert GeneticScheduler().schedule(p, 5) == GeneticScheduler().schedule(p, 5)


def test_must_see_places_are_favoured():
    p = simple()
    p.must_see = frozenset({1})  # the lowest-scored place
    s = GeneticScheduler().schedule(p, 1).schedule
    assert 1 in {v.place_id for d in s for v in d}


def test_evolution_improves_on_the_first_generation():
    better = 0
    for seed in range(10):
        p = random_problem(seed)
        start = GeneticScheduler(generations=0).schedule(p, seed)
        end = GeneticScheduler().schedule(p, seed)
        assert end.fitness >= start.fitness
        better += end.fitness > start.fitness + 1e-9
    assert better >= 5


def test_uneven_days_score_lower():
    p = simple()
    even = [[Visit(600, 660, 1)], [Visit(600, 660, 2)]]
    uneven = [[Visit(600, 660, 1), Visit(690, 750, 2)], []]
    assert fitness(p, even) > fitness(p, uneven)


def test_annealing_is_repeatable_and_improves_with_more_steps():
    better = 0
    for seed in range(10):
        p = random_problem(seed)
        assert AnnealingScheduler(50).schedule(p, seed) == AnnealingScheduler(50).schedule(p, seed)
        short, full = AnnealingScheduler(1).schedule(p, seed), AnnealingScheduler().schedule(p, seed)
        better += full.fitness > short.fitness + 1e-9
    assert better >= 5


def test_the_app_schedules_with_the_genetic_algorithm():
    assert isinstance(DEFAULT_SCHEDULER(), GeneticScheduler)
