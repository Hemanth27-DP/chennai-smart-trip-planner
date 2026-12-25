from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

hasher = PasswordHasher()
bearer = HTTPBearer(auto_error=False)
DUMMY_HASH = hasher.hash("not a real password")  # keeps login timing similar for unknown emails

Db = Annotated[Session, Depends(get_db)]


def password_ok(password: str, stored: str | None) -> bool:
    try:
        return hasher.verify(stored or DUMMY_HASH, password) and stored is not None
    except (VerificationError, InvalidHashError):
        return False


def make_token(user: User) -> str:
    s = get_settings()
    exp = datetime.now(UTC) + timedelta(hours=s.jwt_ttl_hours)
    return jwt.encode({"sub": str(user.id), "exp": exp}, s.jwt_secret, algorithm="HS256")


def current_user(db: Db, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    try:
        claims = jwt.decode(creds.credentials if creds else "", get_settings().jwt_secret, algorithms=["HS256"])
        user = db.get(User, int(claims["sub"]))
    except (jwt.InvalidTokenError, KeyError, ValueError):
        user = None
    if user is None:
        raise HTTPException(401, "Please log in again.", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(current_user)]
