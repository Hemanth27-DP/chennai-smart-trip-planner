from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from app import clock
from app.models import Reminder
from app.services.booking import DeepLinkBuilder, link_builder
from scripts import send_reminders

from .conftest import TZ, planned, signup


@pytest.fixture
def trip(client, auth):
    return planned(client, auth)


def by_mode(trip, mode):
    return next(p["id"] for p in trip["plans"] if p["transport_mode"] == mode)


def confirm(client, auth, plan_id):
    return client.post(f"/api/plans/{plan_id}/confirm", headers=auth)


def test_flight_checklist_links_are_prefilled(client, auth, trip):
    steps = {s["kind"]: s for s in confirm(client, auth, by_mode(trip, "flight")).json()["steps"]}
    assert list(steps) == ["outbound", "return", "hotel"] and not any(s["done"] for s in steps.values())
    q = parse_qs(urlparse(steps["outbound"]["deep_link"]).query)["q"][0]
    assert "from BOM to MAA" in q and trip["depart_date"] in q
    q = parse_qs(urlparse(steps["return"]["deep_link"]).query)["q"][0]
    assert "from MAA to BOM" in q and trip["return_date"] in q
    q = parse_qs(urlparse(steps["hotel"]["deep_link"]).query)
    assert q["checkin"] == [trip["depart_date"]] and q["checkout"] == [trip["return_date"]]
    assert q["group_adults"] == ["3"] and q["ss"][0].endswith(", Chennai")


def test_train_link_opens_the_search_page_with_details_to_copy(client, auth, trip):
    steps = confirm(client, auth, by_mode(trip, "train")).json()["steps"]
    assert steps[0]["vendor"] == "IRCTC" and not steps[0]["prefilled"]
    assert steps[0]["deep_link"] == "https://www.irctc.co.in/nget/train-search"
    details = {d["label"]: d["value"] for d in steps[0]["details"]}
    assert details["From"].startswith("Mumbai") and details["To"] == "Chennai (MAS)" and details["Passengers"] == "3"
    # the train arrives a day later, so the hotel starts a day later
    q = parse_qs(urlparse(steps[2]["deep_link"]).query)
    assert q["checkin"] == [str(date.fromisoformat(trip["depart_date"]) + timedelta(days=1))]


def test_link_values_are_encoded_and_missing_values_fall_back():
    b = DeepLinkBuilder({"x": {"name": "X", "template": "https://x.test/?a={a}", "fallback": "https://x.test/"},
                         "default": {"name": "D", "template": None, "fallback": "https://d.test/"}})
    assert b.build("x", {"a": "T. Nagar & Co/#?=é"})[1] == "https://x.test/?a=T.%20Nagar%20%26%20Co%2F%23%3F%3D%C3%A9"
    assert b.build("x", {"a": ""}) == ("X", "https://x.test/", False)
    assert b.build("ferry", {}) == ("D", "https://d.test/", False)
    for name, v in link_builder().vendors.items():
        if name != "_note":
            assert v["fallback"].startswith("https://") and v["verified"] is False


def test_confirming_locks_the_trip(client, auth, trip):
    train, flight = by_mode(trip, "train"), by_mode(trip, "flight")
    assert client.get(f"/api/trips/{trip['id']}/booking", headers=auth).status_code == 409
    first = confirm(client, auth, train).json()
    assert first["trip"]["status"] == "confirmed" and first["trip"]["confirmed_plan_id"] == train
    assert confirm(client, auth, train).json() == first
    assert confirm(client, auth, flight).status_code == 409
    assert client.get(f"/api/trips/{trip['id']}/booking", headers=auth).json() == first
    item = next(i["id"] for i in client.get(f"/api/plans/{train}", headers=auth).json()["items"] if i["type"] == "poi")
    assert client.get(f"/api/plans/{train}/items/{item}/alternatives", headers=auth).status_code == 409
    assert client.post(f"/api/plans/{train}/items/{item}/rest", headers=auth).status_code == 409
    assert client.get(f"/api/plans/{train}/transport?direction=return", headers=auth).status_code == 409
    assert client.post(f"/api/trips/{trip['id']}/plans", headers=auth).status_code == 409


