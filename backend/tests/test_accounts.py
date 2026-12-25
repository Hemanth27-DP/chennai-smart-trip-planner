import pytest
from sqlalchemy import select, text

from app import db as database
from app.config import get_settings
from app.models import EmailCode, User
from app.services import mail, verification

WHO = {"email": "ravi@example.com", "password": "correct horse"}


def start(client, **changes):
    return client.post("/api/auth/signup", json=WHO | {"name": "Ravi"} | changes)


def test_signing_up_needs_the_code(client, db):
    r = start(client)
    assert r.status_code == 201 and r.json()["sent"] is False and len(r.json()["code"]) == 6
    assert client.post("/api/auth/login", json=WHO).status_code == 403
    code = r.json()["code"]
    assert code not in str(db.scalar(select(EmailCode.code_hash)))
    wrong = "000000" if code != "000000" else "111111"
    r = client.post("/api/auth/verify", json=WHO | {"code": wrong})
    assert r.status_code == 400 and "4 tries left" in r.json()["detail"]
    assert client.post("/api/auth/verify", json=WHO | {"password": "nope nope", "code": code}).status_code == 401
    r = client.post("/api/auth/verify", json=WHO | {"code": code})
    assert r.status_code == 200 and r.json()["user"]["name"] == "Ravi"
    assert client.post("/api/auth/login", json=WHO).status_code == 200
    assert start(client).status_code == 409


def test_a_code_runs_out_after_five_tries(client):
    code = start(client).json()["code"]
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert client.post("/api/auth/verify", json=WHO | {"code": wrong}).status_code == 400
    r = client.post("/api/auth/verify", json=WHO | {"code": code})
    assert r.status_code == 400 and "expired" in r.json()["detail"]


def test_a_code_expires_and_can_be_sent_again(client, monkeypatch):
    first = start(client).json()["code"]
    assert client.post("/api/auth/resend", json=WHO).status_code == 429
    later = verification.utcnow() + verification.LASTS * 1.1
    monkeypatch.setattr(verification, "utcnow", lambda: later)
    assert client.post("/api/auth/verify", json=WHO | {"code": first}).status_code == 400
    second = client.post("/api/auth/resend", json=WHO).json()["code"]
    assert client.post("/api/auth/verify", json=WHO | {"code": second}).status_code == 200
    assert client.post("/api/auth/resend", json=WHO).status_code == 409


@pytest.fixture
def smtp(monkeypatch):
    sent = []

    class Smtp:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def send_message(self, m):
            sent.append(m)
    monkeypatch.setattr(get_settings(), "smtp_host", "smtp.example.com")
    monkeypatch.setattr(get_settings(), "smtp_from", "app@example.com")
    monkeypatch.setattr(mail, "connect", lambda s: Smtp())
    return sent


def test_with_email_set_up_the_code_is_only_emailed(client, smtp):
    r = start(client).json()
    assert r == {"email": WHO["email"], "sent": True, "code": None}
    code = smtp[0]["Subject"][:6]
    assert smtp[0]["To"] == WHO["email"] and code in smtp[0].get_content()
    assert client.post("/api/auth/verify", json=WHO | {"code": code}).status_code == 200


def test_a_failed_email_is_reported_and_can_be_tried_again(client, smtp, monkeypatch):
    working = mail.connect

    def broken(_):
        raise OSError("no network")
    monkeypatch.setattr(mail, "connect", broken)
    assert start(client).status_code == 502
    monkeypatch.setattr(mail, "connect", working)
    assert start(client).status_code == 201


def test_production_never_shows_the_code(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "app_env", "prod")
    assert start(client).status_code == 503


def test_an_older_database_is_upgraded_and_keeps_its_accounts(client, db):
    assert start(client).status_code == 201
    db.execute(text("ALTER TABLE users DROP COLUMN email_verified"))
    db.commit()
    db.close()
    database.create_tables()
    assert db.scalar(select(User)).email_verified is True
