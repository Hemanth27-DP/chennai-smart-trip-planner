"""Live clients against a fake HTTP transport. No request leaves the machine."""
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from app.clients.cache import DbCache
from app.clients.factory import PlacesWithFallback, RoutesWithFallback
from app.clients.fixtures import FixtureRoutesClient
from app.clients.live import LivePlacesClient, LiveRoutesClient, LiveTtsClient, parse_hours
from app.config import Settings
from app.models import ApiCache, utcnow

POI = SimpleNamespace(place_id=None, slug="x", name="Marina Beach", lat=13.05, lng=80.28)


def http(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def matrix_handler(calls):
    def handle(req: httpx.Request):
        body = json.loads(req.content)
        calls.append((req, body))
        return httpx.Response(200, json=[
            {"originIndex": i, "destinationIndex": j, "status": {}, "condition": "ROUTE_EXISTS",
             "distanceMeters": 5000, "duration": "601s"}
            for i in range(len(body["origins"])) for j in range(len(body["destinations"]))])
    return handle


def test_route_matrix_request_batching_and_cache(db):
    calls = []
    c = LiveRoutesClient("k", DbCache(db, "routes", 1), "Asia/Kolkata", http(matrix_handler(calls)))
    points = [(13 + i / 100, 80.2) for i in range(23)]
    grid = c.matrix(points, "auto", datetime(2020, 1, 6, 10))
    assert grid[0][1].minutes == 11 and grid[0][1].km == 5 and grid[0][0].minutes == 0
    assert len(calls) == 9  # 23 points in tiles of 10 x 10
    for req, body in calls:
        assert str(req.url) == "https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix"
        assert "status" in req.headers["X-Goog-FieldMask"]
        assert body["routingPreference"] == "TRAFFIC_AWARE_OPTIMAL"
        assert len(body["origins"]) * len(body["destinations"]) <= 100
        assert datetime.strptime(body["departureTime"], "%Y-%m-%dT%H:%M:%SZ") > utcnow()
    c.matrix(points, "cab", datetime(2020, 1, 6, 10))  # auto and cab share DRIVE
    assert len(calls) == 9
    c.matrix(points[:2], "bike", datetime(2020, 1, 6, 10))
    assert calls[-1][1]["travelMode"] == "TWO_WHEELER"


def test_missing_route_is_none(db):
    c = LiveRoutesClient("k", DbCache(db, "routes", 1), "Asia/Kolkata", http(lambda r: httpx.Response(200, json=[
        {"originIndex": 0, "destinationIndex": 1, "status": {}, "condition": "ROUTE_NOT_FOUND"}])))
    assert c.matrix([(1, 1), (2, 2)], "auto", datetime(2030, 1, 1))[0][1] is None


def test_places_uses_new_api_and_caches_without_photos(db):
    calls = []

    def handle(req):
        calls.append(req)
        if req.url.path.endswith("/media"):
            return httpx.Response(200, json={"photoUri": "https://lh3.example/p"})
        if "photos" in req.headers["X-Goog-FieldMask"]:
            return httpx.Response(200, json={"places": [{"photos": [
                {"name": "places/a/photos/b", "authorAttributions": [{"displayName": "R", "uri": "u"}]}]}]})
        return httpx.Response(200, json={"places": [{"id": "abc", "rating": 4.1,
                                                     "editorialSummary": {"text": "Long beach."}}]})
    c = LivePlacesClient("k", DbCache(db, "places", 1), http(handle))
    assert c.facts(POI).editorial_summary == "Long beach."
    c.facts(POI)
    assert len(calls) == 1 and calls[0].url.path == "/v1/places:searchText"
    assert calls[0].headers["X-Goog-FieldMask"].startswith("places.id,")
    photo = c.photos(POI)[0]
    assert (photo.url, photo.author) == ("https://lh3.example/p", "R")
    assert "photos" not in json.dumps([r.payload for r in db.query(ApiCache)])


def test_cache_expires(db):
    cache = DbCache(db, "t", 1)
    cache.put("a", {"v": 1})
    assert cache.get("a") == {"v": 1}
    db.query(ApiCache).update({"expires_at": utcnow() - timedelta(seconds=1)})
    assert cache.get("a") is None


def test_failed_live_calls_fall_back_to_fixtures(db):
    down = http(lambda r: httpx.Response(403, json={"error": {}}))
    fixture = FixtureRoutesClient({"road_factor": 1.35, "speed_kmh": {"auto": 20}, "pickup_min": 5})
    routes = RoutesWithFallback(LiveRoutesClient("k", DbCache(db, "routes", 1), "Asia/Kolkata", down), fixture)
    assert routes.matrix([(13, 80), (13.1, 80)], "auto", datetime(2030, 1, 1))[0][1].minutes > 30
    places = PlacesWithFallback(LivePlacesClient("k", DbCache(db, "places", 1), down))
    assert places.facts(POI).rating is None and places.photos(POI) == []


@pytest.mark.parametrize("periods,day,expected", [
    ([{"open": {"day": 1, "hour": 6}, "close": {"day": 1, "hour": 12, "minute": 30}}], "mon", [["06:00", "12:30"]]),
    ([{"open": {"day": 0, "hour": 0}}], "wed", [["00:00", "24:00"]]),
    ([{"open": {"day": 6, "hour": 20}, "close": {"day": 0, "hour": 2}}], "sun", [["00:00", "02:00"]]),
    ([{"open": {"day": 6, "hour": 20}, "close": {"day": 0, "hour": 0}}], "sat", [["20:00", "24:00"]]),
])
def test_google_hours(periods, day, expected):
    assert parse_hours({"periods": periods})[day] == expected


def test_azure_speech_request():
    def handle(req):
        assert req.url.host == "centralindia.tts.speech.microsoft.com"
        assert b"ta-IN-PallaviNeural" in req.content and b"a &lt; b" in req.content
        return httpx.Response(200, content=b"mp3")
    assert LiveTtsClient("k", "centralindia", http(handle)).synthesize("a < b", "ta") == b"mp3"


def test_the_connection_check_reports_each_service_and_never_a_key(capsys):
    from scripts.check_apis import run

    def answer(request: httpx.Request) -> httpx.Response:
        if "places" in request.url.host:
            return httpx.Response(200, json={"places": [{"id": "x"}]})
        if "routes" in request.url.host:
            return httpx.Response(403, json={"error": {"message": "Routes API has not been used in this project"}})
        return httpx.Response(200, json={"status": "ZERO_RESULTS"})
    with httpx.Client(transport=httpx.MockTransport(answer)) as http:
        assert run(Settings(_env_file=None), http) == 0
        assert capsys.readouterr().out.count("not set up") == 6
        assert run(Settings(_env_file=None, google_maps_server_key="SECRET"), http) == 1
    out = capsys.readouterr().out
    assert out.count("connected.") == 2 and "Routes API has not been used" in out and "SECRET" not in out
