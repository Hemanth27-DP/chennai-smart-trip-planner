from fastapi import APIRouter, HTTPException

from ..auth import CurrentUser, Db
from ..schemas import ErrorOut, GuideOut

router = APIRouter(prefix="/api/places", tags=["guide"], responses={404: {"model": ErrorOut}})


@router.get("/{poi_id}/guide", response_model=GuideOut)
def guide(poi_id: int, db: Db, user: CurrentUser):
    raise HTTPException(501)
