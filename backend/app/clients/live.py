"""Live clients. Written against the current docs, checked 2026-12-25:
  Places API (New)  https://developers.google.com/maps/documentation/places/web-service/text-search
  Routes API        https://developers.google.com/maps/documentation/routes/compute_route_matrix
  Azure Speech      https://learn.microsoft.com/azure/ai-services/speech-service/rest-text-to-speech
"""
import logging
import math
from datetime import datetime, timedelta
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

import httpx

from .base import Photo, PlaceFacts, Point, Travel
from .cache import DbCache

log = logging.getLogger(__name__)
WEEKDAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]  # Google counts from Sunday = 0
FACT_FIELDS = ["id", "rating", "regularOpeningHours", "editorialSummary"]


def parse_hours(regular: dict | None) -> dict | None:
    """Google periods -> {"mon": [["06:00", "12:00"]], ...}. Periods past midnight are split."""
    if not regular or not regular.get("periods"):
        return None
    out: dict[str, list] = {d: [] for d in WEEKDAYS}
    for p in regular["periods"]:
        o = p["open"]
        if "close" not in p:  # always open
            return {d: [["00:00", "24:00"]] for d in WEEKDAYS}
        c = p["close"]
        start, end = (f"{x.get('hour', 0):02d}:{x.get('minute', 0):02d}" for x in (o, c))
        day, last = o.get("day", 0), c.get("day", 0)
        while day != last:
            out[WEEKDAYS[day]].append([start, "24:00"])
            day, start = (day + 1) % 7, "00:00"
        if start != end:
            out[WEEKDAYS[day]].append([start, end])
    return {d: sorted(v) for d, v in out.items()}


class LivePlacesClient:
    source = "google"
    BASE = "https://places.googleapis.com/v1"

    def __init__(self, key: str, cache: DbCache, http: httpx.Client | None = None):
        self.key, self.cache = key, cache
        self.http = http or httpx.Client(timeout=10)

    def _headers(self, mask: str) -> dict:
        return {"X-Goog-Api-Key": self.key, "X-Goog-FieldMask": mask}

    def _fetch(self, poi, fields: list[str]) -> dict:
        if poi.place_id:
            r = self.http.get(f"{self.BASE}/places/{poi.place_id}", headers=self._headers(",".join(fields)))
            r.raise_for_status()
            return r.json()
        body = {"textQuery": poi.name, "pageSize": 1, "locationBias": {
            "circle": {"center": {"latitude": poi.lat, "longitude": poi.lng}, "radius": 2000.0}}}
        r = self.http.post(f"{self.BASE}/places:searchText", json=body,
                           headers=self._headers(",".join(f"places.{f}" for f in fields)))
        r.raise_for_status()
        return (r.json().get("places") or [{}])[0]

    def facts(self, poi) -> PlaceFacts:
        key = f"facts:{poi.place_id or poi.slug}"
        data = self.cache.get(key)
        if data is None:
            data = self._fetch(poi, FACT_FIELDS)
            self.cache.put(key, data)
        return PlaceFacts(data.get("id"), data.get("rating"), parse_hours(data.get("regularOpeningHours")),
                          (data.get("editorialSummary") or {}).get("text"))

    def photos(self, poi, limit: int = 6) -> list[Photo]:
        """Not cached: Google's terms forbid caching photo names, and the image links are short-lived."""
        out = []
        for p in self._fetch(poi, ["photos"]).get("photos", [])[:limit]:
            r = self.http.get(f"{self.BASE}/{p['name']}/media", headers={"X-Goog-Api-Key": self.key},
                              params={"maxWidthPx": 1000, "skipHttpRedirect": "true"})
            if r.status_code != 200 or not r.json().get("photoUri"):
                continue
            by = (p.get("authorAttributions") or [{}])[0]
            out.append(Photo(r.json()["photoUri"], by.get("displayName", "Google Maps contributor"),
                             by.get("uri"), "Google Maps"))
        return out


