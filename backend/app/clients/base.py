"""Interfaces to the outside world. Each has a Fixture and a Live implementation."""
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

Point = tuple[float, float]


def haversine_km(a: Point, b: Point) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


@dataclass(frozen=True)
class Travel:
    minutes: int
    km: float


@dataclass(frozen=True)
class PlaceFacts:
    """What a place provider can tell us. None means 'no better information than our own row'."""
    place_id: str | None = None
    rating: float | None = None
    opening_hours: dict | None = None
    editorial_summary: str | None = None


@dataclass(frozen=True)
class Photo:
    url: str
    author: str
    author_url: str | None
    source: str


class PlacesClient(Protocol):
    source: str

    def facts(self, poi) -> PlaceFacts: ...
    def photos(self, poi, limit: int = 6) -> list[Photo]: ...


class RoutesClient(Protocol):
    source: str

    def matrix(self, points: list[Point], mode: str, depart: datetime) -> list[list[Travel | None]]:
        """Travel between every pair. mode is bike, auto or cab. None = no route.
        depart is wall-clock time in the city."""
        ...


class TtsClient(Protocol):
    source: str
    extension: str
    content_type: str

    def synthesize(self, text: str, language: str) -> bytes: ...
