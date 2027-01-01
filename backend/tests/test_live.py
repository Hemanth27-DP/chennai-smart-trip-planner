"""Running late and skipping a stop, on every plan and at many moments of the trip."""
from datetime import datetime, timedelta

import pytest

from app import clock
from app.models import Plan
from app.services.planner import check_plan

from .conftest import TZ, planned, signup
from .test_edits import get, healthy, pois


@pytest.fixture
def plan(client, auth):
    trip = planned(client, auth, budget=40000)
    return get(client, auth, next(p["id"] for p in trip["plans"] if p["transport_mode"] == "train"))


def when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def replan(client, auth, plan, code=200, **body):
    r = client.post(f"/api/plans/{plan['id']}/replan", json=body, headers=auth)
    assert r.status_code == code, r.text
    return r.json()


@pytest.fixture
def travel(monkeypatch):
    """Set the time in the city."""
    def to(moment: datetime) -> None:
        monkeypatch.setattr(clock, "now_in", lambda tz: moment)
    return to


def busiest(plan) -> list[dict]:
    days = {}
    for i in pois(plan):
        days.setdefault(i["day"], []).append(i)
    return max(days.values(), key=len)


def ordered(items) -> None:
    for a, b in zip(items, items[1:]):
        assert a["end"] <= b["start"], (a["label"], b["label"])


def test_practice_at_every_hour_never_breaks_the_day(client, auth, plan):
    today = client.get(f"/api/plans/{plan['id']}/today", headers=auth).json()
    assert today["phase"] == "before" and today["practice"]
    at, last, tried, changed = when(today["first"]) + timedelta(minutes=7), when(today["last"]), 0, 0
    before = get(client, auth, plan["id"])
    while at < last:
        now = client.get(f"/api/plans/{plan['id']}/today", params={"at": at.isoformat()}, headers=auth).json()
        tries = [{"kind": "late", "minutes": m} for m in (30, 120)]
        tries += [{"kind": "skip", "item_id": now["ahead"][0]["id"]}] if now["ahead"] else []
        for body in tries:
            r = replan(client, auth, plan, at=at.isoformat(), **body)
            ordered(r["items"])
            assert r["practice"] and not r["saved"]
            past = [i["label"] for i in r["items"] if i["type"] == "poi" and i["state"] == "past"]
            planned_past = [i["label"] for i in pois(plan) if i["day"] == r["day"] and when(i["start"]) <= at]
            assert past == planned_past
            late = timedelta(minutes=body.get("minutes", 0))
            assert all(when(i["start"]) >= at for i in r["items"] if i["type"] == "poi" and i["state"] != "past")
            if late and not r["unchanged"]:
                first = next((i for i in r["items"] if i["type"] == "poi" and i["state"] != "past"), None)
                assert first is None or when(first["start"]) >= at
                assert r["moved"] or r["dropped"] or r["added"]
            if body["kind"] == "skip":
                assert now["ahead"][0]["label"] not in [i["label"] for i in r["items"]]
            tried, changed = tried + 1, changed + (not r["unchanged"])
        at += timedelta(hours=2)
    assert tried > 20 and changed > 5
    assert get(client, auth, plan["id"]) == before  # practice saves nothing


def test_running_late_on_the_day_is_previewed_then_saved(client, auth, db, plan, travel):
    client.post(f"/api/plans/{plan['id']}/confirm", headers=auth)
    day = busiest(plan)
    travel(when(day[0]["end"]) - timedelta(minutes=5))
    today = client.get(f"/api/plans/{plan['id']}/today", headers=auth).json()
    assert today["phase"] == "during" and not today["practice"] and today["here"] == day[0]["label"]
    assert [i["label"] for i in today["ahead"]] == [i["label"] for i in day[1:]]
    seen = replan(client, auth, plan, kind="late", minutes=90)
    assert not seen["unchanged"] and not seen["saved"]
    assert get(client, auth, plan["id"])["items"] == plan["items"]
    saved = replan(client, auth, plan, kind="late", minutes=90, at=seen["now"], save=True)
    assert saved["saved"] and saved["items"] == seen["items"]
    after = get(client, auth, plan["id"])
    healthy(db, after)
    assert after["trip_status"] == "confirmed"
    assert after["total_cost"] - plan["total_cost"] == pytest.approx(seen["cost_change"])
    assert after["changes"][0]["text"].startswith("Running 90 min late")
    others = [i["label"] for i in pois(plan) if i["day"] != day[0]["day"]]
    assert [i["label"] for i in pois(after) if i["day"] != day[0]["day"]] == others
    first = next(i for i in pois(after) if i["day"] == day[0]["day"] and i["start"] > day[0]["start"])
    assert when(first["start"]) >= when(day[0]["end"]) + timedelta(minutes=90)


