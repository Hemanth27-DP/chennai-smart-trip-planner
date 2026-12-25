from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth import CurrentUser, Db, hasher, make_token, password_ok
from ..models import User
from ..schemas import CodeSentOut, ErrorOut, LoginIn, SignupIn, TokenOut, UserOut, VerifyIn
from ..services.verification import check_code, send_code

router = APIRouter(prefix="/api/auth", tags=["auth"])
TAKEN = "That email already has an account. Log in instead."


def _token(user: User) -> TokenOut:
    return TokenOut(access_token=make_token(user), user=UserOut.model_validate(user))


def _user(db, data: LoginIn) -> User:
    """Every step asks for the password as well, so nobody can finish or take over someone else's sign-up."""
    user = db.scalar(select(User).filter_by(email=data.email.lower()))
    if not password_ok(data.password, user.password_hash if user else None):
        raise HTTPException(401, "Email or password is incorrect.")
    return user


@router.post("/signup", response_model=CodeSentOut, status_code=201,
             responses={409: {"model": ErrorOut}, 429: {"model": ErrorOut}},
             description="Creates the account and sends a 6-digit code to the email. /verify finishes signing up.")
def signup(data: SignupIn, db: Db):
    user = db.scalar(select(User).filter_by(email=data.email.lower()))
    if user and user.email_verified:
        raise HTTPException(409, TAKEN)
    if user is None:
        user = User(email=data.email.lower(), email_verified=False)
        db.add(user)
    user.name, user.password_hash = data.name, hasher.hash(data.password)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, TAKEN) from None
    return send_code(db, user)


@router.post("/verify", response_model=TokenOut, responses={400: {"model": ErrorOut}, 401: {"model": ErrorOut}})
def verify(data: VerifyIn, db: Db):
    user = _user(db, data)
    if not user.email_verified:
        check_code(db, user, data.code)
    return _token(user)


@router.post("/resend", response_model=CodeSentOut, responses={401: {"model": ErrorOut}, 429: {"model": ErrorOut}})
def resend_code(data: LoginIn, db: Db):
    user = _user(db, data)
    if user.email_verified:
        raise HTTPException(409, "Your email is already confirmed. Log in.")
    return send_code(db, user)


@router.post("/login", response_model=TokenOut, responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}},
             description="403 = the password is right, but the email still has to be confirmed.")
def login(data: LoginIn, db: Db):
    user = _user(db, data)
    if not user.email_verified:
        raise HTTPException(403, "Confirm your email first. We'll send you a new code.")
    return _token(user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
