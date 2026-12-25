"""Say which outside services are connected: python start.py --apis   (or, in backend: python -m scripts.check_apis)

Makes one small call for each key found in .env. Never prints a key. The app works without any of them."""
import smtplib
import sys

import httpx

from app.config import Settings, get_settings

MARINA = {"latitude": 13.05, "longitude": 80.2824}
EGMORE = {"latitude": 13.0732, "longitude": 80.2609}
MAPS = "https://maps.googleapis.com/maps/api"


def why(r: httpx.Response) -> str:
    try:
        return r.json()["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return f"the service answered {r.status_code}"


def places(s: Settings, http: httpx.Client) -> str | None:
    r = http.post("https://places.googleapis.com/v1/places:searchText",
                  json={"textQuery": "Marina Beach Chennai", "pageSize": 1},
                  headers={"X-Goog-Api-Key": s.google_maps_server_key, "X-Goog-FieldMask": "places.id"})
    return None if r.status_code == 200 and r.json().get("places") else why(r)


def routes(s: Settings, http: httpx.Client) -> str | None:
    def point(p):
        return [{"waypoint": {"location": {"latLng": p}}}]
    r = http.post("https://routes.googleapis.com/distanceMatrix/v2:computeRouteMatrix",
                  json={"origins": point(EGMORE), "destinations": point(MARINA), "travelMode": "DRIVE"},
                  headers={"X-Goog-Api-Key": s.google_maps_server_key, "X-Goog-FieldMask": "condition,duration"})
    return None if r.status_code == 200 else why(r)


def street_view(s: Settings, http: httpx.Client) -> str | None:
    r = http.get(f"{MAPS}/streetview/metadata", params={"location": "13.05,80.2824", "key": s.google_maps_server_key})
    status = r.json().get("status") if r.status_code == 200 else None
    return None if status in ("OK", "ZERO_RESULTS") else (r.json().get("error_message") if status else None) or why(r)


def speech(s: Settings, http: httpx.Client) -> str | None:
    r = http.post(f"https://{s.azure_speech_region}.api.cognitive.microsoft.com/sts/v1.0/issueToken",
                  headers={"Ocp-Apim-Subscription-Key": s.azure_speech_key, "Content-Length": "0"})
    return None if r.status_code == 200 else why(r)


def email(s: Settings, http: httpx.Client) -> str | None:
    with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as m:
        m.starttls()
        if s.smtp_user:
            m.login(s.smtp_user, s.smtp_password)
    return None


def services(s: Settings) -> list[tuple]:
    """(name, the .env lines it needs, are they filled in, the test call, what the app does without it)"""
    google = bool(s.google_maps_server_key)
    return [
        ("Google Places API (New)", "GOOGLE_MAPS_SERVER_KEY", google, places, "uses our own place list, hours and photos"),
        ("Google Routes API", "GOOGLE_MAPS_SERVER_KEY", google, routes, "estimates travel time from distance"),
        ("Google Street View Static API", "GOOGLE_MAPS_SERVER_KEY", google, street_view,
         "can't check which places have 360° views"),
        ("Google Maps Embed API", "GOOGLE_MAPS_BROWSER_KEY", bool(s.google_maps_browser_key), None, "hides the 360° tab"),
        ("Azure Speech", "AZURE_SPEECH_KEY, AZURE_SPEECH_REGION", bool(s.azure_speech_key and s.azure_speech_region), speech,
         "hides the Listen tab"),
        ("Email", "SMTP_HOST, SMTP_USER, SMTP_PASSWORD, SMTP_FROM", bool(s.smtp_host and s.smtp_from), email,
         "shows the sign-up code on the page"),
    ]


def run(s: Settings, http: httpx.Client) -> int:
    failures = 0
    for name, lines, ready, test, without in services(s):
        if not ready:
            print(f"[  off  ] {name}: not set up ({lines}). The app {without}.")
            continue
        if test is None:
            print(f"[key set] {name}: open a place guide in the app to see it. It can only be tested in a browser.")
            continue
        try:
            problem = test(s, http)
        except (httpx.HTTPError, OSError, smtplib.SMTPException) as e:
            problem = f"no connection ({type(e).__name__})"
        failures += problem is not None
        print(f"[  ok   ] {name}: connected." if problem is None else f"[ error ] {name}: {problem}")
    return 1 if failures else 0


if __name__ == "__main__":
    with httpx.Client(timeout=15) as client:
        sys.exit(run(get_settings(), client))
