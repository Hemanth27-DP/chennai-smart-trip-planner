from fastapi import APIRouter, HTTPException

from ..auth import CurrentUser, Db
from ..models import POI
from ..schemas import ErrorOut, GuideOut
from ..services import guide as service

router = APIRouter(prefix="/api/places", tags=["guide"], responses={404: {"model": ErrorOut}})


@router.get("/{poi_id}/guide", response_model=GuideOut)
def guide(poi_id: int, db: Db, user: CurrentUser):
    poi = db.get(POI, poi_id)
    if poi is None:
        raise HTTPException(404, "Place not found.")
    return service.guide(db, poi)
