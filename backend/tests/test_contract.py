from pathlib import Path

import pytest
from sqlalchemy import text

from app.db import create_tables, engine
from scripts.export_openapi import TARGET, render


def test_api_matches_the_frozen_contract():
    assert Path(TARGET).read_text(encoding="utf-8") == render(), \
        "The API changed. If that is intended, run: python -m scripts.export_openapi"


def test_every_place_has_a_known_category_and_an_area(client):
    interests = {i["slug"] for i in client.get("/api/meta").json()["cities"][0]["interests"]}
    places = client.get("/api/places").json()
    assert {p["category"] for p in places} == interests
    assert all(p["area"] for p in places)


def test_an_older_database_is_explained(client):
    with engine.begin() as c:
        c.execute(text("ALTER TABLE pois DROP COLUMN area"))
    with pytest.raises(RuntimeError, match="delete backend/var/app.db"):
        create_tables()
