"""Sending email. Needs the SMTP_ values in .env."""
import smtplib
from email.message import EmailMessage

from ..config import Settings


def ready(s: Settings) -> bool:
    return bool(s.smtp_host and s.smtp_from)


def connect(s: Settings) -> smtplib.SMTP:
    if s.smtp_port == 465:
        smtp = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=20)
    else:
        smtp = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20)
        smtp.starttls()
    if s.smtp_user:
        smtp.login(s.smtp_user, s.smtp_password)
    return smtp


def message(sender: str, to: str, subject: str, body: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg.set_content(body)
    return msg
