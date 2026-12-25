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
            assert bool(r["options"]) != bool(r["reason"])
            if not r["options"]:
                continue
            offered += 1
            pick, before = r["options"][(n * 5) % len(r["options"])], plan
            assert pick["matches"] == (pick["poi"]["category"] in trip["interests"])
            plan = client.post(f"{url}/swap", json={"poi_id": pick["poi"]["id"]}, headers=auth).json()
            healthy(db, plan)
            new = next(i for i in pois(plan) if i["poi"]["id"] == pick["poi"]["id"])
            assert (new["start"], new["end"]) == (pick["start"], pick["end"])
            assert plan["total_cost"] - before["total_cost"] == pytest.approx(pick["cost_change"])
            assert pick["over_budget"] == (not plan["within_budget"])
    assert offered == n + 1 or offered >= 5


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
                    assert after["nights"] == now["nights"] and after["edited"]
                    names = {i["label"] for i in pois(after)}
                    assert {i["label"] for i in pois(before)} - names == set(now["drops"])
                    if after["outbound"]["mode"] == after["inbound"]["mode"]:
                        assert after["transport_mode"] == after["inbound"]["mode"]
                else:
                    refused += 1
                    assert after["total_cost"] == before["total_cost"]
    assert taken > refused


def test_transport_from_another_city_is_refused(client, auth, db, plan):
    other = db.scalar(select(TransportOption.id).where(TransportOption.origin == "Delhi"))
    r = client.post(f"/api/plans/{plan['id']}/transport", json={"direction": "outbound", "option_id": other}, headers=auth)
    assert r.status_code == 404


@pytest.mark.parametrize("city,origin,budget", [("chennai", "Bengaluru", 30000), ("madurai", "Chennai", 25000),
                                                ("ooty", "Delhi", 70000)])
def test_changing_the_kind_of_transport_changes_the_plan_and_the_price(client, auth, db, city, origin, budget):
    interests = ["heritage", "lakes"] if city == "ooty" else ["heritage", "temples", "museums"]
    trip = planned(client, auth, city=city, origin=origin, budget=budget, interests=interests)
    plan = get(client, auth, trip["plans"][0]["id"])
    url = f"/api/plans/{plan['id']}"
    for mode in [c["mode"] for c in client.get(f"{url}/modes", headers=auth).json()] + [plan["transport_mode"]]:
        offer = next(c for c in client.get(f"{url}/modes", headers=auth).json() if c["mode"] == mode)
        if offer["selected"]:
            continue
        r = client.post(f"{url}/mode", json={"mode": mode}, headers=auth)
        assert r.status_code == (409 if offer["reason"] else 200), r.text
        if offer["reason"]:
            continue
        after = r.json()
        healthy(db, after)
        assert after["transport_mode"] == after["outbound"]["mode"] == after["inbound"]["mode"] == mode
        assert after["total_cost"] - plan["total_cost"] == pytest.approx(offer["cost_change"]) and offer["cost_change"]
        assert after["total_cost"] == offer["total"] and len(pois(after)) == offer["places"]
        plan = after
    assert client.post(f"{url}/mode", json={"mode": "boat"}, headers=auth).status_code == 409


def test_every_hotel_can_be_chosen_at_the_price_shown(client, auth, db, plan):
    url, tiers = f"/api/plans/{plan['id']}", set()
    for hotel in [h["hotel"]["id"] for h in client.get(f"{url}/hotels", headers=auth).json()]:
        offer = next(h for h in client.get(f"{url}/hotels", headers=auth).json() if h["hotel"]["id"] == hotel)
        after = client.post(f"{url}/hotel", json={"hotel_id": hotel}, headers=auth).json()
        healthy(db, after)
        assert after["hotel"]["id"] == hotel and after["rooms"] == offer["rooms"]
        assert after["total_cost"] - plan["total_cost"] == pytest.approx(offer["cost_change"])
        tiers.add(after["hotel"]["tier"])
        plan = after
    assert tiers == {"budget", "mid", "premium"}
    assert client.post(f"{url}/hotel", json={"hotel_id": 9999}, headers=auth).status_code == 404


def test_places_can_be_added_at_the_price_shown(client, auth, db, plan):
    url, added = f"/api/plans/{plan['id']}/places", 0
    offers = client.get(url, headers=auth).json()
    used = {i["poi"]["id"] for i in pois(plan)}
    assert offers and not used & {o["poi"]["id"] for o in offers}
    for poi in [o["poi"]["id"] for o in offers][::6]:
        offer = next(o for o in client.get(url, headers=auth).json() if o["poi"]["id"] == poi)
        r = client.post(url, json={"poi_id": poi}, headers=auth)
        assert r.status_code == 200 or offer["day"] is None
        if r.status_code != 200:
            continue
        after = r.json()
        healthy(db, after)
        assert {i["poi"]["id"] for i in pois(after)} == {i["poi"]["id"] for i in pois(plan)} | {poi}
        if offer["day"]:
            assert after["total_cost"] - plan["total_cost"] == pytest.approx(offer["cost_change"])
            assert next(i["day"] for i in pois(after) if i["poi"]["id"] == poi) == offer["day"]
        added, plan = added + 1, after
    assert added
    assert client.post(url, json={"poi_id": pois(plan)[0]["poi"]["id"]}, headers=auth).status_code == 409
    assert client.post(url, json={"poi_id": 99999}, headers=auth).status_code == 404
