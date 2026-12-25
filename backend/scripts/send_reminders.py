"""Email today's reminders: python -m scripts.send_reminders (run it once a day from a scheduler).

Off unless EMAIL_REMINDERS_ENABLED=true and the SMTP_ values are set in .env. Each reminder is sent once."""
import sys

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import User, utcnow
from app.services.mail import connect, message, ready
from app.services.reminders import due_reminders


def send_due(db: Session, smtp, sender: str) -> int:
    sent = 0
    for r in due_reminders(db):
        if r.emailed_at:
            continue
        smtp.send_message(message(sender, db.get(User, r.user_id).email, r.message,
                                  f"{r.message}\n\nOpen the app to see your plan and booking checklist."))
        r.emailed_at = utcnow()
        db.commit()
        sent += 1
    return sent


def main() -> int:
    s = get_settings()
    if not s.email_reminders_enabled:
        print("Email reminders are off. Set EMAIL_REMINDERS_ENABLED=true in .env to switch them on.")
        return 0
    if not ready(s):
        print("Fill in SMTP_HOST and SMTP_FROM in .env (and SMTP_USER, SMTP_PASSWORD if your server needs them).")
        return 1
    with SessionLocal() as db, connect(s) as smtp:
        print(f"Sent {send_due(db, smtp, s.smtp_from)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