def test_a_skipped_stop_does_not_come_back(client, auth, db, plan, travel):
    client.post(f"/api/plans/{plan['id']}/confirm", headers=auth)
    day = busiest(plan)
    travel(when(day[0]["start"]) + timedelta(minutes=10))
    seen = replan(client, auth, plan, kind="skip", item_id=day[1]["id"])
    replan(client, auth, plan, kind="skip", item_id=day[1]["id"], at=seen["now"], save=True)
    after = get(client, auth, plan["id"])
    healthy(db, after)
    assert day[1]["label"] not in [i["label"] for i in pois(after)]
    later = [i["label"] for i in day[2:]]
    assert set(later) <= {i["label"] for i in pois(after)}
    left = [i for i in pois(after) if i["day"] == day[0]["day"] and when(i["start"]) > when(seen["now"])]
    if left:
        again = replan(client, auth, plan, kind="skip", item_id=left[0]["id"])
        assert day[1]["label"] not in again["added"]


def test_what_is_refused(client, auth, db, plan, travel):
    url, day = f"/api/plans/{plan['id']}", busiest(plan)
    during = when(day[0]["start"]) + timedelta(minutes=10)
    replan(client, auth, plan, 409, kind="late")  # nothing to do before the trip without a practice time
    replan(client, auth, plan, 422, kind="late", at="2020-01-01T10:00:00")
    replan(client, auth, plan, 422, kind="late", at=during.isoformat() + "+05:30")
    replan(client, auth, plan, 409, kind="late", at=during.isoformat(), save=True)
    replan(client, auth, plan, 422, kind="skip", at=during.isoformat())
    replan(client, auth, plan, 409, kind="skip", at=during.isoformat(), item_id=day[0]["id"])  # already there
    other = signup(client, "other@example.com")
    assert client.get(f"{url}/today", headers=other).status_code == 404
    assert client.post(f"{url}/replan", json={"kind": "late"}, headers=other).status_code == 404
    client.post(f"{url}/confirm", headers=auth)
    travel(during)
    replan(client, auth, plan, 422, kind="late", save=True)
    replan(client, auth, plan, 409, kind="late", save=True, at=(during - timedelta(hours=1)).isoformat())
    travel(when(plan["inbound"]["departs"]) + timedelta(minutes=5))
    assert client.get(f"{url}/today", headers=auth).json()["phase"] == "after"
    replan(client, auth, plan, 409, kind="late")


def test_being_very_late_on_the_last_day_warns_about_the_ride_home(client, auth, plan):
    last = when(plan["inbound"]["departs"])
    seen = replan(client, auth, plan, kind="late", minutes=240, at=(last - timedelta(hours=3)).isoformat())
    assert "ride home" in seen["warning"]


def test_every_city_can_be_replanned(client, auth, db, travel):
    for city, interests in (("madurai", ["temples", "heritage"]), ("ooty", ["viewpoints", "nature"])):
        trip = planned(client, auth, city=city, origin="Bengaluru", interests=interests, budget=50000)
        p = get(client, auth, trip["plans"][0]["id"])
        client.post(f"/api/plans/{p['id']}/confirm", headers=auth)
        day = busiest(p)
        real = clock.now_in(TZ)
        travel(when(day[0]["start"]) + timedelta(minutes=5))
        seen = replan(client, auth, p, kind="late", minutes=60)
        replan(client, auth, p, kind="late", minutes=60, at=seen["now"], save=True)
        db.expire_all()
        assert check_plan(db, db.get(Plan, p["id"])) == []
        travel(real)
