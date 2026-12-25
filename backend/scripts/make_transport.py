"""Write transport.json for every city: python -m scripts.make_transport

Trains use real numbers and times where data/india/trains.json has them. Everything else, and every price, is a sample
worked out from the distance, so prices are in proportion to each other but are not real fares. Running it again gives
the same files. Afterwards restart the app, which loads changed files."""
import re
import sys
import zlib
from random import Random

from app.clients.base import haversine_km
from app.services.seeding import DATA
from scripts.datafiles import load, save

INDIA = DATA.parent / "india"
BUS_LIMIT_KM = 620  # straight line
FLIGHT_FROM_KM = 230
BUSY = ("BOM", "DEL", "BLR", "HYD", "CCU", "COK", "PNQ", "AMD")
SHOWN_CODES = {"CSTM": "CSMT", "BCT": "MMCT", "MGS": "DDU"}  # renamed since the timetable was gathered

DEAR = re.compile("rajdhani|shatabdi|duronto|vande", re.I)  # seats or berths with air conditioning only


def clock(t: float) -> str:
    t = round(t / 5) * 5
    return f"{t // 60 % 24:02d}:{t % 60:02d}"


def service(mode: str, direction: str, leaves: int, takes: float, price: float, seats: int) -> dict:
    leaves, takes = round(leaves / 5) * 5, round(takes / 5) * 5
    return {"mode": mode, "direction": direction, "dep": clock(leaves), "arr": clock(leaves + takes),
            "arr_day_offset": (leaves + takes) // 1440, "price_pp": round(price / 10) * 10, "seats": seats,
            "status": "unverified"}


def train_fare(km: float) -> float:
    """Roughly a sleeper berth: dear per km at first, cheaper over a long distance. km is a straight line."""
    rail = km * 1.25
    return max(110, 90 + 0.45 * min(rail, 1000) + 0.22 * max(0, rail - 1000))


def options(o: dict, hubs: dict, trains: dict, rng: Random) -> list[dict]:
    out, here = [], (o["lat"], o["lng"])
    for direction in ("outbound", "return"):
        if "train" in hubs and o["stations"]:
            km = haversine_km(here, (hubs["train"]["lat"], hubs["train"]["lng"]))
            real = trains.get(direction, [])
            for t in real:
                out.append({"mode": "train", "direction": direction, "dep": t["dep"], "arr": t["arr"],
                            "arr_day_offset": t["arr_day_offset"],
                            "price_pp": round(train_fare(km) * (2.6 if DEAR.search(t["name"]) else 1) / 10) * 10,
                            "seats": rng.randrange(40, 130, 10), "name": f"{t['number']} {t['name']}",
                            "source": "timetable", "status": "unverified"})
            if not real and km > 60:  # a sample journey, with a change of trains when it is long
                speed = 48 if km < 700 else 44
                for leaves in (6 * 60 + rng.randrange(0, 90), 20 * 60 + rng.randrange(0, 120)):
                    out.append(service("train", direction, leaves, km * 1.25 / speed * 60 + 30, train_fare(km),
                                       rng.randrange(40, 130, 10)))
        if "bus" in hubs and o["bus"]:
            km = haversine_km(here, (hubs["bus"]["lat"], hubs["bus"]["lng"]))
            if 25 < km <= BUS_LIMIT_KM:
                takes, fare = km * 1.3 / 46 * 60 + 15, 60 + 1.65 * km * 1.3
                starts = [7 * 60, 14 * 60, 17 * 60] if takes < 300 else [7 * 60, 21 * 60 + 30]
                for leaves in starts:
                    out.append(service("bus", direction, leaves + rng.randrange(0, 60), takes,
                                       fare * (1.12 if leaves > 1200 else 1), rng.randrange(24, 40, 2)))
        if "flight" in hubs and o["flight"] and o["flight"] != hubs["flight"]["code"]:
            km = haversine_km(here, (hubs["flight"]["lat"], hubs["flight"]["lng"]))
            if km > FLIGHT_FROM_KM:
                small = hubs["flight"]["code"] != "MAA" or o["flight"] not in BUSY
                takes = 45 + km / 11.5 + (100 if small and km > 700 else 0)  # small airports usually mean a change
                fare = 2100 + 2.05 * km + (700 if small else 0)
                for leaves in (6 * 60 + 30, 12 * 60 + 30, 18 * 60):
                    out.append(service("flight", direction, leaves + rng.randrange(0, 90), takes,
                                       fare * rng.uniform(0.93, 1.1), rng.randrange(20, 45, 5)))
    seen, unique = set(), []
    for t in out:  # a mode has one service at a given time
        key = t["mode"], t["direction"], t["dep"]
        if key not in seen:
            seen.add(key)
            unique.append(t)
    return unique


def main() -> int:
    origins, trains = load(INDIA / "origins.json")["origins"], load(INDIA / "trains.json")["journeys"]
    for f in sorted(DATA.glob("*/city.json")):
        city, slug, listed = load(f), f.parent.name, []
        for o in origins:
            if o["name"] == city["name"]:
                continue
            rng = Random(zlib.crc32(f"{slug}:{o['name']}".encode()))
            services = options(o, city["hubs"], trains.get(slug, {}).get(o["name"], {}), rng)
            ways = {(t["mode"], t["direction"]) for t in services}
            services = [t for t in services if {(t["mode"], "outbound"), (t["mode"], "return")} <= ways]
            if services:
                station = o["stations"][0] if o["stations"] else ""
                codes = {"train": SHOWN_CODES.get(station, station), "bus": o["bus"] or "", "flight": o["flight"] or ""}
                listed.append({"name": o["name"], "state": o["state"], "codes": {k: v for k, v in codes.items() if v},
                               "options": services})
        save(f.parent / "transport.json", {
            "_note": "Made by scripts/make_transport.py. Services marked timetable are real trains, but check their times. "
                     "All others, and every price, are samples and not real fares.", "origins": listed})
        print(slug, len(listed), sum(len(o["options"]) for o in listed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
