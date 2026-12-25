"""Checks on the data files of every city, and a plan for each."""
import json
from datetime import timedelta

import pytest

from app import clock
from app.models import Plan
from app.services.planner import check_plan
from app.services.seeding import DATA
from app.services.tiers import tier_of
from scripts import check_data

from .conftest import TZ, planned

CITIES = sorted(f.parent.name for f in DATA.glob("*/city.json"))
STATES = {o["state"] for o in json.loads((DATA.parent / "india" / "origins.json").read_text("utf-8"))["origins"]}


def read(slug, name):
    return json.loads((DATA / slug / f"{name}.json").read_text("utf-8"))


def test_every_state_and_union_territory_can_reach_every_city(client):
    assert len(STATES) == 36 and len(CITIES) == 10
    cities = client.get("/api/meta").json()["cities"]
    assert [c["name"] for c in cities][0] == "Chennai"
    for c in cities:
        assert {o["state"] for o in c["origins"]} == STATES, c["name"]
        assert c["place_count"] >= 20 and c["photo_url"] and c["tagline"]


@pytest.mark.parametrize("slug", CITIES)
def test_data_is_complete_and_marked(slug):
    pois, interests = read(slug, "pois")["pois"], {i["slug"] for i in read(slug, "city")["interests"]}
    assert {p["category"]["value"] for p in pois} == interests
    assert read(slug, "city")["cover"] in {p["slug"] for p in pois}
    for p in pois:
        assert p["visit_min"]["value"] <= p["visit_max"]["value"]
        assert bool(p["description_text"]) == bool(p["description_source"])
    hotels = read(slug, "hotels")["hotels"]
    assert {h["tier"] for h in hotels} == {"budget", "mid", "premium"}
    for h in hotels:
        assert h["tier"] == tier_of(h["price_per_night"]) and h["name"].endswith("(sample)")
    for o in read(slug, "transport")["origins"]:
        ways = {(t["mode"], t["direction"]) for t in o["options"]}
        assert all((m, d) in ways for m, _ in ways for d in ("outbound", "return")), o["name"]
        for t in o["options"]:
            assert (t.get("source") == "timetable") == bool(t.get("name"))


@pytest.mark.parametrize("slug", CITIES)
def test_the_data_check_finds_nothing(slug):
    assert check_data.city_problems(DATA / slug) == []


def test_the_data_check_notices_mistakes(monkeypatch):
    wrong = {n: read("madurai", n) for n in ("city", "pois", "hotels", "transport")}
    wrong["pois"]["pois"] = wrong["pois"]["pois"][:19]
    wrong["pois"]["pois"][0]["visit_max"]["value"] = 5
    wrong["hotels"]["hotels"][0]["price_per_night"] = 9000
    services = next(o for o in wrong["transport"]["origins"] if o["name"] == "Bengaluru")["options"]
    for t in services:
        if t["mode"] == "bus":
            t["price_pp"] = 1500
    services[0]["arr"], services[0]["arr_day_offset"] = services[0]["dep"], 0
    monkeypatch.setattr(check_data, "load", lambda path: wrong.get(path.stem) or json.loads(path.read_text("utf-8")))
    found = "\n".join(check_data.city_problems(DATA / "madurai"))
    for part in ("only 19 places", "visit of", "doesn't match its class", "arrives before", "times the train"):
        assert part in found


@pytest.mark.parametrize("slug", CITIES)
def test_every_city_gets_valid_plans(client, auth, db, slug):
    leave = clock.today_in(TZ) + timedelta(days=15)
    interests = [i["slug"] for i in read(slug, "city")["interests"]][:4]
    for origin, group, budget in (("Hyderabad", 2, 60000), ("Guwahati", 4, 150000)):
        trip = planned(client, auth, city=slug, origin=origin, group_size=group, budget=budget, interests=interests,
                       depart_date=str(leave), return_date=str(leave + timedelta(days=5)))
        assert any(p["places"] for p in trip["plans"]), origin
        for p in trip["plans"]:
            assert check_plan(db, db.get(Plan, p["id"])) == []


def quote(client, **changes):
    leave = clock.today_in(TZ) + timedelta(days=15)
    body = {"city": "madurai", "origin": "Pune", "depart_date": str(leave), "return_date": str(leave + timedelta(days=4)),
            "group_size": 2} | changes
    return client.post("/api/quote", json=body)


def test_quote_matches_the_check_made_on_the_trip(client, auth):
    q = quote(client).json()
    assert q["problem"] is None and q["minimum"] == min(m["minimum"] for m in q["modes"] if m["minimum"])
    assert [t["tier"] for t in q["tiers"]] == ["budget", "mid", "premium"]
    assert q["tiers"][0]["minimum"] < q["tiers"][1]["minimum"] < q["tiers"][2]["minimum"]
    for m in q["modes"]:
        assert m["minimum"] is None or m["minimum"] == m["travel"] + m["hotel"] + m["local"]
    leave = clock.today_in(TZ) + timedelta(days=15)
    trip = client.post("/api/trips", headers=auth, json={
        "city": "madurai", "origin": "Pune", "depart_date": str(leave), "return_date": str(leave + timedelta(days=4)),
        "group_size": 2, "budget": 50000, "interests": ["temples"]}).json()
    assert trip["feasibility"]["minimum"] == q["minimum"]
    assert client.get("/api/trips", headers=auth).json()[0]["id"] == trip["id"]


def test_quote_says_what_is_wrong(client):
    today = clock.today_in(TZ)
    assert "future" in quote(client, depart_date=str(today - timedelta(days=1)), return_date=str(today)).json()["problem"]
    assert "7 days" in quote(client, return_date=str(today + timedelta(days=30))).json()["problem"]
    assert quote(client, origin="Paris").status_code == 422
