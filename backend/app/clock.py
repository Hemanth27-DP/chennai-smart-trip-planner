from datetime import date, datetime
from zoneinfo import ZoneInfo


def now_in(tz: str) -> datetime:
    """Current wall-clock time in a city. Tests replace this."""
    return datetime.now(ZoneInfo(tz)).replace(tzinfo=None)


def today_in(tz: str) -> date:
    return now_in(tz).date()
