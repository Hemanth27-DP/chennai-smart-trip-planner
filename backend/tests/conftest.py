import os
import shutil
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ.update(DATABASE_URL=f"sqlite:///{_tmp}/test.db", AUDIO_DIR=f"{_tmp}/audio", APP_ENV="dev",
                  FEATURE_VIDEO_LISTEN="true", EMAIL_REMINDERS_ENABLED="false")
for _k in ("GOOGLE_MAPS_SERVER_KEY", "GOOGLE_MAPS_BROWSER_KEY", "AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION",
           "AZURE_STORAGE_CONNECTION_STRING", "JWT_SECRET", "SMTP_HOST", "SMTP_FROM"):
    os.environ.pop(_k, None)

from datetime import timedelta  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import clock  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402

Settings.model_config["env_file"] = None  # never pick up a developer's real keys
get_settings.cache_clear()

from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

TZ = "Asia/Kolkata"


DB, SEEDED = Path(_tmp) / "test.db", Path(_tmp) / "seeded.db"


@pytest.fixture
def client():
    """A fresh database for every test. Loading the city data takes a second, so it is done once and copied."""
    engine.dispose()
    if SEEDED.exists():
        shutil.copy(SEEDED, DB)
    with TestClient(app) as c:
        if not SEEDED.exists():
            engine.dispose()
            shutil.copy(DB, SEEDED)
        yield c


@pytest.fixture
def db(client):
    with SessionLocal() as s:
        yield s


def signup(client, email="asha@example.com") -> dict:
    who = {"email": email, "password": "correct horse"}
    r = client.post("/api/auth/signup", json=who | {"name": "Asha"})
    assert r.status_code == 201 and r.json()["code"], r.text
    r = client.post("/api/auth/verify", json=who | {"code": r.json()["code"]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return signup(client)


def demo_trip(**changes) -> dict:
    """The acceptance demo: Mumbai, 3 people, in 10 days, back 2 days later, ₹15,000."""
    leave = clock.today_in(TZ) + timedelta(days=10)
    return {"city": "chennai", "origin": "Mumbai", "depart_date": str(leave), "depart_time": "08:00",
            "return_date": str(leave + timedelta(days=2)), "return_time": "21:00", "group_size": 3,
            "budget": 15000, "interests": ["heritage", "temples", "beach"]} | changes


def planned(client, auth, **changes) -> dict:
    trip = client.post("/api/trips", json=demo_trip(**changes), headers=auth).json()
    r = client.post(f"/api/trips/{trip['id']}/plans", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()
