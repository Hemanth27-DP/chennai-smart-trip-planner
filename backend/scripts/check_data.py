"""Check the data files of every city: python -m scripts.check_data

Stops with an error when a value can't be right, or when a city has too little data to be shown. The tests run it too."""
import sys
from pathlib import Path

from app.clients.base import haversine_km
from app.services.seeding import DATA
from app.services.tiers import tier_of
from scripts.datafiles import load

MIN_PLACES, MIN_HOTELS = 20, 8
DAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
# Lowest and highest believable price for one person, in rupees for each kilometre in a straight line.
FARE_PER_KM = {"train": (0.25, 3.5), "bus": (1.0, 4.5), "flight": (2.0, 22)}
FLAT = {"train": 60, "bus": 40, "flight": 0}  # every ticket costs at least this much, so short trips look dear per km
BUS_TO_TRAIN = (0.6, 2.5)  # cheapest bus fare divided by cheapest train fare
FASTEST = {"train": 110, "bus": 65, "flight": 750}  # km an hour, straight line


def city_problems(folder: Path) -> list[str]:
    city, pois = load(folder / "city.json"), load(folder / "pois.json")["pois"]
    hotels, origins = load(folder / "hotels.json")["hotels"], load(folder / "transport.json")["origins"]
    centre, out = (city["lat"], city["lng"]), []
    if len(pois) < MIN_PLACES:
        out.append(f"only {len(pois)} places, {MIN_PLACES} are needed")
    if len(hotels) < MIN_HOTELS:
        out.append(f"only {len(hotels)} hotels, {MIN_HOTELS} are needed")
    kinds = {i["slug"] for i in city["interests"]}
    for p in pois:
        v = {k: x["value"] for k, x in p.items() if isinstance(x, dict)}
        if v["category"] not in kinds:
            out.append(f"{p['slug']}: unknown type {v['category']}")
        if not 10 <= v["visit_min"] <= v["visit_max"] <= 480:
            out.append(f"{p['slug']}: visit of {v['visit_min']} to {v['visit_max']} minutes")
        if not 0 <= v["entry_fee"] <= 3000:
            out.append(f"{p['slug']}: entry fee {v['entry_fee']}")
        if haversine_km((v["lat"], v["lng"]), centre) > 110:
            out.append(f"{p['slug']}: more than 110 km from {city['name']}")
        spans = [s for d in v["opening_hours"].values() for s in d]
        if set(v["opening_hours"]) != DAYS or not spans or any(a >= b or b > "24:00" for a, b in spans):
            out.append(f"{p['slug']}: opening hours don't make sense")
        elif max(int(b[:2]) * 60 + int(b[3:]) - int(a[:2]) * 60 - int(a[3:]) for a, b in spans) < v["visit_min"]:
            out.append(f"{p['slug']}: never open long enough for a visit")
    for h in hotels:
        if haversine_km((h["lat"], h["lng"]), centre) > 60:
            out.append(f"{h['name']}: more than 60 km from {city['name']}")
        if h["tier"] != tier_of(h["price_per_night"]):
            out.append(f"{h['name']}: price doesn't match its class")
    if not origins:
        out.append("no transport")
    return out + [f"{o['name']}: {p}" for o in origins for p in transport_problems(city, o)]


def transport_problems(city: dict, origin: dict) -> list[str]:
    out, cheapest, places = [], {}, {o["name"]: o for o in load(DATA.parent / "india" / "origins.json")["origins"]}
    here = places[origin["name"]]
    for t in origin["options"]:
        mode, hub = t["mode"], city["hubs"].get(t["mode"])
        what = f"{t['direction']} {mode} at {t['dep']}"
        if hub is None or (mode == "flight" and not (hub.get("code") and here["flight"])):
            out.append(f"{what}: there is no {'airport' if mode == 'flight' else 'station'}")
            continue
        km = max(1, haversine_km((here["lat"], here["lng"]), (hub["lat"], hub["lng"])))
        minutes = (t["arr_day_offset"] * 1440 + int(t["arr"][:2]) * 60 + int(t["arr"][3:])
                   - int(t["dep"][:2]) * 60 - int(t["dep"][3:]))
        if minutes <= 0:
            out.append(f"{what}: arrives before it leaves")
        elif km / (minutes / 60) > FASTEST[mode]:
            out.append(f"{what}: {km:.0f} km in {minutes} minutes is too fast")
        low, high = FARE_PER_KM[mode]
        if not low * km <= t["price_pp"] <= high * km + FLAT[mode] * 4:
            out.append(f"{what}: {t['price_pp']} rupees for {km:.0f} km is not believable")
        cheapest[mode] = min(t["price_pp"], cheapest.get(mode, t["price_pp"]))
    if {"bus", "train"} <= cheapest.keys():
        ratio = cheapest["bus"] / cheapest["train"]
        if not BUS_TO_TRAIN[0] <= ratio <= BUS_TO_TRAIN[1]:
            out.append(f"the bus costs {ratio:.1f} times the train")
    if "flight" in cheapest and cheapest["flight"] <= max((v for m, v in cheapest.items() if m != "flight"), default=0):
        out.append("the flight is cheaper than going by road or rail")
    return out


def main() -> int:
    bad = 0
    for f in sorted(DATA.glob("*/city.json")):
        problems = city_problems(f.parent)
        bad += len(problems)
        print(f"{f.parent.name}: {'ready to show' if not problems else f'{len(problems)} problems'}")
        for p in problems[:20]:
            print(f"  {p}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
