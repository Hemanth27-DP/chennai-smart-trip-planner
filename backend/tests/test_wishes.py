"""Avoid lists, a limit on single rides, and several travellers with their own likes and dislikes."""
from statistics import fmean

import pytest
from sqlalchemy import select

from app.models import POI, Plan
from app.scheduler.base import HOTEL, Leg, Visit, Weights
from app.scheduler.ga import GeneticScheduler, fair_share, fitness, rides
from app.scheduler.paper import PaperScheduler
from app.scheduler.validity import violations
from app.services import checks
from app.services.filtering import take_turns

from .conftest import demo_trip, planned
from .test_edits import get, healthy, pois
from .test_scheduler import random_problem, simple

FAMILY = [{"name": "Priya", "interests": ["temples", "heritage"], "avoid": ["shopping"]},
          {"name": "Arun", "interests": ["beach", "shopping"], "avoid": []},
          {"name": "Meena", "interests": ["museums"], "avoid": ["faith"]}]


# The genetic algorithm ------------------------------------------------------------------------------

def test_one_long_ride_scores_below_even_rides_of_the_same_total():
    p = simple()
    day = [[Visit(600, 660, 1), Visit(750, 780, 2)], []]
    p.legs |= {(HOTEL, 1): Leg(20, 3, 50, ""), (1, 2): Leg(80, 3, 50, ""), (2, HOTEL): Leg(20, 3, 50, "")}
    lumpy, p.weights = fitness(p, day), Weights(short_hops=0)  # 0 is the paper's goal: only the total counts
    lumpy_paper, p.weights = fitness(p, day), Weights()
    p.legs |= {(HOTEL, 1): Leg(40, 3, 50, ""), (1, 2): Leg(40, 3, 50, ""), (2, HOTEL): Leg(40, 3, 50, "")}
    assert fitness(p, day) > lumpy
    p.weights = Weights(short_hops=0)
    assert fitness(p, day) == pytest.approx(lumpy_paper)


def test_single_rides_are_shorter_than_with_the_papers_version():
    ours, paper = [], []
    for seed in range(20):
        p = random_problem(seed)
        for s, out in ((GeneticScheduler(), ours), (PaperScheduler(), paper)):
            schedule = s.schedule(p, seed).schedule
            assert violations(p, schedule) == []
            out.append(max((m for d in schedule for m in rides(p, d)), default=0))
    assert fmean(ours) < fmean(paper)


def test_a_ride_limit_is_never_broken():
    seen = 0
    for seed in range(40):
        p = random_problem(seed)
        p.max_ride = 30
        schedule = GeneticScheduler(generations=10).schedule(p, seed).schedule
        hops = [m for d in schedule for m in rides(p, d)]
        assert all(m <= 30 for m in hops)
        seen += len(hops)
    assert seen > 40


def test_fair_share_prefers_a_plan_with_something_for_everyone():
    p = simple()  # odd places are type b, even ones type a
    p.travellers = (frozenset("a"), frozenset("b"))
    one_sided = [[Visit(600, 660, 2), Visit(690, 750, 4)], []]
    shared = [[Visit(600, 660, 2), Visit(690, 750, 3)], []]
    assert fair_share(p, one_sided) == 0.25 and fair_share(p, shared) == 0.5
    p.travellers = ()
    assert fair_share(p, shared) == 0


def test_the_shortlist_takes_turns():
    ranked = list(simple().places.values())
    first = take_turns(ranked, [{"a"}, {"b"}])[:4]
    assert [x.category for x in first] == ["a", "b", "a", "b"] and len(take_turns(ranked, [{"zoo"}])) == len(ranked)


# Through the API ------------------------------------------------------------------------------------

def test_avoided_places_are_never_planned_or_offered(client, auth, db):
    beach = db.scalar(select(POI.id).filter_by(slug="marina-beach"))
    assert beach
    trip = planned(client, auth, interests=["heritage", "beach"], avoid_categories=["temples", "faith"],
                   avoid_poi_ids=[beach])
    assert trip["avoid_categories"] == ["temples", "faith"] and trip["avoid_poi_ids"] == [beach]
    for s in trip["plans"]:
        plan = get(client, auth, s["id"])
        assert next(c for c in plan["checks"] if c["key"] == "avoid")["ok"]
        offers = [o["poi"] for o in client.get(f"/api/plans/{plan['id']}/places", headers=auth).json()]
        swaps = f"/api/plans/{plan['id']}/items/{pois(plan)[0]['id']}/alternatives"
        offers += [o["poi"] for o in client.get(swaps, headers=auth).json()["options"]]
        assert offers
        for poi in [i["poi"] for i in pois(plan)] + offers:
            assert poi["category"] not in ("temples", "faith") and poi["id"] != beach
        r = client.post(f"/api/plans/{plan['id']}/places", json={"poi_id": beach}, headers=auth)
        assert r.status_code == 409 and "avoid list" in r.json()["detail"]


