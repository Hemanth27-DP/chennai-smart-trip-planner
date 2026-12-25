import pytest
from sqlalchemy import select

from app.models import Plan, TransportOption
from app.services.planner import check_plan

from .conftest import planned, signup


@pytest.fixture
def plan(client, auth):
    return get(client, auth, planned(client, auth)["plans"][0]["id"])


def get(client, auth, plan_id):
    return client.get(f"/api/plans/{plan_id}", headers=auth).json()


def pois(plan):
    return [i for i in plan["items"] if i["type"] == "poi"]


def rests(plan):
    return [i for i in plan["items"] if i["type"] == "rest" and not i["is_lunch"]]


def healthy(db, plan):
    db.expire_all()
    row = db.get(Plan, plan["id"])
    assert check_plan(db, row) == []
    times = [(i["start"], i["end"]) for i in plan["items"]]
    assert all(a[1] <= b[0] for a, b in zip(times, times[1:])), "items overlap"
    assert sum(i["cost"] for i in plan["items"]) == pytest.approx(plan["total_cost"])
    ids = [i["poi"]["id"] for i in pois(plan)]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("changes", [
    {}, {"origin": "Bengaluru", "interests": ["museums", "nature", "shopping"], "budget": 30000},
    {"origin": "Hyderabad", "group_size": 5, "budget": 25000}, {"budget": 8200},
])
def test_every_offer_can_be_taken_and_stays_valid(client, auth, db, changes):
    trip, offered = planned(client, auth, **changes), 0
    for summary in trip["plans"]:
        plan = get(client, auth, summary["id"])
        for n in range(len(pois(plan))):
            item = pois(plan)[n]
            url = f"/api/plans/{plan['id']}/items/{item['id']}"
            r = client.get(f"{url}/alternatives", headers=auth).json()
            assert len(r["options"]) <= 3 and bool(r["options"]) != bool(r["reason"])
            assert r["options"] == sorted(r["options"], key=lambda o: o["travel_minutes"])
            if not r["options"]:
                continue
            offered += 1
            pick, before = r["options"][-1], plan
            assert pick["poi"]["category"] in trip["interests"]
            plan = client.post(f"{url}/swap", json={"poi_id": pick["poi"]["id"]}, headers=auth).json()
            healthy(db, plan)
            new = pois(plan)[n]
            assert (new["poi"]["id"], new["start"], new["end"]) == (pick["poi"]["id"], pick["start"], pick["end"])
            assert plan["total_cost"] - before["total_cost"] == pytest.approx(pick["cost_change"])
            assert plan["total_cost"] <= max(plan["budget"], before["total_cost"])
    assert offered


def test_rest_then_swap_back(client, auth, db, plan):
    old = pois(plan)[1]
    url = f"/api/plans/{plan['id']}/items"
    rested = client.post(f"{url}/{old['id']}/rest", headers=auth).json()
    healthy(db, rested)
    assert len(pois(rested)) == len(pois(plan)) - 1 and rested["total_cost"] <= plan["total_cost"]
    rest = rests(rested)[0]
    assert rest["cost"] == 0 and old["start"] <= rest["start"] < rest["end"] <= old["end"]
    back = client.post(f"{url}/{rest['id']}/swap", json={"poi_id": old["poi"]["id"]}, headers=auth)
    assert back.status_code == 200, back.text
    healthy(db, back.json())
    assert rests(back.json()) == [] and old["poi"]["id"] in [i["poi"]["id"] for i in pois(back.json())]


def test_every_stop_can_become_rest(client, auth, db, plan):
    while pois(plan):
        plan = client.post(f"/api/plans/{plan['id']}/items/{pois(plan)[0]['id']}/rest", headers=auth).json()
        healthy(db, plan)
    assert [c["amount"] for c in plan["costs"] if c["key"] == "entry"] == [0]
    assert rests(plan)


def test_bad_swaps_are_refused(client, auth, plan):
    url = f"/api/plans/{plan['id']}/items"
    first, second = pois(plan)[:2]
    assert client.post(f"{url}/{first['id']}/swap", json={"poi_id": second["poi"]["id"]}, headers=auth).status_code == 409
    assert client.post(f"{url}/{first['id']}/swap", json={"poi_id": 9999}, headers=auth).status_code == 409
    assert client.get(f"{url}/999999/alternatives", headers=auth).status_code == 404
    for i in plan["items"]:
        if i["is_lunch"] or i["type"] in ("transfer", "hotel", "intercity"):
            assert client.get(f"{url}/{i['id']}/alternatives", headers=auth).status_code == 409
            assert client.post(f"{url}/{i['id']}/rest", headers=auth).status_code == 409


def test_only_the_owner_can_edit(client, auth, plan):
    other = signup(client, "other@example.com")
    item = pois(plan)[0]["id"]
    assert client.get(f"/api/plans/{plan['id']}/items/{item}/alternatives", headers=other).status_code == 404
    assert client.post(f"/api/plans/{plan['id']}/items/{item}/rest", headers=other).status_code == 404
    assert client.get(f"/api/plans/{plan['id']}/transport?direction=outbound", headers=other).status_code == 404


@pytest.mark.parametrize("origin,budget", [("Mumbai", 15000), ("Bengaluru", 40000), ("Coimbatore", 40000)])
def test_transport_swaps_match_what_was_offered(client, auth, db, origin, budget):
    trip, taken, refused = planned(client, auth, origin=origin, budget=budget), 0, 0
    for summary in trip["plans"]:
        for direction in ("outbound", "return"):
            url = f"/api/plans/{summary['id']}/transport"
            for choice in client.get(f"{url}?direction={direction}", headers=auth).json():
                before = get(client, auth, summary["id"])
                now = next(c for c in client.get(f"{url}?direction={direction}", headers=auth).json()
                           if c["option"]["id"] == choice["option"]["id"])
                assert now["fits"] == (now["reason"] is None)
                body = {"direction": direction, "option_id": choice["option"]["id"]}
                r = client.post(url, json=body, headers=auth)
                assert r.status_code == (200 if now["fits"] else 409), r.text
                after = get(client, auth, summary["id"])
                healthy(db, after)
                if now["fits"]:
                    taken += 1
                    assert after["total_cost"] - before["total_cost"] == pytest.approx(now["cost_change"])
                    assert after["within_budget"] == (after["total_cost"] <= budget)
                    assert after["nights"] == before["nights"]
                    if after["outbound"]["mode"] == after["inbound"]["mode"]:
                        assert after["transport_mode"] == after["inbound"]["mode"]
                else:
                    refused += 1
                    assert after["total_cost"] == before["total_cost"]
    assert taken and refused


def test_transport_from_another_city_is_refused(client, auth, db, plan):
    other = db.scalar(select(TransportOption.id).where(TransportOption.origin == "Delhi"))
    r = client.post(f"/api/plans/{plan['id']}/transport", json={"direction": "outbound", "option_id": other}, headers=auth)
    assert r.status_code == 404
