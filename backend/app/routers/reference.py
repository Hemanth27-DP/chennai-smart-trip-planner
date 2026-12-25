from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from .. import clock
from ..auth import Db
from ..config import get_settings
from ..models import POI, City
from ..schemas import CityOut, MetaOut, PlaceOut
from ..services.trips import MAX_TRIP_DAYS

router = APIRouter(prefix="/api", tags=["reference"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/meta", response_model=MetaOut)
def meta(db: Db):
    s = get_settings()
    cities = [CityOut(slug=c.slug, name=c.name, timezone=c.timezone, today=clock.today_in(c.timezone),
                      interests=c.interests, origins=[o["name"] for o in c.origins])
              for c in db.scalars(select(City).order_by(City.name))]
    live = bool(s.google_maps_server_key)
    return MetaOut(cities=cities, max_trip_days=MAX_TRIP_DAYS, max_group_size=12,
                   feature_video_listen=s.feature_video_listen, live_places=live, live_routes=live)


@router.get("/places", response_model=list[PlaceOut])
def places(db: Db, city: str = "chennai", interest: list[str] = Query(default=[])):
    row = db.scalar(select(City).filter_by(slug=city))
    if row is None:
        raise HTTPException(404, "City not found.")
    q = select(POI).filter_by(city_id=row.id).order_by(POI.name)
    return db.scalars(q.where(POI.category.in_(interest)) if interest else q).all()
