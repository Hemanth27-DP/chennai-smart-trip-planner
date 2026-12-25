"""Sign-up codes. A code proves the person can read the inbox. It lasts 10 minutes and allows 5 tries."""
import hashlib
import hmac
import logging
import secrets
import smtplib
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import EmailCode, User, utcnow
from ..schemas import CodeSentOut
from . import mail

log = logging.getLogger(__name__)
LASTS, WAIT, MAX_TRIES = timedelta(minutes=10), timedelta(seconds=30), 5


def _hash(user: User, code: str) -> str:
    return hmac.new(get_settings().jwt_secret.encode(), f"{user.id}:{code}".encode(), hashlib.sha256).hexdigest()


def send_code(db: Session, user: User) -> CodeSentOut:
    """Email a new code. On a computer with no email set up, the code is returned so the page can show it."""
    s, now = get_settings(), utcnow()
    if not mail.ready(s) and s.app_env == "prod":
        raise HTTPException(503, "We can't send emails right now, so new accounts are closed. Please try later.")
    row = db.get(EmailCode, user.id)
    if row and now - row.sent_at < WAIT:
        raise HTTPException(429, "We just sent a code. Wait 30 seconds before asking for another.")
    code = f"{secrets.randbelow(10**6):06d}"
    db.merge(EmailCode(user_id=user.id, code_hash=_hash(user, code), sent_at=now, expires_at=now + LASTS, tries=0))
    if not mail.ready(s):
        db.commit()
        return CodeSentOut(email=user.email, sent=False, code=code)
    try:
        with mail.connect(s) as smtp:
            smtp.send_message(mail.message(
                s.smtp_from, user.email, f"{code} is your Tamil Nadu Trip Planner code",
                f"Hello {user.name},\n\nYour code is {code}. It works for 10 minutes.\n\n"
                "If you didn't ask for this, you can ignore this email."))
    except (smtplib.SMTPException, OSError) as e:
        db.rollback()
        log.error("Could not send a sign-up code: %s", type(e).__name__)
        raise HTTPException(502, "We couldn't send the email. Check the address and try again.") from None
    db.commit()
    return CodeSentOut(email=user.email, sent=True, code=None)


def check_code(db: Session, user: User, code: str) -> None:
    row = db.get(EmailCode, user.id)
    if row is None or row.expires_at < utcnow() or row.tries >= MAX_TRIES:
        raise HTTPException(400, "This code has expired. Ask for a new one.")
    row.tries += 1
    if not hmac.compare_digest(row.code_hash, _hash(user, code)):
        db.commit()
        left = MAX_TRIES - row.tries
        raise HTTPException(400, f"That code isn't right. {left} {'try' if left == 1 else 'tries'} left." if left else
                            "That code isn't right. Ask for a new one.")
    db.delete(row)
    user.email_verified = True
    db.commit()