@pytest.mark.parametrize("city", ["chennai", "ooty"])
def test_no_ride_is_longer_than_the_limit(client, auth, db, city):
    interests = ["heritage", "temples", "beach"] if city == "chennai" else ["viewpoints", "nature", "lakes"]
    trip = planned(client, auth, city=city, interests=interests, budget=60000, max_ride_min=30)
    for s in trip["plans"]:
        plan = get(client, auth, s["id"])
        assert next(c for c in plan["checks"] if c["key"] == "avoid")["ok"] and pois(plan)
        while pois(plan):  # taking out a stop is always possible, even if the ride past it is long
            url = f"/api/plans/{plan['id']}/items/{pois(plan)[len(pois(plan)) // 2]['id']}/rest"
            r = client.post(url, headers=auth)
            assert r.status_code == 200, r.text
            plan = r.json()


def test_the_second_check_notices_unwanted_places_and_rides(client, auth, db):
    trip = planned(client, auth, avoid_categories=["museums"], max_ride_min=60)
    plan = db.get(Plan, trip["plans"][0]["id"])
    kind = next(i.poi.category for i in plan.items if i.type == "poi")
    plan.trip.avoid_categories, plan.trip.max_ride_min = [kind], 5
    found = next(c for c in checks.check(db, plan) if c.key == "avoid")
    assert any("asked to avoid" in x for x in found.problems) and any("over your limit" in x for x in found.problems)


def test_a_plan_for_travellers_with_different_interests(client, auth, db):
    trip = planned(client, auth, budget=40000, travellers=FAMILY, interests=["heritage"])
    assert set(trip["interests"]) == {"temples", "heritage", "beach", "museums"}  # shopping was refused by Priya
    for s in trip["plans"]:
        plan = get(client, auth, s["id"])
        healthy(db, plan)
        kinds = [i["poi"]["category"] for i in pois(plan)]
        assert not set(kinds) & {"shopping", "faith"}
        for share, who in zip(plan["travellers"], FAMILY):
            assert share["name"] == who["name"] and share["stops"] == len(kinds)
            assert share["liked"] == sum(k in who["interests"] for k in kinds)
            assert share["liked"] > 0, f"nothing for {who['name']}"


@pytest.mark.parametrize("changes,says", [
    ({"avoid_categories": ["beach"]}, "like list and your avoid list"),
    ({"avoid_categories": ["casinos"]}, "from the list"),
    ({"avoid_poi_ids": [999999]}, "places to avoid"),
    ({"travellers": FAMILY[:1]}, "at least two"),
    ({"travellers": FAMILY, "group_size": 2}, "no more than your group size"),
    ({"travellers": [FAMILY[0], FAMILY[0]]}, "different name"),
    ({"travellers": [FAMILY[0], {"name": "Arun", "interests": ["shopping"], "avoid": []}]}, "Everything Arun likes"),
    ({"travellers": [FAMILY[0], {"name": "Arun", "interests": ["beach"], "avoid": ["beach"]}]}, "likes and avoids"),
    ({"max_ride_min": 5}, "greater than or equal to 15"),
])
def test_wishes_that_contradict_each_other_are_refused(client, auth, changes, says):
    r = client.post("/api/trips", json=demo_trip(**changes), headers=auth)
    assert r.status_code == 422 and says in r.text


def test_trips_made_before_these_wishes_existed_still_work(client, auth):
    trip = planned(client, auth)
    assert trip["travellers"] == [] and trip["avoid_categories"] == [] and trip["max_ride_min"] is None
    plan = get(client, auth, trip["plans"][0]["id"])
    assert plan["travellers"] == [] and "avoid" not in [c["key"] for c in plan["checks"]]