class LiveRoutesClient:
    source = "google"
    URL = "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
    MASK = "originIndex,destinationIndex,status,condition,distanceMeters,duration"
    MAX_ELEMENTS = 100  # limit for TRAFFIC_AWARE_OPTIMAL
    SIDE = 10           # 10 origins x 10 destinations per request
    MODES = {"bike": "TWO_WHEELER", "auto": "DRIVE", "cab": "DRIVE"}

    def __init__(self, key: str, cache: DbCache, timezone: str, http: httpx.Client | None = None):
        self.key, self.cache, self.tz = key, cache, ZoneInfo(timezone)
        self.http = http or httpx.Client(timeout=20)

    def _future(self, depart: datetime) -> datetime:
        when, now = depart.replace(tzinfo=self.tz), datetime.now(self.tz)
        while when <= now + timedelta(minutes=5):
            when += timedelta(days=7)  # same weekday and hour, so similar traffic
        return when

    def _request(self, origins: list[Point], dests: list[Point], travel_mode: str, when: datetime) -> list[dict]:
        def wp(p: Point) -> dict:
            return {"waypoint": {"location": {"latLng": {"latitude": p[0], "longitude": p[1]}}}}
        r = self.http.post(self.URL, headers={"X-Goog-Api-Key": self.key, "X-Goog-FieldMask": self.MASK}, json={
            "origins": [wp(p) for p in origins], "destinations": [wp(p) for p in dests],
            "travelMode": travel_mode, "routingPreference": "TRAFFIC_AWARE_OPTIMAL",
            "departureTime": when.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")})
        r.raise_for_status()
        return r.json()

    def matrix(self, points: list[Point], mode: str, depart: datetime) -> list[list[Travel | None]]:
        travel_mode, when = self.MODES[mode], self._future(depart)

        def key(a: Point, b: Point) -> str:  # reused for any date with the same weekday and hour
            return f"{travel_mode}:{when:%a%H}:{a[0]:.5f},{a[1]:.5f}>{b[0]:.5f},{b[1]:.5f}"
        pts = list(dict.fromkeys(points))
        known = self.cache.get_many([key(a, b) for a in pts for b in pts if a != b])
        for i in range(0, len(pts), self.SIDE):
            for j in range(0, len(pts), self.SIDE):
                os, ds = pts[i:i + self.SIDE], pts[j:j + self.SIDE]
                need = [(a, b) for a in os for b in ds if a != b and key(a, b) not in known]
                if not need:
                    continue
                os = [a for a in os if any(a == x for x, _ in need)]
                ds = [b for b in ds if any(b == y for _, y in need)]
                fresh = {}
                for el in self._request(os, ds, travel_mode, when):
                    a, b = os[el.get("originIndex", 0)], ds[el.get("destinationIndex", 0)]
                    ok = not (el.get("status") or {}).get("code") and el.get("condition") == "ROUTE_EXISTS"
                    fresh[key(a, b)] = {"s": float(el["duration"].rstrip("s")), "m": el.get("distanceMeters", 0)} \
                        if ok else {"none": True}
                self.cache.put_many(fresh)
                known |= fresh

        def leg(a: Point, b: Point) -> Travel | None:
            if a == b:
                return Travel(0, 0)
            hit = known.get(key(a, b))
            if hit is None or "none" in hit:
                return None
            return Travel(math.ceil(hit["s"] / 60), round(hit["m"] / 1000, 2))
        return [[leg(a, b) for b in points] for a in points]


class LiveTtsClient:
    """Azure Speech. Only the offline generator script uses this, never a web request."""
    source = "azure"
    extension = "mp3"
    content_type = "audio/mpeg"
    VOICES = {"en": ("en-IN", "en-IN-NeerjaNeural"), "ta": ("ta-IN", "ta-IN-PallaviNeural"),
              "hi": ("hi-IN", "hi-IN-SwaraNeural")}

    def __init__(self, key: str, region: str, http: httpx.Client | None = None):
        self.key, self.region = key, region
        self.http = http or httpx.Client(timeout=60)

    def synthesize(self, text: str, language: str) -> bytes:
        locale, voice = self.VOICES[language]
        ssml = f"<speak version='1.0' xml:lang='{locale}'><voice name='{voice}'>{escape(text)}</voice></speak>"
        r = self.http.post(
            f"https://{self.region}.tts.speech.microsoft.com/cognitiveservices/v1", content=ssml.encode(),
            headers={"Ocp-Apim-Subscription-Key": self.key, "Content-Type": "application/ssml+xml",
                     "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3", "User-Agent": "trip-planner"})
        r.raise_for_status()
        return r.content
