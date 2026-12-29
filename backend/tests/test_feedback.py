import csv

from scripts.benchmark import measure, summarise
from scripts.datafiles import city_folder
from scripts.export_feedback import export

from .conftest import signup

ANSWER = {"easy": 5, "interests": 4, "realistic": 3, "costs": 5, "reuse": 4, "comment": "  Clear costs.  "}


def test_feedback_is_saved_once_per_person_and_can_be_changed(client, auth):
    assert client.get("/api/feedback").status_code == 401
    assert client.get("/api/feedback", headers=auth).json() is None
    assert client.put("/api/feedback", headers=auth, json=ANSWER).json()["comment"] == "Clear costs."
    client.put("/api/feedback", headers=auth, json=ANSWER | {"easy": 2})
    assert client.get("/api/feedback", headers=auth).json()["easy"] == 2
    assert client.get("/api/feedback", headers=signup(client, "ravi@example.com")).json() is None


def test_ratings_outside_1_to_5_are_refused(client, auth):
    for bad in (0, 6, None, 3.5):
        assert client.put("/api/feedback", headers=auth, json=ANSWER | {"costs": bad}).status_code == 422
    assert client.put("/api/feedback", headers=auth, json=ANSWER | {"comment": "x" * 1001}).status_code == 422


def test_export_names_nobody(client, auth, db, tmp_path):
    client.put("/api/feedback", headers=auth, json=ANSWER | {"comment": "=1+1"})
    assert len(export(db, tmp_path / "f.csv")) == 1
    text = (tmp_path / "f.csv").read_text()
    assert "asha" not in text.lower()
    assert list(csv.DictReader(text.splitlines()))[0] == {
        "easy": "5", "interests": "4", "realistic": "3", "costs": "5", "reuse": "4", "comment": "'=1+1"}


def test_benchmark_covers_every_scheduler_and_scales_past_the_real_places():
    rows = [r for seed in (0, 1) for r in measure(city_folder("chennai"), "places", 2, 30, seed)]
    assert {r["scheduler"] for r in rows} == {"genetic", "paper", "annealing", "greedy", "random"}
    assert all(s["runs"] == 2 and s["stops_mean"] > 0 for s in summarise(rows))
