from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth import CurrentUser, Db, hasher, make_token, password_ok
from ..models import User
from ..schemas import ErrorOut, LoginIn, SignupIn, TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=TokenOut, status_code=201, responses={409: {"model": ErrorOut}})
def signup(data: SignupIn, db: Db):
    user = User(email=data.email.lower(), name=data.name, password_hash=hasher.hash(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "That email already has an account. Log in instead.") from None
    return TokenOut(access_token=make_token(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut, responses={401: {"model": ErrorOut}})
def login(data: LoginIn, db: Db):
    user = db.scalar(select(User).filter_by(email=data.email.lower()))
    if not password_ok(data.password, user.password_hash if user else None):
        raise HTTPException(401, "Email or password is incorrect.")
    return TokenOut(access_token=make_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
