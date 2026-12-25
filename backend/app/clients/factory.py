"""Pick Live when a key is present, otherwise Fixture. A failing live call falls back to fixtures."""
import logging
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import City
from .base import PlacesClient, RoutesClient, TtsClient
from .cache import DbCache
from .fixtures import FixturePlacesClient, FixtureRoutesClient, FixtureTtsClient
from .live import LivePlacesClient, LiveRoutesClient, LiveTtsClient

log = logging.getLogger(__name__)
FAILURES = (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError)


class PlacesWithFallback:
    def __init__(self, live: PlacesClient):
        self.live, self.fixture, self.source = live, FixturePlacesClient(), live.source

    def facts(self, poi):
        try:
            return self.live.facts(poi)
        except FAILURES as e:
            log.warning("Places lookup failed for %s, using seed data: %s", poi.slug, type(e).__name__)
            return self.fixture.facts(poi)

    def photos(self, poi, limit: int = 6):
        try:
            return self.live.photos(poi, limit)
        except FAILURES as e:
            log.warning("Photo lookup failed for %s: %s", poi.slug, type(e).__name__)
            return []


class RoutesWithFallback:
    def __init__(self, live: RoutesClient, fixture: RoutesClient):
        self.live, self.fixture, self.source = live, fixture, live.source

    def matrix(self, points, mode: str, depart: datetime):
        try:
            return self.live.matrix(points, mode, depart)
        except FAILURES as e:
            log.warning("Routes lookup failed, using distance estimates: %s", type(e).__name__)
            return self.fixture.matrix(points, mode, depart)


def places_client(db: Session) -> PlacesClient:
    s = get_settings()
    if not s.google_maps_server_key:
        return FixturePlacesClient()
    return PlacesWithFallback(LivePlacesClient(
        s.google_maps_server_key, DbCache(db, "places", s.places_cache_ttl_hours)))


def routes_client(db: Session, city: City) -> RoutesClient:
    s, fixture = get_settings(), FixtureRoutesClient(city.fixture_travel)
    if not s.google_maps_server_key:
        return fixture
    return RoutesWithFallback(LiveRoutesClient(
        s.google_maps_server_key, DbCache(db, "routes", s.routes_cache_ttl_hours), city.timezone), fixture)


def tts_client() -> TtsClient:
    s = get_settings()
    if s.azure_speech_key and s.azure_speech_region:
        return LiveTtsClient(s.azure_speech_key, s.azure_speech_region)
    return FixtureTtsClient()
