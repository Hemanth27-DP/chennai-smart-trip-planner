"""Write transport.json for every city: python -m scripts.make_transport

Trains use real numbers and times where data/india/trains.json has them. Everything else is a sample, and so is every
price. Prices are set to land in the range people really pay, checked on 25 December 2026 against:
  trains   Indian Railways fare table 2025, sleeper and AC 3-tier, mail and express trains, plus the usual surcharges
  buses    Bengaluru to Madurai: 649 to 1,300 rupees listed by EaseMyTrip and AbhiBus
  flights  Bengaluru to Madurai from 4,355 (Cheapflights), Delhi to Chennai from 6,349 (Trip.com)
Running it again gives the same files. Afterwards run python -m scripts.check_data and restart the app."""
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


def service(mode: str, direction: str, leaves: int, takes: float, price: float, seats: int, fare_class: str) -> dict:
    leaves, takes = round(leaves / 5) * 5, round(takes / 5) * 5
    return {"mode": mode, "direction": direction, "dep": clock(leaves), "arr": clock(leaves + takes),
            "arr_day_offset": (leaves + takes) // 1440, "price_pp": round(price / 10) * 10, "seats": seats,
            "fare_class": fare_class, "status": "unverified"}


RAIL = [0, 200, 300, 500, 750, 1000, 1500, 2000, 2500, 4000]  # km by rail
SLEEPER = [60, 124, 183, 271, 378, 459, 596, 732, 824, 1100]  # the published base fares; the ends are extended by us
AC_3_TIER = [180, 300, 440, 708, 990, 1196, 1532, 1868, 2075, 2700]


def train_fare(km: float, ac: bool = False) -> float:
    """Published base fare, plus reservation, superfast charge and the small per-km rises since. km is a straight line."""
    rail, table = km * 1.25, AC_3_TIER if ac else SLEEPER
    i = max(1, next((n for n, x in enumerate(RAIL) if x >= rail), len(RAIL) - 1))
    share = (rail - RAIL[i - 1]) / (RAIL[i] - RAIL[i - 1])
    base = table[i - 1] + share * (table[i] - table[i - 1])
    return (base + 85) * 1.05 + 0.03 * rail if ac else base + 50 + 0.02 * rail


def bus_fare(km: float, ac: bool) -> float:
    road = km * 1.3
    return 60 + 1.75 * road if ac else 30 + 1.2 * road


def flight_fare(km: float, small: bool) -> float:
    """What a seat costs when booked a few weeks ahead. Small airports have fewer flights, so they cost more."""
    return 2900 + 2.0 * km + (700 if small else 0)


def options(o: dict, hubs: dict, trains: dict, rng: Random) -> list[dict]:
    out, here = [], (o["lat"], o["lng"])
    for direction in ("outbound", "return"):
        if "train" in hubs and o["stations"]:
            km = haversine_km(here, (hubs["train"]["lat"], hubs["train"]["lng"]))
            real = trains.get(direction, [])
            for t in real:
                ac = bool(DEAR.search(t["name"]))
                out.append({"mode": "train", "direction": direction, "dep": t["dep"], "arr": t["arr"],
                            "arr_day_offset": t["arr_day_offset"],
                            "price_pp": round(train_fare(km, ac) / 10) * 10, "fare_class": "AC" if ac else "Sleeper",
                            "seats": rng.randrange(40, 130, 10), "name": f"{t['number']} {t['name']}",
                            "source": "timetable", "status": "unverified"})
            if not real and km > 60:  # a sample journey, with a change of trains when it is long
                speed = 48 if km < 700 else 44
                for leaves in (6 * 60 + rng.randrange(0, 90), 20 * 60 + rng.randrange(0, 120)):
                    out.append(service("train", direction, leaves, km * 1.25 / speed * 60 + 30, train_fare(km),
                                       rng.randrange(40, 130, 10), "Sleeper"))
        if "bus" in hubs and o["bus"]:
            km = haversine_km(here, (hubs["bus"]["lat"], hubs["bus"]["lng"]))
            if 25 < km <= BUS_LIMIT_KM:
                takes = km * 1.3 / 46 * 60 + 15
                starts = [7 * 60, 14 * 60, 17 * 60] if takes < 300 else [7 * 60, 21 * 60 + 30]
                for leaves in starts:
                    ac = leaves > 1200  # overnight buses are AC sleepers, day buses have plain seats
                    out.append(service("bus", direction, leaves + rng.randrange(0, 60), takes, bus_fare(km, ac),
                                       rng.randrange(24, 40, 2), "AC sleeper" if ac else "Non-AC seat"))
        if "flight" in hubs and o["flight"] and o["flight"] != hubs["flight"]["code"]:
            km = haversine_km(here, (hubs["flight"]["lat"], hubs["flight"]["lng"]))
            if km > FLIGHT_FROM_KM:
                small = hubs["flight"]["code"] != "MAA" or o["flight"] not in BUSY
                takes = 45 + km / 11.5 + (100 if small and km > 700 else 0)  # small airports usually mean a change
                fare = flight_fare(km, small)
                for leaves in (6 * 60 + 30, 12 * 60 + 30, 18 * 60):
                    out.append(service("flight", direction, leaves + rng.randrange(0, 90), takes,
                                       fare * rng.uniform(0.97, 1.12), rng.randrange(20, 45, 5), "Economy"))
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
