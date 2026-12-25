"""Email today's reminders: python -m scripts.send_reminders (run it once a day from a scheduler).

Off unless EMAIL_REMINDERS_ENABLED=true and the SMTP_ values are set in .env. Each reminder is sent once."""
import smtplib
import sys
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import SessionLocal
from app.models import User, utcnow
from app.services.reminders import due_reminders


def send_due(db: Session, smtp, sender: str) -> int:
    sent = 0
    for r in due_reminders(db):
        if r.emailed_at:
            continue
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = sender, db.get(User, r.user_id).email, r.message
        msg.set_content(f"{r.message}\n\nOpen the app to see your plan and booking checklist.")
        smtp.send_message(msg)
        r.emailed_at = utcnow()
        db.commit()
        sent += 1
    return sent


def connect(s: Settings) -> smtplib.SMTP:
    smtp = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20)
    smtp.starttls()
    if s.smtp_user:
        smtp.login(s.smtp_user, s.smtp_password)
    return smtp


def main() -> int:
    s = get_settings()
    if not s.email_reminders_enabled:
        print("Email reminders are off. Set EMAIL_REMINDERS_ENABLED=true in .env to switch them on.")
        return 0
    if not (s.smtp_host and s.smtp_from):
        print("Fill in SMTP_HOST and SMTP_FROM in .env (and SMTP_USER, SMTP_PASSWORD if your server needs them).")
        return 1
    with SessionLocal() as db, connect(s) as smtp:
        print(f"Sent {send_due(db, smtp, s.smtp_from)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
