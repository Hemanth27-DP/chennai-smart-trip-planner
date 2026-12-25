from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from .. import clock
from ..auth import Db
from ..config import get_settings
from ..models import POI, City
from ..schemas import CityOut, MetaOut, PlaceOut, QuoteIn, QuoteOut
from ..services.quotes import quote
from ..services.tiers import TIERS
from ..services.trips import MAX_TRIP_DAYS

router = APIRouter(prefix="/api", tags=["reference"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/meta", response_model=MetaOut)
def meta(db: Db):
    s = get_settings()
    counts = dict(db.execute(select(POI.city_id, func.count()).group_by(POI.city_id)).all())
    covers = {p.slug: p.photo for p in db.scalars(select(POI).where(POI.slug.in_(select(City.cover))))}
    cities = [CityOut(slug=c.slug, name=c.name, timezone=c.timezone, today=clock.today_in(c.timezone), tagline=c.tagline,
                      lat=c.lat, lng=c.lng, place_count=counts.get(c.id, 0), interests=c.interests, origins=c.origins,
                      photo_url=(covers.get(c.cover) or {}).get("url"))
              for c in db.scalars(select(City).order_by(City.position, City.name))]
    live = bool(s.google_maps_server_key)
    return MetaOut(cities=cities, max_trip_days=MAX_TRIP_DAYS, max_group_size=12, hotel_tiers=TIERS,
                   feature_video_listen=s.feature_video_listen, live_places=live, live_routes=live)


@router.get("/places", response_model=list[PlaceOut])
def places(db: Db, city: str = "chennai", interest: list[str] = Query(default=[])):
    row = db.scalar(select(City).filter_by(slug=city))
    if row is None:
        raise HTTPException(404, "City not found.")
    q = select(POI).filter_by(city_id=row.id).order_by(POI.name)
    return db.scalars(q.where(POI.category.in_(interest)) if interest else q).all()


@router.post("/quote", response_model=QuoteOut, description="Lowest possible price for a journey. Saves nothing.")
def get_quote(data: QuoteIn, db: Db):
    return quote(db, data)
