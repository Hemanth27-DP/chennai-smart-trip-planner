from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import models
from .config import get_settings
from .db import Base, SessionLocal, engine
from .routers import account, booking, edits, feedback, guide, reference, trips
from .services.seeding import DATA, seed_all


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create tables and load the seed data on first start."""
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(models.City.id).limit(1)) is None:
            seed_all(db)
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="Chennai trip planner API", version="1.0.0", lifespan=lifespan,
                  generate_unique_id_function=lambda r: r.name)
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
                       allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])
    for module in (account, reference, trips, edits, booking, guide, feedback):
        app.include_router(module.router)
    Path(s.audio_dir).mkdir(parents=True, exist_ok=True)
    app.mount("/media/audio", StaticFiles(directory=s.audio_dir), name="audio")
    for folder in DATA.glob("*/photos"):
        slug = folder.parent.name
        app.mount(f"/media/cities/{slug}/photos", StaticFiles(directory=folder), name=f"photos-{slug}")
    return app


app = create_app()
