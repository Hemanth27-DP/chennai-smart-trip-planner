"""The independent check has to notice a broken plan, and must not lean on the scheduler it checks."""
import ast
import inspect
from datetime import timedelta

import pytest

from app.models import Plan
from app.services import checks

from .conftest import planned


@pytest.fixture
def plan(client, auth, db):
    trip = planned(client, auth, budget=40000)
    return db.get(Plan, next(p["id"] for p in trip["plans"] if p["transport_mode"] == "train"))


def failed(db, plan) -> set[str]:
    return {c.key for c in checks.check(db, plan) if not c.ok}


def visits(plan):
    return [i for i in plan.items if i.type == "poi"]


def test_it_is_independent_of_the_scheduler():
    names = [a.name for n in ast.walk(ast.parse(inspect.getsource(checks))) if isinstance(n, ast.ImportFrom | ast.Import)
             for a in n.names] + [n.module or "" for n in ast.walk(ast.parse(inspect.getsource(checks)))
                                  if isinstance(n, ast.ImportFrom)]
    assert not any("scheduler" in n or "planner" in n for n in names)


def test_a_new_plan_passes(db, plan):
    assert visits(plan) and failed(db, plan) == set()


def test_each_rule_is_noticed_when_broken(db, plan):
    v = visits(plan)[0]
    hours = v.poi.opening_hours
    v.poi.opening_hours = {d: [] for d in hours}
    assert failed(db, plan) == {"open"}
    v.poi.opening_hours = hours

    longest = v.poi.visit_max
    v.poi.visit_max = 5
    assert failed(db, plan) == {"length"}
    v.poi.visit_max = longest

    a, b = next((a, b) for a, b in zip(visits(plan), visits(plan)[1:]) if a.day == b.day)
    start = b.start
    b.start = a.end + timedelta(minutes=1)
    assert "travel" in failed(db, plan)
    b.start = start

    twin = b.poi_id
    b.poi_id = a.poi_id
    assert "order" in failed(db, plan)
    b.poi_id = twin

    plan.trip.budget = plan.total_cost - 1
    assert failed(db, plan) == {"budget"}


def test_a_broken_plan_is_never_saved(db, plan):
    checks.require_sound(db, plan)
    visits(plan)[0].poi.visit_max = 5
    with pytest.raises(RuntimeError, match="outside its usual"):
        checks.require_sound(db, plan)
