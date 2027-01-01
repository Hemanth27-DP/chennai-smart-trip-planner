from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import models  # noqa: F401
from .config import get_settings
from .db import SessionLocal, create_tables
from .routers import account, booking, edits, feedback, guide, live, reference, trips
from .services.seeding import DATA, seed_if_changed


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create tables, and load the city data when it is new or has changed."""
    create_tables()
    with SessionLocal() as db:
        seed_if_changed(db)
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="Tamil Nadu trip planner API", version="1.0.0", lifespan=lifespan,
                  generate_unique_id_function=lambda r: r.name)
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
                       allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])
    for module in (account, reference, trips, edits, live, booking, guide, feedback):
        app.include_router(module.router)
    Path(s.audio_dir).mkdir(parents=True, exist_ok=True)
    app.mount("/media/audio", StaticFiles(directory=s.audio_dir), name="audio")
    for folder in [*DATA.glob("*/photos"), *DATA.glob("*/clips")]:
        slug, kind = folder.parent.name, folder.name
        app.mount(f"/media/cities/{slug}/{kind}", StaticFiles(directory=folder), name=f"{kind}-{slug}")
    return app


app = create_app()
