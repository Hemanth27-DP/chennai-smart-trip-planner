import json
import shutil
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app import clock
from app.models import City, Plan, TransportOption
from app.services.planner import check_plan
from app.services.seeding import DATA, seed_city

from .conftest import TZ, demo_trip, planned, signup


def test_acceptance_demo(client, auth, db):
    trip = planned(client, auth)
    assert trip["feasibility"]["feasible"] and trip["feasibility"]["warnings"] == []
    plans = {p["transport_mode"]: p for p in trip["plans"]}
    assert set(plans) == {"train", "flight"}
    assert plans["train"]["within_budget"] and plans["train"]["places"]
    assert not plans["flight"]["within_budget"]
    for p in plans.values():
        assert [g["key"] for g in p["costs"]] == ["out", "to_hotel", "hotel", "entry", "local", "to_station", "back"]
        assert [g["key"] for g in p["costs"] if g["is_estimate"]] == ["to_hotel", "local", "to_station"]
        assert sum(g["amount"] for g in p["costs"]) == pytest.approx(p["total_cost"])
        assert p["remaining"] == 15000 - p["total_cost"]
        assert check_plan(db, db.get(Plan, p["id"])) == []
        full = client.get(f"/api/plans/{p['id']}", headers=auth).json()
        assert all(i["is_estimate"] == (i["type"] == "transfer") for i in full["items"])
        assert [c["key"] for c in full["checks"]] == ["open", "length", "travel", "order", "budget"]
        assert {c["key"] for c in full["checks"] if not c["ok"]} == (set() if p["within_budget"] else {"budget"})
        times = [(i["start"], i["end"]) for i in full["items"]]
        assert all(a[1] <= b[0] for a, b in zip(times, times[1:])), "items overlap"


def test_a_low_budget_is_refused_with_the_minimum(client, auth):
    trip = client.post("/api/trips", json=demo_trip(budget=3000), headers=auth).json()
    f = trip["feasibility"]
    assert not f["feasible"] and f["possible"] and f["minimum"] == f["intercity"] + f["hotel"] + f["local"] > 3000
    assert client.post(f"/api/trips/{trip['id']}/plans", headers=auth).status_code == 409
    # paying exactly the minimum is allowed
    exact = demo_trip(budget=f["minimum"])
    assert client.put(f"/api/trips/{trip['id']}", json=exact, headers=auth).json()["feasibility"]["feasible"]


@pytest.mark.parametrize("origin", ["Mumbai", "Bengaluru", "Hyderabad", "Coimbatore", "Delhi"])
@pytest.mark.parametrize("shape", [
    {"nights": 3, "group_size": 1, "budget": 60000, "interests": ["museums", "nature", "shopping"]},
    {"nights": 1, "group_size": 5, "budget": 40000, "interests": ["temples"], "depart_time": "18:00"},
    {"nights": 6, "group_size": 12, "budget": 150000, "interests": ["heritage", "nature", "beach", "museums"]},
])
def test_every_stored_plan_is_valid(client, auth, db, origin, shape):
    shape = dict(shape)
    leave = clock.today_in(TZ) + timedelta(days=20)
    shape["return_date"] = str(leave + timedelta(days=shape.pop("nights")))
    trip = client.post("/api/trips", json=demo_trip(origin=origin, depart_date=str(leave), **shape), headers=auth).json()
    if not trip["feasibility"]["feasible"]:
        assert client.post(f"/api/trips/{trip['id']}/plans", headers=auth).status_code == 409
        return
    trip = client.post(f"/api/trips/{trip['id']}/plans", headers=auth).json()
    assert trip["plans"]
    for p in trip["plans"]:
        plan = db.get(Plan, p["id"])
        assert check_plan(db, plan) == []
        assert plan.hotel is None or plan.rooms * plan.hotel.room_capacity >= shape["group_size"]
        items = plan.items
        assert all(a.end <= b.start for a, b in zip(items, items[1:]))


def test_day_trip_needs_no_hotel(client, auth):
    d = str(clock.today_in(TZ) + timedelta(days=9))
    trip = planned(client, auth, origin="Bengaluru", depart_date=d, return_date=d, depart_time="06:30", budget=20000)
    flight = next(p for p in trip["plans"] if p["transport_mode"] == "flight")
    assert flight["nights"] == 0 and flight["hotel"] is None and flight["places"]


def test_short_notice_warns_and_past_dates_fail(client, auth, monkeypatch):
    monkeypatch.setattr(clock, "now_in", lambda tz: datetime(2027, 1, 10, 9))
    near = demo_trip(depart_date="2027-01-13", return_date="2027-01-16")
    assert client.post("/api/trips", json=near, headers=auth).json()["feasibility"]["warnings"]
    for bad in ({"depart_date": "2027-01-10", "return_date": "2027-01-12"},
                {"depart_date": "2027-02-01", "return_date": "2027-01-30"},
                {"depart_date": "2027-02-01", "return_date": "2027-02-09"}, {"interests": ["golf"]},
                {"origin": "Paris"}, {"city": "atlantis"}, {"group_size": 0}, {"must_see_poi_ids": [999]}):
        assert client.post("/api/trips", json=demo_trip(**bad), headers=auth).status_code == 422, bad


def test_must_see_is_included(client, auth):
    beach = next(p for p in client.get("/api/places?interest=beach").json() if p["name"] == "Thiruvanmiyur Beach")
    trip = planned(client, auth, must_see_poi_ids=[beach["id"]])
    assert beach["id"] in [x["id"] for x in trip["plans"][0]["places"]]


def test_trips_are_private(client, auth):
    trip = planned(client, auth)
    other = signup(client, "other@example.com")
    assert client.get(f"/api/trips/{trip['id']}", headers=other).status_code == 404
    assert client.get(f"/api/plans/{trip['plans'][0]['id']}", headers=other).status_code == 404
    assert client.get("/api/trips", headers=other).json() == []
    assert client.get("/api/trips").status_code == 401


def test_accounts(client, auth):
    assert client.get("/api/auth/me", headers=auth).json()["email"] == "asha@example.com"
    again = {"name": "X", "email": "ASHA@example.com", "password": "another one"}
    assert client.post("/api/auth/signup", json=again).status_code == 409
    login = {"email": "asha@example.com", "password": "correct horse"}
    assert client.post("/api/auth/login", json=login).status_code == 200
    assert client.post("/api/auth/login", json=login | {"password": "wrong"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_adding_a_city_is_only_data(client, auth, db, tmp_path):
    folder = tmp_path / "twin"
    shutil.copytree(DATA / "chennai", folder)
    city = json.loads((folder / "city.json").read_text())
    (folder / "city.json").write_text(json.dumps(city | {"name": "Twin"}))
    pois = json.loads((folder / "pois.json").read_text())
    for p in pois["pois"]:
        p["slug"] = "twin-" + p["slug"]
    (folder / "pois.json").write_text(json.dumps(pois))
    seed_city(db, folder)
    db.commit()
    assert db.scalar(select(City).filter_by(slug="twin")) and db.scalar(select(TransportOption.id).limit(1))
    trip = planned(client, auth, city="twin")
    assert trip["city_name"] == "Twin" and trip["plans"][0]["places"]