def test_a_chosen_plan_can_be_changed_after_all(client, auth, trip):
    train, flight = by_mode(trip, "train"), by_mode(trip, "flight")
    booking = confirm(client, auth, train).json()
    for s in booking["steps"]:
        assert not client.get("/api/trips", headers=auth).json()[0]["booked"]
        client.patch(f"/api/booking-steps/{s['id']}", json={"done": True}, headers=auth)
    assert client.get("/api/trips", headers=auth).json()[0]["booked"]
    assert client.post(f"/api/trips/{trip['id']}/reopen", headers=signup(client, "b@example.com")).status_code == 404
    back = client.post(f"/api/trips/{trip['id']}/reopen", headers=auth).json()
    assert (back["status"], back["confirmed_plan_id"], back["booked"]) == ("draft", None, False)
    item = next(i["id"] for i in client.get(f"/api/plans/{train}", headers=auth).json()["items"] if i["type"] == "poi")
    assert client.post(f"/api/plans/{train}/items/{item}/rest", headers=auth).status_code == 200
    again = confirm(client, auth, flight).json()
    assert again["trip"]["confirmed_plan_id"] == flight and not any(s["done"] for s in again["steps"])


def test_ticking_steps(client, auth, trip):
    step = confirm(client, auth, by_mode(trip, "train")).json()["steps"][0]
    url = f"/api/booking-steps/{step['id']}"
    assert client.patch(url, json={"done": True}, headers=auth).json()["done"]
    assert client.get(f"/api/trips/{trip['id']}/booking", headers=auth).json()["steps"][0]["done"]
    assert not client.patch(url, json={"done": False}, headers=auth).json()["done"]
    other = signup(client, "other@example.com")
    assert client.patch(url, json={"done": True}, headers=other).status_code == 404
    assert client.get(f"/api/trips/{trip['id']}/booking", headers=other).status_code == 404
    assert confirm(client, other, by_mode(trip, "train")).status_code == 404


def test_day_trip_has_no_hotel_step(client, auth):
    d = str(clock.today_in(TZ) + timedelta(days=9))
    t = planned(client, auth, origin="Bengaluru", depart_date=d, return_date=d, depart_time="06:30", budget=20000)
    booking = confirm(client, auth, by_mode(t, "flight")).json()
    assert [s["kind"] for s in booking["steps"]] == ["outbound", "return"]


def _on(monkeypatch, day: str, offset: int = 0):
    when = datetime.combine(date.fromisoformat(day) + timedelta(days=offset), datetime.min.time().replace(hour=1))
    monkeypatch.setattr(clock, "now_in", lambda tz: when)


def test_reminders_appear_on_the_right_day_only(client, auth, trip, monkeypatch):
    confirm(client, auth, by_mode(trip, "train"))  # leaves on day 0, arrives on day 1

    def kinds(offset, headers=auth):
        _on(monkeypatch, trip["depart_date"], offset)
        return [r["kind"] for r in client.get("/api/reminders", headers=headers).json()]
    assert [kinds(n) for n in (-2, -1, 0, 1, 2)] == [[], ["trip_tomorrow"], [], ["check_in_today"], []]
    other = signup(client, "other@example.com")
    assert kinds(-1, other) == []
    _on(monkeypatch, trip["depart_date"], -1)
    rid = client.get("/api/reminders", headers=auth).json()[0]["id"]
    assert client.post(f"/api/reminders/{rid}/dismiss", headers=other).status_code == 404
    assert client.post(f"/api/reminders/{rid}/dismiss", headers=auth).status_code == 204
    assert kinds(-1) == []


def test_trip_completes_after_the_group_is_home(client, auth, trip, monkeypatch):
    confirm(client, auth, by_mode(trip, "train"))
    _on(monkeypatch, trip["return_date"], 3)
    assert client.get("/api/trips", headers=auth).json()[0]["status"] == "completed"


def test_emails_are_off_by_default_and_sent_once(client, auth, trip, db, monkeypatch, capsys):
    assert send_reminders.main() == 0 and "off" in capsys.readouterr().out
    confirm(client, auth, by_mode(trip, "train"))
    sent = []

    class Smtp:
        def send_message(self, m):
            sent.append(m)
    _on(monkeypatch, trip["depart_date"], -1)
    assert send_reminders.send_due(db, Smtp(), "app@example.com") == 1
    assert send_reminders.send_due(db, Smtp(), "app@example.com") == 0
    assert sent[0]["To"] == "asha@example.com" and "tomorrow" in sent[0]["Subject"]
    assert db.query(Reminder).filter(Reminder.emailed_at.is_not(None)).count() == 1
