import io
import math
import wave
from datetime import datetime

from .base import Photo, PlaceFacts, Point, Travel, haversine_km


class FixturePlacesClient:
    source = "fixture"

    def facts(self, poi) -> PlaceFacts:
        return PlaceFacts()  # our own row is the fixture

    def photos(self, poi, limit: int = 6) -> list[Photo]:
        return []


class FixtureRoutesClient:
    """Straight-line distance x road factor, at a fixed speed per mode. No traffic."""
    source = "fixture"

    def __init__(self, travel: dict):
        self.road_factor = travel["road_factor"]
        self.speed = travel["speed_kmh"]
        self.pickup = travel["pickup_min"]

    def matrix(self, points: list[Point], mode: str, depart: datetime) -> list[list[Travel | None]]:
        def leg(a: Point, b: Point) -> Travel:
            if a == b:
                return Travel(0, 0)
            km = haversine_km(a, b) * self.road_factor
            return Travel(math.ceil(km / self.speed[mode] * 60) + self.pickup, round(km, 2))
        return [[leg(a, b) for b in points] for a in points]


class FixtureTtsClient:
    """Writes one second of silence, so the audio pipeline can be tested without a key.
    The generator script never publishes its output as narration."""
    source = "fixture"
    extension = "wav"
    content_type = "audio/wav"

    def synthesize(self, text: str, language: str) -> bytes:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\0\0" * 8000)
        return buf.getvalue()
