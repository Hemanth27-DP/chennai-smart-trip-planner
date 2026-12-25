"""Create tables and load seed data: python -m scripts.seed"""
from app import models  # noqa: F401
from app.db import Base, SessionLocal, engine
from app.services.seeding import seed_all

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        print("Seeded:", ", ".join(seed_all(db)))
