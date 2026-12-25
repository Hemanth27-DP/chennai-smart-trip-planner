"""Database-backed cache with a time to live. Every Google response we keep goes through here."""
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import ApiCache, utcnow


class DbCache:
    def __init__(self, db: Session, provider: str, ttl_hours: float):
        self.db, self.provider, self.ttl = db, provider, timedelta(hours=ttl_hours)

    def _key(self, key: str) -> str:
        return f"{self.provider}:{key}"

    def get_many(self, keys: list[str]) -> dict[str, dict]:
        found, now = {}, utcnow()
        full = [self._key(k) for k in dict.fromkeys(keys)]
        for i in range(0, len(full), 500):
            rows = self.db.scalars(
                select(ApiCache).where(ApiCache.key.in_(full[i:i + 500]), ApiCache.expires_at > now))
            found |= {r.key.removeprefix(self.provider + ":"): r.payload for r in rows}
        return found

    def get(self, key: str) -> dict | None:
        return self.get_many([key]).get(key)

    def put_many(self, items: dict[str, dict]) -> None:
        now = utcnow()
        self.db.execute(delete(ApiCache).where(ApiCache.expires_at <= now))
        for key, payload in items.items():
            self.db.merge(ApiCache(key=self._key(key), provider=self.provider, payload=payload,
                                   expires_at=now + self.ttl))
        self.db.commit()

    def put(self, key: str, payload: dict) -> None:
        self.put_many({key: payload})
