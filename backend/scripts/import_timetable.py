"""Pick real trains for each journey: python -m scripts.import_timetable trains.json schedules.json

The two files come from https://github.com/datameet/railways (public domain, CC0), a copy of the Indian Railways
timetable gathered around 2016. Train numbers and names are real, but times may have changed since, and the files don't
say which days a train runs. Only trains that go all the way without a change are taken. Writes data/india/trains.json.
Afterwards run: python -m scripts.make_transport"""
import json
import re
import sys
from collections import defaultdict
from datetime import date

from app.clients.base import haversine_km
from app.scheduler.base import minutes
from app.services.seeding import DATA
from scripts.datafiles import load, save

INDIA = DATA.parent / "india"
PER_JOURNEY = 4
APART = 120  # minutes between the departures we offer
SKIP = ("weekly", "special", "spl", "passenger", "memu", "demu", "local", "emu", "suvidha", "pass")


def tidy(name: str) -> str:
    """"MYSORE - DARBHANGA BAGMATI SF Exp" reads better as "Mysore - Darbhanga Bagmati SF Express"."""
    words = re.sub(r"\s*-\s*", " - ", name).split()
    words = [w.capitalize() if w.isupper() and (len(w) > 3 or w == "EXP") else w for w in words]
    return " ".join("Express" if w == "Exp" else "Central" if w == "Cent" else w for w in words)


def stops_of(rows: list[dict]) -> dict[str, tuple[int, int | None, int | None]]:
    """{station: (order, arrives, departs)} in minutes since midnight of the first day. Stations passed without a stop
    are listed with the same arrival and departure, so they are left out."""
    out = {}
    for n, r in enumerate(sorted(rows, key=lambda r: r["id"])):
        if r["arrival"] == r["departure"] or not r["day"]:
            continue
        day = (r["day"] - 1) * 1440
        times = [None if t == "None" else minutes(t[:5]) + day for t in (r["arrival"], r["departure"])]
        if None not in times and times[1] < times[0]:  # waits over midnight
            times[1] += 1440
        out.setdefault(r["station_code"], (n, *times))
    return out


def pick(found: list[dict]) -> list[dict]:
    chosen: list[dict] = []
    for t in sorted(found, key=lambda t: t["minutes"]):
        gaps = [abs(minutes(t["dep"]) - minutes(c["dep"])) for c in chosen]
        if all(min(g, 1440 - g) >= APART for g in gaps):
            chosen.append(t)
    return sorted(chosen[:PER_JOURNEY], key=lambda t: t["dep"])


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    names = {f["properties"]["number"]: f["properties"] for f in json.load(open(sys.argv[1], encoding="utf-8"))["features"]}
    rows = defaultdict(list)
    for r in json.load(open(sys.argv[2], encoding="utf-8")):
        rows[r["train_number"]].append(r)
    timetable = {n: stops_of(r) for n, r in rows.items()
                 if not any(w in names[n]["name"].lower() or w in (names[n]["type"] or "").lower() for w in SKIP)}
    cities = [(f.parent.name, load(f)) for f in sorted(DATA.glob("*/city.json"))]
    origins = load(INDIA / "origins.json")["origins"]
    journeys: dict[str, dict] = {}
    for slug, city in cities:
        hub = city["hubs"].get("train", {})
        for o in origins:
            for direction in ("outbound", "return"):
                a, b = o["stations"], hub.get("stations", [])
                if direction == "return":
                    a, b = b, a
                km = haversine_km((o["lat"], o["lng"]), (hub["lat"], hub["lng"]))
                found = []
                for number, stops in timetable.items():
                    for x, y in ((x, y) for x in a for y in b if x in stops and y in stops):
                        (i, _, leaves), (j, arrives, _) = stops[x], stops[y]
                        if i >= j or leaves is None or arrives is None:
                            continue
                        took = arrives - leaves
                        if took <= 0 or not 25 <= km / (took / 60) <= 110:
                            continue
                        found.append({"number": number, "name": tidy(names[number]["name"]),
                                      "dep": f"{leaves // 60 % 24:02d}:{leaves % 60:02d}",
                                      "arr": f"{arrives // 60 % 24:02d}:{arrives % 60:02d}",
                                      "arr_day_offset": arrives // 1440 - leaves // 1440, "minutes": took})
                        break
                if found:
                    journeys.setdefault(slug, {}).setdefault(o["name"], {})[direction] = pick(found)
    save(INDIA / "trains.json", {
        "_note": "Real trains from a public copy of the Indian Railways timetable (github.com/datameet/railways, CC0), "
                 "gathered around 2016. Times may have changed and running days are not known. Made by "
                 "scripts/import_timetable.py.",
        "imported": str(date.today()), "journeys": journeys})
    print({s: sum(len(d) for o in j.values() for d in o.values()) for s, j in journeys.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
