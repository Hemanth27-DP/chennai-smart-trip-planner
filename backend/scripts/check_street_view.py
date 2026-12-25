"""Record which places have Street View imagery: python -m scripts.check_street_view [--city chennai]

The Maps Embed API cannot say whether a panorama exists, so the app shows the 360° tab only for places marked
"street_view_ok": true in pois.json. This script sets that value from the Street View metadata endpoint, which is
free of charge but needs the "Street View Static API" enabled for GOOGLE_MAPS_SERVER_KEY. If you prefer not to
enable it, look at each place in Google Maps and set the value by hand. Afterwards run: python -m scripts.seed"""
import argparse
import sys
from pathlib import Path

import httpx

from app.config import get_settings
from scripts.datafiles import city_folder, load, save

URL = "https://maps.googleapis.com/maps/api/streetview/metadata"


def check(folder: Path, key: str, http: httpx.Client) -> dict[str, bool]:
    data, found = load(folder / "pois.json"), {}
    for p in data["pois"]:
        r = http.get(URL, params={"location": f"{p['lat']['value']},{p['lng']['value']}", "radius": 50,
                                  "source": "outdoor", "key": key})
        status = r.json().get("status") if r.status_code == 200 else f"HTTP {r.status_code}"
        if status not in ("OK", "ZERO_RESULTS", "NOT_FOUND"):
            raise SystemExit(f"Street View metadata refused the request ({status}). "
                             "Enable the Street View Static API for the server key.")
        found[p["slug"]] = p["street_view_ok"] = status == "OK"
    save(folder / "pois.json", data)
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--city", default="chennai")
    args = parser.parse_args()
    key = get_settings().google_maps_server_key
    if not key:
        print("Fill in GOOGLE_MAPS_SERVER_KEY in .env first.")
        return 1
    with httpx.Client(timeout=10) as http:
        found = check(city_folder(args.city), key, http)
    print(f"{sum(found.values())} of {len(found)} places have a 360° view. Now run: python -m scripts.seed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
