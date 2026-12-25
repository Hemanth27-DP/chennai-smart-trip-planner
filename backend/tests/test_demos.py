"""The six demos from the brief, run through the API exactly as the pages do."""
from datetime import date, timedelta

from app import clock

from .conftest import TZ, demo_trip, planned


def get(client, auth, path):
    r = client.get(path, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def post(client, auth, path, body=None):
    r = client.post(path, json=body, headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def sound(plan):
    assert [c["key"] for c in plan["checks"] if not c["ok"] and c["key"] != "budget"] == []
    assert abs(sum(i["cost"] for i in plan["items"]) - plan["total_cost"]) < 0.01


def test_a_mumbai_to_chennai(client, auth):
    trip = planned(client, auth)
    assert {p["transport_mode"] for p in trip["plans"]} == {"train", "flight"}
    for p in trip["plans"]:
        plan = get(client, auth, f"/api/plans/{p['id']}")
        sound(plan)
        assert [c["key"] for c in plan["costs"]] == ["out", "to_hotel", "hotel", "entry", "local", "to_station", "back"]
    assert next(p for p in trip["plans"] if p["transport_mode"] == "train")["total_cost"] <= 15000


def test_b_too_little_money(client, auth):
    trip = client.post("/api/trips", json=demo_trip(budget=5000), headers=auth).json()
    f = trip["feasibility"]
    assert not f["feasible"] and f["possible"] and f["shortfall"] == f["minimum"] - 5000 > 0
    assert client.post(f"/api/trips/{trip['id']}/plans", headers=auth).status_code == 409


def test_c_swap_rest_and_later_train(client, auth):
    trip = planned(client, auth, return_time="23:30")
    plan = get(client, auth, f"/api/plans/{next(p for p in trip['plans'] if p['transport_mode'] == 'train')['id']}")
    base = f"/api/plans/{plan['id']}"
    stop = next(i for i in plan["items"] if i["type"] == "poi")
    options = get(client, auth, f"{base}/items/{stop['id']}/alternatives")["options"]
    plan = post(client, auth, f"{base}/items/{stop['id']}/swap", {"poi_id": options[0]["poi"]["id"]})
    sound(plan)
    stop = [i for i in plan["items"] if i["type"] == "poi"][-1]
    plan = post(client, auth, f"{base}/items/{stop['id']}/rest")
    sound(plan)
    assert any(i["type"] == "rest" and not i["is_lunch"] for i in plan["items"])
    # The planner starts with the latest of the cheapest trains, so go earlier first and then later again.
    late = plan["inbound"]["departs"]
    for wanted in (lambda t: t < late, lambda t: t == late):
        offers = get(client, auth, f"{base}/transport?direction=return")
        pick = next(t["option"] for t in offers if t["fits"] and not t["selected"] and wanted(t["option"]["departs"])
                    and t["option"]["mode"] == "train")
        plan = post(client, auth, f"{base}/transport", {"direction": "return", "option_id": pick["id"]})
        sound(plan)
        assert plan["inbound"]["departs"] == pick["departs"]


def test_d_leaving_in_three_days(client, auth):
    leave = clock.today_in(TZ) + timedelta(days=3)
    trip = planned(client, auth, depart_date=str(leave), return_date=str(leave + timedelta(days=2)))
    assert trip["feasibility"]["warnings"] and trip["plans"]


def test_e_overnight_train(client, auth):
    leave = clock.today_in(TZ) + timedelta(days=10)
    trip = planned(client, auth, depart_time="14:00", return_date=str(leave + timedelta(days=3)))
    plan = get(client, auth, f"/api/plans/{next(p for p in trip['plans'] if p['transport_mode'] == 'train')['id']}")
    sound(plan)
    out, back = [i for i in plan["items"] if i["type"] == "intercity"]
    assert date.fromisoformat(out["end"][:10]) > date.fromisoformat(out["start"][:10])
    first = next(i for i in plan["items"] if i["type"] == "poi")
    assert first["start"] >= out["end"]
    hotel = next(i for i in plan["items"] if i["type"] == "hotel")
    nights = (date.fromisoformat(back["start"][:10]) - date.fromisoformat(out["end"][:10])).days
    assert nights >= 1 and hotel["cost"] == plan["hotel"]["price_per_night"] * plan["rooms"] * nights


def test_f_madurai_without_a_flight(client, auth):
    trip = planned(client, auth, city="madurai", origin="Coimbatore", interests=["heritage", "temples"])
    modes = {p["transport_mode"] for p in trip["plans"]}
    assert modes and "flight" not in modes
    for p in trip["plans"]:
        sound(get(client, auth, f"/api/plans/{p['id']}"))
