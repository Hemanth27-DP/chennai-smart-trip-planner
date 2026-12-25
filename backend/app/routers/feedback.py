from fastapi import APIRouter
from sqlalchemy import select

from ..auth import CurrentUser, Db
from ..models import Feedback
from ..schemas import FeedbackIn

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


@router.get("", response_model=FeedbackIn | None)
def my_feedback(db: Db, user: CurrentUser):
    return db.scalar(select(Feedback).filter_by(user_id=user.id))


@router.put("", response_model=FeedbackIn)
def send_feedback(data: FeedbackIn, db: Db, user: CurrentUser):
    row = db.scalar(select(Feedback).filter_by(user_id=user.id)) or Feedback(user_id=user.id)
    for k, v in data.model_dump().items():
        setattr(row, k, v)
    db.add(row)
    db.commit()
    return row
